"""Yaklaşım B: Hugging Face üzerindeki hazır NER modelleri.

B1 (önerideki model): akdeniz27/bert-base-turkish-cased-ner  -> LOC (şehir)
    + yeniguno/bert-ner-turkish-cased -> MONEY (maaş), DATE (süre ifadesi ise deneyim)
    Bu modellerin etiket kümesinde beceri / pozisyon / deneyim YOK; o alanlar boş kalır.
B2: urchade/gliner_multi-v2.1 -> sıfır atışlı NER; etiketler çalışma anında verilir.

Her iki çıktı da ortak normalizasyondan (src.normalize) geçer.
'baglam=True' iken deneyim için A'daki yan cümlecik niteleyicisi (istenen/tercih) uygulanır;
'baglam=False' (saf NER) iken bütün deneyimler 'istenen' sayılır.
"""
from __future__ import annotations

import functools

import regex as re

import src.common.ortam  # noqa: E402, F401  (.env: HF_HOME, API anahtarları)

from src.common.metin import cumleler  # noqa: E402
from src.normalize.normal import (beceri_kumesi, deneyim_degeri, maas_degeri, maas_degeri_en,  # noqa: E402
                                  nitelik, pozisyon_normalize, sehir_normalize)


def _maas(metin: str, bas: int, son: int, dil: str):
    if dil == "en":
        return maas_degeri_en(metin[max(0, bas - 3):son + 25])
    return maas_degeri(metin[bas:son + 10])


def _nitelik(metin: str, bas: int, son: int, dil: str) -> str:
    if dil == "en":
        from src.rules.kurallar_en import nitelik_en
        return nitelik_en(metin, bas, son)
    return nitelik(metin, bas, son)

B1_LOC = "akdeniz27/bert-base-turkish-cased-ner"
B1_MONEY = "yeniguno/bert-ner-turkish-cased"
B2_GLINER = "urchade/gliner_multi-v2.1"

# GLiNER etiketleri -> alan. Etiket adları ve eşik geliştirme kümesinde 5 set x 4 eşik taranarak
# seçildi (scripts/gliner_ayar.py -> results/tablolar/gliner_ayar_dev.md). İngilizce etiketler,
# modelin İngilizce Pile-NER ile eğitilmiş olması nedeniyle Türkçe etiketlerden daha iyi sonuç verdi.
GLINER_ETIKET = {
    "job title": "pozisyon",
    "city": "sehir",
    "years of experience": "deneyim",
    "technical skill": "beceri",
    "software tool": "beceri",
    "foreign language": "beceri",
    "license or certificate": "beceri",
    "salary": "maas",
}
GLINER_ESIK = 0.3


def _cihaz():
    import torch
    return 0 if torch.cuda.is_available() else -1


@functools.cache
def _hf(model: str):
    from transformers import pipeline
    return pipeline("token-classification", model=model, aggregation_strategy="simple",
                    device=_cihaz())


@functools.cache
def _gliner():
    import torch
    from gliner import GLiNER
    m = GLiNER.from_pretrained(B2_GLINER)
    return m.to("cuda") if torch.cuda.is_available() else m


def _parcalar(metin: str, azami: int = 900) -> list[tuple[int, str]]:
    """Metni ~azami karakterlik (≈ 300-400 jeton) cümle sınırlı parçalara böler (512 jeton sınırı)."""
    out, bas, son = [], None, None
    for b, s in cumleler(metin):
        if bas is None:
            bas, son = b, s
        elif s - bas <= azami:
            son = s
        else:
            out.append((bas, metin[bas:son]))
            bas, son = b, s
    if bas is not None:
        out.append((bas, metin[bas:son]))
    # tek cümle çok uzunsa sert böl
    sonuc = []
    for b, p in out:
        for k in range(0, len(p), azami):
            sonuc.append((b + k, p[k:k + azami]))
    return sonuc


def _deneyim(metin: str, bas: int, son: int, ham: str, baglam: bool, kaynak: str,
             dil: str = "tr") -> dict | None:
    d = deneyim_degeri(ham)
    if d is None or d > 40:
        return None
    return {"alan": "deneyim", "deger": d,
            "nitelik": _nitelik(metin, bas, son, dil) if baglam else "istenen",
            "ham": ham, "bas": bas, "son": son, "kaynak": kaynak}


# ------------------------------------------------------------------ B1
def b1_cikar(metin: str, baglam: bool = False, dil: str = "tr") -> list[dict]:
    parcalar = _parcalar(metin)
    cikti = []
    for model, ad in ((B1_LOC, "B1_LOC"), (B1_MONEY, "B1_MONEY")):
        sonuclar = _hf(model)([p for _, p in parcalar], batch_size=16)
        for (ofs, _), varliklar in zip(parcalar, sonuclar):
            for v in varliklar:
                bas, son = ofs + v["start"], ofs + v["end"]
                ham = metin[bas:son]
                etk = v["entity_group"]
                if etk == "LOC" and ad == "B1_LOC":
                    deger = sehir_normalize(ham, dil)
                    if deger:
                        cikti.append({"alan": "sehir", "deger": deger, "ham": ham, "bas": bas,
                                      "son": son, "kaynak": ad, "guven": float(v["score"])})
                elif etk == "MONEY":
                    deger = _maas(metin, bas, son, dil)
                    if deger:
                        cikti.append({"alan": "maas", "deger": deger, "ham": ham, "bas": bas,
                                      "son": son, "kaynak": ad, "guven": float(v["score"])})
                elif etk == "DATE" and re.search(r"yıl|sene|ay\b|year|month", ham, re.I):
                    b = _deneyim(metin, bas, son, ham, baglam, ad, dil)
                    if b:
                        cikti.append(b)
    return cikti


# ------------------------------------------------------------------ B2
def b2_cikar(metin: str, baglam: bool = False, esik: float = GLINER_ESIK,
             etiketler: dict[str, str] | None = None, dil: str = "tr") -> list[dict]:
    etiketler = etiketler or GLINER_ETIKET
    model = _gliner()
    parcalar = _parcalar(metin, azami=700)
    sonuclar = model.batch_predict_entities([p for _, p in parcalar], list(etiketler), threshold=esik) \
        if hasattr(model, "batch_predict_entities") else \
        [model.predict_entities(p, list(etiketler), threshold=esik) for _, p in parcalar]
    cikti = []
    for (ofs, _), varliklar in zip(parcalar, sonuclar):
        for v in varliklar:
            bas, son = ofs + v["start"], ofs + v["end"]
            ham = metin[bas:son]
            alan = etiketler[v["label"]]
            ortak = {"ham": ham, "bas": bas, "son": son, "kaynak": f"B2:{v['label']}",
                     "guven": float(v["score"])}
            if alan == "sehir":
                d = sehir_normalize(ham, dil)
                if d:
                    cikti.append({"alan": "sehir", "deger": d, **ortak})
            elif alan == "beceri":
                for d in beceri_kumesi(ham, dil):
                    cikti.append({"alan": "beceri", "deger": d, **ortak})
            elif alan == "pozisyon":
                d = pozisyon_normalize(ham, dil)
                if d:
                    cikti.append({"alan": "pozisyon", "deger": d, **ortak})
            elif alan == "maas":
                d = _maas(metin, bas, son, dil)
                if d:
                    cikti.append({"alan": "maas", "deger": d, **ortak})
            elif alan == "deneyim":
                b = _deneyim(metin, bas, son, ham, baglam, ortak["kaynak"], dil)
                if b:
                    b["guven"] = ortak["guven"]
                    cikti.append(b)
    return cikti
