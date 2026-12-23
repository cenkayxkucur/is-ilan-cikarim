"""Ortak normalizasyon katmanı (plan §3: her iki yaklaşım için AYNI).

Bir çıkarıcı (kural ya da NER) metinden bir aralık bulur; bu modül o aralığı
standart değere çevirir. Böylece karşılaştırma çıkarım yöntemini ölçer,
normalizasyon becerisini değil.
"""
from __future__ import annotations

import functools

import regex as re

from src.common.metin import SAYI_RE, sayi_coz, sozluk, tr_lower, yan_cumlecik

# ---------------------------------------------------------------- şehir
UZAKTAN = "UZAKTAN"


@functools.cache
def _sehir_tablosu() -> dict[str, str]:
    """küçük harfli yüzey biçim -> standart il."""
    d = sozluk("iller")
    tablo = {tr_lower(il): il for il in d["iller"]}
    tablo.update({tr_lower(k): v for k, v in d["varyant"].items()})
    for il, ilceler in sozluk("ilceler").items():
        for ilce in ilceler:
            tablo.setdefault(tr_lower(ilce), il)
    return tablo


_EK = re.compile(r"['’`´]?\p{Ll}*$")


@functools.cache
def _sehir_tablosu_en() -> dict[str, str]:
    """İngilizce genişleme: dünya şehirleri (küçük harfli varyant -> standart ad)."""
    tablo = {}
    for ad, varyantlar in sozluk("sehirler_en")["sehirler"].items():
        for v in [ad, *(varyantlar or [])]:
            tablo[tr_lower(str(v))] = ad
    return tablo


def sehir_normalize(yuzey: str, dil: str = "tr") -> str | None:
    """'İstanbul'daki' -> 'İstanbul', 'Kadıköy' -> 'İstanbul', 'remote' -> UZAKTAN.
    dil='en' iken önce dünya şehirleri tablosuna bakılır ('Munich, Germany' -> 'Munich')."""
    s = tr_lower(yuzey.strip(" .,:;()"))
    if re.search(r"\b(uzaktan|remote|evden çalışma|home office|work from home)\b", s):
        return UZAKTAN
    if dil == "en":
        en = _sehir_tablosu_en()
        parca = [x.strip() for x in re.split(r"[,/(]", s) if x.strip()]
        for x in parca:
            if x in en:
                return en[x]
        for x in s.replace(",", " ").split():
            if x in en:
                return en[x]
        return None
    tablo = _sehir_tablosu()
    # en uzun eşleşen ilk sözcük öbeğini dene ("istanbul avrupa yakası" -> istanbul)
    sozcukler = s.split()
    for n in range(len(sozcukler), 0, -1):
        aday = " ".join(sozcukler[:n])
        if aday in tablo:
            return tablo[aday]
    for soz in sozcukler:
        if soz in tablo:
            return tablo[soz]
        kok = soz.split("'")[0].split("’")[0]
        if kok in tablo:
            return tablo[kok]
        # kesmesiz ek: "ankarada", "izmirde" -> en uzun önek
        for i in range(len(soz) - 1, 2, -1):
            if soz[:i] in tablo and len(soz) - i <= 5:
                return tablo[soz[:i]]
    return None


# ---------------------------------------------------------------- beceri
@functools.cache
def _beceri_sozlugu(dil: str) -> dict:
    d = dict(sozluk("beceriler")["beceriler"])
    if dil == "en":  # İngilizce ilanlar: ortak sözlük + İngilizce ek sözlük
        en = sozluk("beceriler_en")
        for ad, takmalar in en["beceriler"].items():
            d[ad] = list(d.get(ad, [])) + list(takmalar or [])
        # Türkçede güvenli ama İngilizcede sıradan sözcük olan takma adlar ('rest', 'network')
        for ad, takmalar in (en.get("kaldir") or {}).items():
            d[ad] = [t for t in d.get(ad, []) if t not in takmalar]
    return d


