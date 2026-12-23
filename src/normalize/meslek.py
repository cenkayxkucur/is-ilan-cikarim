"""Pozisyon -> meslek grubu (aile) eşleme: Türkçe + İngilizce, iki katman.

1) Sözlük katmanı (kural): data/dict/meslekler.yaml terimleri, katlanmış metinde sözcük sınırıyla aranır.
   Açıklanabilir: her eşleşmenin hangi terimden geldiği döner.
2) Benzerlik katmanı (dağılımsal anlambilim, yedek): sözlük hiçbir aile bulamazsa unvan ve tüm sözlük
   terimleri çok dilli bir cümle gömme modeliyle (intfloat/multilingual-e5-small) vektörleştirilir;
   en yakın terimin ailesi, kosinüs benzerliği >= ESIK ise atanır. Eşik geliştirme kümesinde seçilir.
   Bu katman "arka uç geliştirici" ~ "backend developer" gibi sözlükte olmayan yazımları da yakalar.

Arama tarafında aynı fonksiyon sorguya uygulanır: "backend dev" -> {yazilim} -> o ailedeki tüm ilanlar.
"""
from __future__ import annotations

import functools
import os

import regex as re

from src.common.metin import sozluk

import src.common.ortam  # noqa: E402, F401  (.env: HF_HOME, API anahtarları)

GOMME_MODELI = "intfloat/multilingual-e5-small"
ESIK = float(os.environ.get("MESLEK_ESIK", 0.87))   # geliştirme kümesinde seçildi (results/tablolar/meslek_deneyi.md)

_KATLA = str.maketrans("şŞıİöÖüÜçÇğĞâÂîÎûÛ", "ssiioouuccggaaiiuu")


def katla(s: str) -> str:
    """Küçük harf + Türkçe karakter sadeleştirme: 'Şoförü' -> 'soforu', 'İK' -> 'ik'."""
    s = s.replace("İ", "i").replace("I", "ı").lower().translate(_KATLA)
    return re.sub(r"\s+", " ", s).strip()


@functools.cache
def gruplar() -> dict[str, dict]:
    return sozluk("meslekler")["gruplar"]


@functools.cache
def _desenler() -> list[tuple[str, str, re.Pattern]]:
    out = []
    for gid, g in gruplar().items():
        for t in g["terimler"]:
            t = str(t)
            tam = t.startswith("=")
            govde = re.escape(katla(t.lstrip("="))).replace(r"\ ", r"\s+")
            ek = "" if tam else r"\p{L}{0,8}"
            out.append((gid, t, re.compile(rf"(?<![\p{{L}}\d]){govde}{ek}(?![\p{{L}}\d])")))
    out.sort(key=lambda x: -len(x[1]))
    return out


def sozluk_eslestir(unvan: str) -> dict[str, str]:
    """{aile: eşleşen terim}. Uzun terimler önce; aynı metin aralığı iki kez kullanılmaz,
    ama aynı terim birden çok aileye aitse ('bilgisayar mühendis') hepsine yazılır."""
    if not unvan:
        return {}
    s = katla(unvan)
    dolu = [None] * len(s)
    sonuc = {}
    for gid, t, d in _desenler():
        for m in d.finditer(s):
            sahip = {dolu[i] for i in range(m.start(), m.end())} - {None}
            if sahip and sahip != {t}:
                continue
            sonuc.setdefault(gid, t)
            for i in range(m.start(), m.end()):
                dolu[i] = t
    return sonuc


# ------------------------------------------------------------------ benzerlik katmanı
@functools.cache
def _gomucu():
    import torch
    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(GOMME_MODELI)
    model = AutoModel.from_pretrained(GOMME_MODELI).eval()
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    return tok, model.to(cihaz), cihaz


def gom(metinler: list[str], onek: str = "query: "):
    """E5 gömmesi: ortalama havuzlama + L2 normalizasyon."""
    import torch
    tok, model, cihaz = _gomucu()
    girdi = tok([onek + m for m in metinler], padding=True, truncation=True, max_length=64,
                return_tensors="pt").to(cihaz)
    with torch.no_grad():
        h = model(**girdi).last_hidden_state
    maske = girdi["attention_mask"].unsqueeze(-1).float()
    v = (h * maske).sum(1) / maske.sum(1)
    return torch.nn.functional.normalize(v, dim=-1)


@functools.cache
def _terim_vektorleri():
    terimler = [(gid, str(t).lstrip("=")) for gid, g in gruplar().items() for t in g["terimler"]]
    # aile adları da birer terim (Türkçe + İngilizce)
    terimler += [(gid, g["ad"]) for gid, g in gruplar().items()] + [(gid, g["en"]) for gid, g in gruplar().items()]
    return terimler, gom([t for _, t in terimler], onek="query: ")


def benzerlik_eslestir(unvan: str, esik: float | None = None) -> tuple[str | None, float, str]:
    """(aile | None, en yüksek kosinüs, en yakın terim)."""
    terimler, V = _terim_vektorleri()
    v = gom([unvan])[0]
    skor = V @ v
    i = int(skor.argmax())
    en_iyi = float(skor[i])
    esik = ESIK if esik is None else esik
    return (terimler[i][0] if en_iyi >= esik else None), en_iyi, terimler[i][1]


def meslek_gruplari(*unvanlar: str | None, benzerlik: bool = True) -> dict[str, str]:
    """Bir ya da birkaç unvan için {aile: kaynak}. kaynak = 'sozluk:<terim>' | 'benzerlik:<terim>@<skor>'."""
    sonuc = {}
    for u in unvanlar:
        for gid, t in sozluk_eslestir(u or "").items():
            sonuc.setdefault(gid, f"sozluk:{t}")
    if not sonuc and benzerlik:
        for u in unvanlar:
            if u:
                gid, skor, t = benzerlik_eslestir(u)
                if gid:
                    sonuc.setdefault(gid, f"benzerlik:{t}@{skor:.2f}")
    return sonuc


def grup_adi(gid: str, dil: str = "tr") -> str:
    g = gruplar().get(gid, {})
    return g.get("ad" if dil == "tr" else "en", gid)
