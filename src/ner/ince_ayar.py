"""İnce ayarlı NER: B3 · GLiNER ve B4 · BERTurk (öğrencilerin etiketlediği aralıklarla eğitilir).

Türler: pozisyon, sehir, deneyim, beceri, maas, egitim, sart, tecrube, bolum (altın kümede son dördünün etiketi yok; P/R/F1 tablosuna girmez). İstenen/tercih ayrımı eğitilmez: tercih örneği birkaç tanedir, öğrenmeye
yetmez; B2+'daki yan cümlecik kuralı kullanılır. Aralıklar B1/B2 ile AYNI normalizasyondan geçer; yani karşılaştırmada
değişen tek şey model ağırlıklarıdır.
"""
from __future__ import annotations

import functools
import json

import regex as re

import src.common.ortam  # noqa: E402, F401  (.env: HF_HOME, API anahtarları)

from src.common.metin import KOK, tr_lower  # noqa: E402
from src.ner.modeller import B1_LOC, B2_GLINER, _deneyim, _maas, _parcalar  # noqa: E402
from src.normalize.aday_sarti import sart_turu, tecrube_normalize  # noqa: E402
from src.normalize.egitim import bolum_normalize, egitim_normalize  # noqa: E402
from src.normalize.normal import beceri_kumesi, pozisyon_normalize, sehir_normalize  # noqa: E402

TURLER = ["pozisyon", "sehir", "deneyim", "beceri", "maas", "egitim", "sart", "tecrube", "bolum"]
GLINER_AD = {"pozisyon": "job title", "sehir": "city", "deneyim": "years of experience",
             "beceri": "technical skill", "maas": "salary", "egitim": "education level",
             "sart": "candidate requirement", "tecrube": "experience requirement", "bolum": "field of study"}
# Beceri, taban modelin (B2) dört etiketiyle eğitilir ve sorulur; tek etikete indirmek ehliyet/belge/programı unutturuyordu.
GLINER_BECERI = {"dil": "foreign language", "belge": "license or certificate", "yazilim": "software tool", "teknik": "technical skill"}
_BECERI_TUR = [("dil", r"ingilizce|almanca|fransızca|rusça|arapça|ispanyolca|çince|farsça|italyanca|yabancı dil|türkçe"),
               ("belge", r"ehliyet|sınıfı|sürücü|belge|sertifika|\bsrc|psikoteknik|ruhsat|cüzdan|\bmyk|segem|\bseri"),
               ("yazilim", r"excel|word|office|outlook|photoshop|illustrator|premiere|canva|autocad|cad\b|solidworks|logo|mikro|netsis|"
                           r"luca|paraşüt|\bsap\b|\berp|\bcrm|program|yazılım|e-?fatura|e-?arşiv|e-?defter|bilgisayar|sosyal medya|meta|google|ads|powerpoint|tiktok|instagram|uyumsoft|\.net|kantinpay")]
# Kılavuz: kişilik ve genel yumuşak beceriler "beceri" değildir (test etiketleri de böyle).
YUMUSAK = re.compile(r"iletişim|sorumluluk|takım|ekip|düzenli|disiplin|ikna|müzakere|diksiyon|gelişime|hedef odak|analitik|organizasyon beceri|"
                     r"insan ilişki|güler|sabırlı|titiz|dikkat|öğrenme|istekli|el becerisi|motivasyon|enerjik|güvenilir|prezantabl|özgüven|"
                     r"problem|çözüm odak|zaman yönet|uyumlu|dinamik|pratik|kendini|empati|çalışkan|dürüst|yatkın|hızlı|sosyal ilişki|temizlik kural")


def beceri_etiketi(ham: str) -> str:
    k = tr_lower(ham)
    return GLINER_BECERI[next((t for t, d in _BECERI_TUR if re.search(d, k)), "teknik")]


BIO = ["O"] + [f"{o}-{t}" for t in TURLER for o in "BI"]
PARCA = 700      # karakter; B2 çıkarımıyla aynı parçalama
MODELLER = KOK / "modeller"
TABAN = {"gliner": B2_GLINER, "berturk": B1_LOC}