@functools.cache
def beceri_desenleri(dil: str = "tr") -> list[tuple[str, re.Pattern]]:
    """(standart_ad, derlenmiş desen) listesi; uzun takma adlar önce."""
    cikti = []
    kaldir = {str(t) for ts in ((sozluk("beceriler_en").get("kaldir") or {}).values() if dil == "en" else [])
              for t in ts}
    for ad, takmalar in _beceri_sozlugu(dil).items():
        for t in [ad.lower(), *takmalar]:
            if t in kaldir:
                continue
            t = str(t)
            if t.startswith("re:"):
                desen = re.compile(t[3:], re.I)
            elif t.startswith("cs:"):
                desen = re.compile(rf"(?<![\p{{L}}\d]){re.escape(t[3:])}(?![\p{{Lu}}\d])")
            else:
                govde = re.escape(t).replace(r"\ ", r"\s+")
                desen = re.compile(
                    rf"(?<![\p{{L}}\d]){govde}(?=['’]\p{{L}}+|[^\p{{L}}\d]|$)", re.I)
            cikti.append((ad, desen, len(t)))
    cikti.sort(key=lambda x: -x[2])
    return [(a, d) for a, d, _ in cikti]


def beceri_normalize(yuzey: str, dil: str = "tr") -> str:
    """Aralığı sözlükteki standart ada eşler; eşleşmezse küçük harfli ham hali döner."""
    s = yuzey.strip(" .,:;()-")
    for ad, desen in beceri_desenleri(dil):
        m = desen.search(s)
        if m and (m.end() - m.start()) >= 0.6 * len(s.replace(" ", "")) - 1:
            return ad
    return tr_lower(re.sub(r"\s+", " ", s))


def beceri_sadelestir(kume: set[str]) -> set[str]:
    """Özgül olan varsa genel olanı düşür: 'C Sınıfı Ehliyet' varken 'Ehliyet' gereksiz."""
    if any(b.endswith("Sınıfı Ehliyet") for b in kume):
        kume = kume - {"Ehliyet"}
    return kume


def beceri_kumesi(yuzey: str, dil: str = "tr") -> set[str]:
    """Bir aralık birden fazla beceri içerebilir ('Excel ve Word') -> hepsi."""
    bulunan = set()
    dolu = [False] * len(yuzey)
    for ad, desen in beceri_desenleri(dil):
        for m in desen.finditer(yuzey):
            if not any(dolu[m.start():m.end()]):
                bulunan.add(ad)
                for i in range(m.start(), m.end()):
                    dolu[i] = True
    if not bulunan and yuzey.strip():
        bulunan.add(beceri_normalize(yuzey, dil))
    return beceri_sadelestir(bulunan)


# ---------------------------------------------------------------- deneyim
_BIRIM = r"(?:yıl|yil|sene|ay|years?|yrs?|months?)"
DENEYIM_SAYI = re.compile(
    rf"(?P<a>{SAYI_RE})\s*(?:(?:-|–|/|ile|ila|to)\s*(?P<b>{SAYI_RE})\s*)?\+?\s*(?P<birim>{_BIRIM})",
    re.I)


def deneyim_degeri(yuzey: str) -> float | None:
    """'en az 2 yıl' -> 2 ; '2-5 yıl' -> 2 ; '6 ay' -> 0.5 ; 'iki sene' -> 2."""
    m = DENEYIM_SAYI.search(tr_lower(yuzey))
    if not m:
        return None
    a = sayi_coz(m["a"])
    if a is None:
        return None
    if m["birim"] == "ay" or m["birim"].startswith("month"):
        a = round(a / 12, 2)
    return a


TERCIH = re.compile(
    r"tercih\s*(?:edil|sebeb|neden|olun)|tercihen|tercihimiz|avantaj|artı\s*(?:puan|değer)|"
    r"öncelik|olursa\s*(?:daha\s*)?iyi|olması\s*(?:halinde|durumunda)|"
    # İngilizce genişleme
    r"\bpreferred\b|\bpreferably\b|\bideally\b|nice[\s-]to[\s-]have|\ba\s+(?:big\s+|strong\s+|huge\s+)?plus\b|"
    r"\bbonus\b|\bdesirable\b|\badvantage(?:ous)?\b", re.I)
ISTENEN = re.compile(
    r"yeterli|zorunlu|şart|gerekli|aran(?:makta|ır|acak)|en\s*az|minimum|asgari|olmalı|"
    r"sahip|mutlaka|olan", re.I)


def nitelik(metin: str, bas: int, son: int) -> str:
    """Deneyim ifadesinin istenen mi tercih mi olduğunu yan cümlecik bağlamından bulur.

    '5 yıl tercih edilir, 2 yıl yeterlidir' -> (5: tercih), (2: istenen).
    Niteleyici yoksa varsayılan 'istenen'.
    """
    yan = yan_cumlecik(metin, bas, son)
    if TERCIH.search(yan):
        return "tercih"
    return "istenen"


