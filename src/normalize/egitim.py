"""Metindeki eğitim seviyesi ve bölüm ifadeleri: aralık bulma (etiketleme önerisi) ve normalize etme."""
from __future__ import annotations

import regex as re

from src.common.metin import tr_lower

SEVIYELER = ["İlköğretim", "Lise", "Ön Lisans", "Lisans", "Yüksek Lisans", "Doktora"]
_ARALIK = re.compile(
    r"(?<!\p{L})(?:doktora|yüksek\s*lisans|(?:\d\s*yıllık\s+)?ön\s*lisans|"
    r"(?:\d\s*yıllık\s+)?(?:lisans|fakülte(?:si)?(?:\s*\(\s*lisans\s*\))?)|üniversite(?:lerin|nin|ler)?|"
    r"(?:meslek\s+)?yüksek\s*okul(?:u|ları)?|myo|(?:meslek\s+|açık\s+|düz\s+)?lise(?:si)?|ilköğretim|ilkokul|ortaokul)"
    r"(?!\p{L})(?!\s+(?:yönetim|anahtar|sözleşme|öğrenci))(?:\s+mezunu?(?!\p{L}))?")
_SEVIYE = [("Doktora", r"doktora"), ("Yüksek Lisans", r"yüksek\s*lisans|master"),
           ("Ön Lisans", r"ön\s*lisans|yüksek\s*okul|\bmyo\b"), ("Lisans", r"lisans|üniversite|fakülte"),
           ("Lise", r"lise"), ("İlköğretim", r"ilköğretim|ilkokul|ortaokul")]


def egitim_araliklari(metin: str) -> list[tuple[int, int]]:
    k = tr_lower(metin)
    return [m.span() for m in _ARALIK.finditer(k)] if len(k) == len(metin) else []


def egitim_normalize(ham: str) -> str | None:
    """'En az lise mezunu' -> 'Lise', 'Üniversitelerin' -> 'Lisans'; seviye yoksa None."""
    k = tr_lower(ham)
    return next((ad for ad, d in _SEVIYE if re.search(d, k)), None)


# ------------------------------------------------------------------ bölüm: "Üniversitelerin İşletme, İktisat veya ilgili bölümlerinden"
_BOLUM_LISTE = [
    re.compile(r"(?:üniversitelerin|fakültelerin|liselerin|üniversite|lisans|tercihen|\bya da|\bveya|[.:•*\n-])\s*(?P<l>[^.:;•*\n]{3,160}?)\s+bölüm\p{L}*"),
    re.compile(r"(?<!\p{L})(?P<l>hukuk)\s+fakültesi"),
    re.compile(r"(?:^|[.:;,•*\n(-])\s*(?:tercihen\s+)?(?P<l>\p{L}+(?:\s+\p{L}+)?)\s+(?:lisans\s+)?mezunu(?!\p{L})"),
    re.compile(r"(?P<l>\p{L}+\s+mühendisliği)(?:nden)?(?=\s+(?:mezun|bölüm))"),
]
_BOLUM_DEGIL = re.compile(r"^(?:üniversitelerin|fakültelerin|en az|tercihen|bölüm\p{L}*|\d\s*yıllık)\s+|\s*\(.*$")
_BOLUM_GECERSIZ = re.compile(r"ilgili|benzeri|lise|lisans|üniversite|fakülte|okul|myo|mezun|alan|teknik$|^(?:en|az|ve|veya|ya da|tercihen|bu|tüm|her)$|"
                             r"deneyim|çalış|sahip|olarak|departman")


def bolum_araliklari(metin: str) -> list[tuple[int, int]]:
    k = tr_lower(metin)
    if len(k) != len(metin):
        return []
    out = set()
    for d in _BOLUM_LISTE:
        for m in d.finditer(k):
            konum = m.start("l")
            # şirketin kendi bölümü değil, mezun olunan bölüm: "Üniversitelerin ... bölüm" ya da "... bölümü mezunu"
            if d is _BOLUM_LISTE[0] and not re.search(r"üniversite|fakülte|lise|lisans", m.group()) and "mezun" not in k[m.end():m.end() + 25]:
                continue
            on = re.match(r".*(?:üniversiteler|fakülteler|liseler)in\s+", m["l"])
            konum, liste = konum + (on.end() if on else 0), m["l"][on.end() if on else 0:]
            for parca in re.finditer(r"(?:(?!,|/|\s+veya\s|\s+ya\s+da\s|\s+ve\s+ilgili|\s+ilgili\s|\().)+", liste):
                b, e = konum + parca.start(), konum + parca.end()
                on = re.match(r"\s*(?:(?:veya|ya\s+da|ve|üniversitelerin|fakültelerin|en\s+az|tercihen|lisans|\d\s*yıllık|ön\s+lisans)\s+)*", k[b:e])
                b += on.end()
                while e > b and k[e - 1] in " )-":
                    e -= 1
                ad = k[b:e]
                if 2 < len(ad) <= 45 and len(ad.split()) <= 5 and not _BOLUM_GECERSIZ.search(ad):
                    out.add((b, e))
    return sorted(out)


def bolum_normalize(ham: str) -> str | None:
    ad = re.sub(r"\s+", " ", re.sub(r"\s+(?:bölüm|fakülte)\p{L}*.*$|\s+mezunu?$", "", tr_lower(ham))).strip(" ,.-()")
    return ad or None
