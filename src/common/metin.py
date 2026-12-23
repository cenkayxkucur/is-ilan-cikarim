"""Türkçe metin yardımcıları: büyük/küçük harf, sayı sözcükleri, bölme, sözlük yükleme."""
from __future__ import annotations

import functools
import unicodedata
from pathlib import Path

import regex as re
import yaml

KOK = Path(__file__).resolve().parents[2]
SOZLUK = KOK / "data" / "dict"


def tr_lower(s: str) -> str:
    """Python'un lower()'ı 'İ'yi 'i̇' yapar, 'I'yı 'i' yapar; Türkçe için düzeltilmiş hali."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def tr_upper_ilk(s: str) -> str:
    if not s:
        return s
    ilk = {"i": "İ", "ı": "I"}.get(s[0], s[0].upper())
    return ilk + s[1:]


def normalize_metin(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


SAYI_SOZCUK = {
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7,
    "sekiz": 8, "dokuz": 9, "on": 10, "yarım": 0.5,
    # İngilizce genişleme
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10,
}
SAYI_RE = (r"(?:\d+(?:[.,]5)?|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yarım|"
           r"one|two|three|four|five|six|seven|eight|nine|ten)")


def sayi_coz(s: str) -> float | None:
    s = tr_lower(s.strip())
    if s in SAYI_SOZCUK:
        return float(SAYI_SOZCUK[s])
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


# Yan cümlecik sınırları: istenen/tercih ayrımı bu birimlerde yapılır.
_CUMLE_SINIR = re.compile(r"(?<=[.!?;:•\n])\s+|\s+[-–•✓►▪]\s+")
_YAN_SINIR = re.compile(r",|;|\bancak\b|\bfakat\b|\bama\b|\bveya\b|\bya da\b|\byahut\b", re.I)


def cumleler(metin: str) -> list[tuple[int, int]]:
    """Cümle/madde sınırlarını (başlangıç, bitiş) ofsetleri olarak döndürür."""
    sinirlar, bas = [], 0
    for m in _CUMLE_SINIR.finditer(metin):
        if m.start() > bas:
            sinirlar.append((bas, m.start()))
        bas = m.end()
    if bas < len(metin):
        sinirlar.append((bas, len(metin)))
    return sinirlar


def kapsayan(sinirlar: list[tuple[int, int]], bas: int, son: int) -> tuple[int, int]:
    for b, s in sinirlar:
        if b <= bas and son <= s:
            return b, s
    return max(0, bas - 120), son + 120


def yan_cumlecik(metin: str, bas: int, son: int) -> str:
    """Bir aralığın içinde bulunduğu yan cümleciği döndürür."""
    cb, cs = kapsayan(cumleler(metin), bas, son)
    cumle = metin[cb:cs]
    yb, ys = bas - cb, son - cb
    parca_bas = 0
    for m in _YAN_SINIR.finditer(cumle):
        if m.end() <= yb:
            parca_bas = m.end()
        elif m.start() >= ys:
            return cumle[parca_bas:m.start()]
    return cumle[parca_bas:]


@functools.cache
def sozluk(ad: str):
    return yaml.safe_load((SOZLUK / f"{ad}.yaml").read_text(encoding="utf-8"))