def bulgulara(metin: str, araliklar: list[tuple], kaynak: str, dil: str = "tr") -> list[dict]:
    """[(bas, son, tur, güven)] -> ortak bulgu biçimi (normalize değerlerle)."""
    out = []
    for bas, son, tur, g in araliklar:
        ham = metin[bas:son]
        ortak = {"ham": ham, "bas": bas, "son": son, "kaynak": f"{kaynak}:{tur}", "guven": float(g)}
        if tur == "deneyim":
            b = _deneyim(metin, bas, son, ham, True, ortak["kaynak"], dil)
            if b:
                out.append(b | {"guven": float(g)})
            continue
        degerler = {"sehir": lambda: [sehir_normalize(ham, dil)], "beceri": lambda: beceri_kumesi(ham, dil),
                    "pozisyon": lambda: [pozisyon_normalize(ham, dil)], "maas": lambda: [_maas(metin, bas, son, dil)],
                    "egitim": lambda: [egitim_normalize(ham)], "sart": lambda: [sart_turu(ham)],
                    "tecrube": lambda: [tecrube_normalize(ham)], "bolum": lambda: [bolum_normalize(ham)]}[tur]()
        out += [{"alan": tur, "deger": d, **ortak} for d in degerler if d]
    return out


# ------------------------------------------------------------------ çıkarım (eğitim sırasında da kullanılır)
def gliner_araliklari(model, metinler: list[str], esik: float, batch: int = 16) -> list[list[tuple]]:
    ters = {v: k for k, v in GLINER_AD.items()} | {v: "beceri" for v in GLINER_BECERI.values()}
    is_ = [(i, ofs, p) for i, m in enumerate(metinler) for ofs, p in _parcalar(m, PARCA)]
    out = [[] for _ in metinler]
    sonuc = model.inference([p for *_, p in is_], list(ters), threshold=esik, batch_size=batch)
    for (i, ofs, _), varlik in zip(is_, sonuc):
        out[i] += [(ofs + v["start"], ofs + v["end"], ters[v["label"]], v["score"]) for v in varlik]
    return out


def berturk_araliklari(model, tok, metinler: list[str], esik: float = 0.0, batch: int = 32) -> list[list[tuple]]:
    """Sözcük düzeyinde BIO çözümü: sözcüğün etiketi ilk alt parçasından; güven = aralığın ortalama olasılığı."""
    import torch
    is_ = [(i, ofs, p) for i, m in enumerate(metinler) for ofs, p in _parcalar(m, PARCA)]
    out = [[] for _ in metinler]
    for k in range(0, len(is_), batch):
        grup = is_[k:k + batch]
        g = tok([p for *_, p in grup], return_tensors="pt", padding=True, truncation=True, max_length=512,
                return_offsets_mapping=True)
        yer = g.pop("offset_mapping").tolist()
        with torch.no_grad():
            olas, etk = model(**{a: b.to(model.device) for a, b in g.items()}).logits.float().softmax(-1).max(-1)
        for j, (i, ofs, _) in enumerate(grup):
            acik, onceki = None, None
            for w, (a, b), e, o in zip(g.word_ids(j), yer[j], etk[j].tolist(), olas[j].tolist()):
                if w is None:
                    continue
                if w == onceki:            # aynı sözcüğün devam parçası
                    if acik:
                        acik[1] = b
                    continue
                onceki, ad = w, BIO[e]
                if acik and not (ad == f"I-{acik[2]}"):
                    out[i].append((ofs + acik[0], ofs + acik[1], acik[2], sum(acik[3]) / len(acik[3])))
                    acik = None
                if ad != "O":
                    if acik:
                        acik[1] = b
                        acik[3].append(o)
                    else:
                        acik = [a, b, ad[2:], [o]]
            if acik:
                out[i].append((ofs + acik[0], ofs + acik[1], acik[2], sum(acik[3]) / len(acik[3])))
    return [[x for x in l if x[3] >= esik] for l in out]


# ------------------------------------------------------------------ kayıtlı model
@functools.cache
def _yukle(ad: str, tohum: int = 2026):
    import torch
    yol = MODELLER / (f"{ad}_ince" if tohum == 2026 else f"{ad}_ince_t{tohum}")
    ayar = json.loads((yol / "ayar.json").read_text(encoding="utf-8"))
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    if ad == "gliner":
        from gliner import GLiNER
        return GLiNER.from_pretrained(str(yol), local_files_only=True).to(cihaz).eval(), None, ayar
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    return AutoModelForTokenClassification.from_pretrained(yol).to(cihaz).eval(), AutoTokenizer.from_pretrained(yol), ayar


def ince_cikar(ad: str, metin: str, dil: str = "tr", tohum: int = 2026) -> list[dict]:
    model, tok, ayar = _yukle(ad, tohum)
    a = gliner_araliklari(model, [metin], ayar["esik"]) if ad == "gliner" else \
        berturk_araliklari(model, tok, [metin], ayar["esik"])
    return bulgulara(metin, a[0], {"gliner": "B3", "berturk": "B4"}[ad], dil)