# ---------------------------------------------------------------- maaş
_PARA = {"tl": "TRY", "₺": "TRY", "try": "TRY", "lira": "TRY", "türk lirası": "TRY",
         "usd": "USD", "$": "USD", "dolar": "USD", "eur": "EUR", "€": "EUR", "euro": "EUR"}
_SAYI_TUTAR = r"\d{1,3}(?:[.\s]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?\s*(?:bin|k)\b|\d{4,7}"


def tutar_coz(s: str) -> float | None:
    s = tr_lower(s.strip())
    carpan = 1
    if re.search(r"(bin|k)$", s):
        carpan, s = 1000, re.sub(r"\s*(bin|k)$", "", s)
    s = re.sub(r"[.\s](?=\d{3}\b)", "", s).replace(",", ".")
    try:
        return float(s) * carpan
    except ValueError:
        return None


def maas_degeri(yuzey: str) -> dict | None:
    """'45.000 - 55.000 TL net' -> {min:45000, max:55000, para:'TRY', tip:'net'}."""
    s = tr_lower(yuzey)
    if "asgari" in s:
        return {"min": "ASGARI", "max": "ASGARI", "para": "TRY", "tip": "net"}
    sayilar = [tutar_coz(m.group()) for m in re.finditer(_SAYI_TUTAR, s)]
    sayilar = [x for x in sayilar if x and x >= 1000]
    if not sayilar:
        return None
    para = "TRY"
    for k, v in _PARA.items():
        if k in s:
            para = v
            break
    tip = "net" if "net" in s else ("brüt" if re.search(r"br[üu]t", s) else None)
    return {"min": min(sayilar[:2]), "max": max(sayilar[:2]), "para": para, "tip": tip}


# ---------------------------------------------------------------- maaş (İngilizce genişleme)
_PARA_EN = [("£", "GBP"), ("gbp", "GBP"), ("€", "EUR"), ("eur", "EUR"), ("chf", "CHF"),
            ("cad", "CAD"), ("aud", "AUD"), ("$", "USD"), ("usd", "USD")]
TUTAR_EN = r"\d{1,3}(?:[,.]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?\s*[kK]\b|\d+(?:\.\d+)?"


def tutar_coz_en(s: str) -> float | None:
    s = s.strip().lower()
    carpan = 1000 if s.endswith("k") else 1
    s = s.rstrip("k").strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):       # Avrupa biçimi 65.000
        s = s.replace(".", "")
    s = s.replace(",", "")
    try:
        return float(s) * carpan
    except ValueError:
        return None


def maas_degeri_en(yuzey: str) -> dict | None:
    """'€65K – €82.5K' -> {min:65000,max:82500,para:EUR,tip:'yillik'} ; '$14-$20 per hour' -> saatlik."""
    s = yuzey.lower()
    sayilar = [tutar_coz_en(m.group()) for m in re.finditer(TUTAR_EN, s)]
    sayilar = [x for x in sayilar if x and x >= 5]
    if not sayilar:
        return None
    para = next((v for k, v in _PARA_EN if k in s), None)
    if re.search(r"per\s+hour|/\s*h(?:ou)?r\b|hourly|an\s+hour", s):
        tip = "saatlik"
    elif re.search(r"per\s+month|/\s*month|monthly", s):
        tip = "aylik"
    elif re.search(r"per\s+(?:year|annum)|/\s*y(?:ea)?r\b|annual|annually|p\.?\s?a\.?\b|yearly|\d\s*k\b", s):
        tip = "yillik"
    else:
        tip = None
    ilk2 = sayilar[:2]
    return {"min": min(ilk2), "max": max(ilk2), "para": para, "tip": tip}


# ---------------------------------------------------------------- pozisyon
_POZ_GURULTU = re.compile(
    r"\b(aranıyor|aranmaktadır|arıyoruz|alınacaktır|alınacak|alımı|alim|ilanı|acil|"
    r"bay|bayan|kadın|erkek|kadın/erkek|bay/bayan|tam\s*zamanlı|yarı\s*zamanlı|part\s*time|"
    r"full\s*time|istihdam\s*edilecektir|iş\s*ilanı|arayışımız\s*bulunmaktadır)\b", re.I)


def pozisyon_normalize(yuzey: str, dil: str = "tr") -> str:
    s = re.sub(r"\(.*?\)", " ", yuzey)
    s = _POZ_GURULTU.sub(" ", s)
    s = re.sub(r"[^\p{L}\d#+./ ]", " ", s)
    kucuk = s.lower() if dil == "en" else tr_lower(s)   # İngilizcede I -> i (ı değil)
    return re.sub(r"\s+", " ", kucuk).strip(" ./")
