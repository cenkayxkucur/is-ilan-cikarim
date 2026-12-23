"""Yaklaşım A: Kural tabanlı bilgi çıkarımı.

Her alan için şablonlar `Sablon` (öncül / şablon / devam) olarak tanımlanır.
Deneyim ve şehir alanlarında L1→L4 / S1→S4 şablon MERDİVENLERİ vardır: her basamak bir
öncekine kısıt ekler (üretken → güvenilir). Üretim sistemi orta basamakları + istisna
kurallarını kullanır; merdivenler §11 deneyinde tek tek ölçülür.
"""
from __future__ import annotations

import functools

import regex as re

from src.common.metin import SAYI_RE, cumleler, kapsayan, sozluk, tr_lower, yan_cumlecik
from src.common.ozet import ozetle
from src.normalize.normal import (UZAKTAN, beceri_desenleri, deneyim_degeri, maas_degeri,
                                  nitelik, pozisyon_normalize, sehir_normalize)
from src.rules.sablon import Sablon

# =================================================================== DENEYİM
SAYI_ARALIK = rf"{SAYI_RE}(?:\s*(?:-|–|/|ile|ila)\s*{SAYI_RE})?\s*\+?"
BIRIM = r"\s*(?:yıl|sene|ay)\p{L}*"
DENEYIM_K = r"(?:deneyim|tecrübe|tecrube|tecrüb)\p{L}*"
NICELEYICI = r"(?:en\s+az|minimum|min\.?|asgari|en\s+az\s+toplam)\s*"

DENEYIM_MERDIVEN: dict[str, list[Sablon]] = {
    "L1": [Sablon("DEN_L1", "deneyim", SAYI_ARALIK + BIRIM, uzunluk=1,
                  aciklama="sayı + yıl/sene/ay (kısıt yok)")],
    "L2": [Sablon("DEN_L2a", "deneyim", SAYI_ARALIK + BIRIM, uzunluk=2,
                  devam=rf"[^.\n;:!?]{{0,60}}?{DENEYIM_K}",
                  aciklama="aynı cümlede SONRA deneyim/tecrübe sözcüğü"),
           Sablon("DEN_L2b", "deneyim", SAYI_ARALIK + BIRIM, uzunluk=2,
                  oncul=rf"{DENEYIM_K}[^.\n;!?]{{0,40}}?",
                  aciklama="aynı cümlede ÖNCE deneyim/tecrübe sözcüğü")],
    "L3": [Sablon("DEN_L3", "deneyim", SAYI_ARALIK + BIRIM, uzunluk=3,
                  devam=rf"(?:\s+\p{{L}}+){{0,3}}?\s+(?:iş\s+)?{DENEYIM_K}",
                  aciklama="hemen sonraki 0-3 sözcük içinde deneyim/tecrübe")],
    "L4": [Sablon("DEN_L4", "deneyim", SAYI_ARALIK + BIRIM, uzunluk=4,
                  oncul=NICELEYICI,
                  devam=rf"(?:\s+\p{{L}}+){{0,3}}?\s+(?:iş\s+)?{DENEYIM_K}",
                  aciklama="L3 + öncül niceleyici (en az / minimum)")],
}

# Şirketin kendi deneyimi, süre bildiren diğer ifadeler: istisna (yalnız üretim sisteminde)
_SIRKET = re.compile(r"\b(firmamız|şirketimiz|kuruluşumuz|grubumuz|markamız|firma\s+olarak|"
                     r"şirket\s+olarak|kurulan|kuruluşundan|faaliyet\s+göster|sektörün\s+lider)", re.I)
_ADAY = re.compile(r"\b(aday|personel|çalışma\s+arkadaş|sahip|deneyimli|tecrübeli|"
                   r"deneyimi\s+olan|tecrübesi\s+olan|aranan|arıyoruz)", re.I)
_SURE_DEGIL = re.compile(r"^\s*(?:yıl|sene|ay)(?:dır|dir|dan\s+beri|den\s+beri|da\s+bir|de\s+bir|"
                         r"lık\s+(?:izin|sözleşme|deneme|garanti)|süreli|\s+süreyle|"
                         r"(?:lık|lik)?\s+(?:lisans|ön\s*lisans|önlisans|eğitim|üniversite|fakülte|"
                         r"okul|yüksekokul|bölüm|mezun))", re.I)


def deneyim_bul(metin: str, sablonlar: list[Sablon] | None = None, istisna: bool = True) -> list[dict]:
    sablonlar = sablonlar or DENEYIM_MERDIVEN["L2"]
    goruldu, cikti = set(), []
    for s in sablonlar:
        for bas, son, ham in s.bul(metin):
            if (bas, son) in goruldu:
                continue
            goruldu.add((bas, son))
            deger = deneyim_degeri(ham)
            if deger is None or deger > 40:
                continue
            if istisna:
                bm = re.search(r"(?:yıl|sene|ay)\p{L}*$", ham, re.I)
                birim_sonrasi = metin[son - len(bm.group()):] if bm else metin[son:]
                if _SURE_DEGIL.match(birim_sonrasi):
                    continue
                yan = yan_cumlecik(metin, bas, son)
                if _SIRKET.search(yan) and not _ADAY.search(yan):
                    continue
            cikti.append({"alan": "deneyim", "deger": deger, "nitelik": nitelik(metin, bas, son),
                          "ham": ham, "bas": bas, "son": son, "kaynak": s.ad})
    return cikti


# =================================================================== ŞEHİR
@functools.cache
def _yer_adlari() -> tuple[list[str], set[str]]:
    d = sozluk("iller")
    adlar = list(d["iller"]) + list(d["varyant"])
    for ilceler in sozluk("ilceler").values():
        adlar += ilceler
    belirsiz = set(d["belirsiz"]) | {"Fatih", "Yıldırım", "Kartal", "Konak", "Kemer", "Körfez",
                                     "Tuzla", "Merkezefendi", "Pamukkale", "Menderes", "Talas",
                                     "Selçuklu", "Karatay", "Kestel", "Belek", "Kaş", "Ergene",
                                     "Canik", "Akyazı", "Ortaca", "Datça", "Gemlik", "Esenler"}
    return sorted(set(adlar), key=len, reverse=True), belirsiz


def _tr_upper(s: str) -> str:
    return s.replace("i", "İ").replace("ı", "I").upper()


@functools.cache
def _yer_alt(buyuk_harf_duyarli: bool) -> str:
    adlar, _ = _yer_adlari()
    if not buyuk_harf_duyarli:
        return "|".join(re.escape(a) for a in adlar)
    return "|".join(re.escape(v) for a in adlar for v in {a, _tr_upper(a)})


_HAL_EKI = r"(?:['’](?:\p{Ll}{1,8})|(?:da|de|ta|te|dan|den|tan|ten|daki|deki|a|e|ya|ye|ı|i|u|ü|nın|nin|nun|nün|ın|in|un|ün|lı|li|lu|lü)\b)?"
_YER_BAGLAM = re.compile(
    r"\b(ofis|şube|mağaza|fabrika|depo|tesis|merkez|lokasyon|bölge|il|ilçe|yaka|avrupa|anadolu|"
    r"çalışma\s+yeri|çalışmak\s+üzere|çalışacak|ikamet|yaşayan|oturan|civar|yakın|"
    r"istihdam|görevlendirilmek)\p{L}*", re.I)
_YER_DEGIL = re.compile(r"^\s*(?:Bey|Hanım|Üniversitesi|Caddesi|Cad\.|Bulvarı|Sokak|Sok\.|"
                        r"Mahallesi|Mah\.|Lisesi|Belediyesi\s+Spor)", re.U)
_LOKATIF = re.compile(r"^(?:['’]?(?:da|de|ta|te|daki|deki|dan|den|tan|ten|dadır|dedir))\b", re.I)

SEHIR_MERDIVEN: dict[str, list[Sablon]] = {
    "S1": [Sablon("SEH_S1", "sehir", f"(?:{{ALT_CI}})", oncul=r"(?<!\p{L})", devam=r"\p{L}{0,8}(?!\p{L})",
                  uzunluk=1, aciklama="sözlük adı, büyük/küçük harf duyarsız, her ek")],
    "S2": [Sablon("SEH_S2", "sehir", f"(?:{{ALT_CS}})", oncul=r"(?<!\p{L})",
                  devam=_HAL_EKI + r"(?!\p{L})", uzunluk=2, bayrak=0,
                  aciklama="büyük harfle yazılmış ad + yalnız geçerli hal ekleri")],
    "S3": [Sablon("SEH_S3", "sehir", f"(?:{{ALT_CS}})", oncul=r"(?<!\p{L})",
                  devam=_HAL_EKI + r"(?!\p{L})", uzunluk=3, bayrak=0,
                  aciklama="S2 + belirsiz adlarda bağlam şartı + kişi/adres istisnası + 'Konum:' öncül şablonu")],
    "S4": [Sablon("SEH_S4", "sehir", f"(?:{{ALT_CS}})", oncul=r"(?<!\p{L})",
                  devam=_HAL_EKI + r"(?!\p{L})", uzunluk=4, bayrak=0,
                  aciklama="S3 + her adda konum bağlamı (bulunma eki ya da ofis/şube/bölge...)")],
}
for _ad, _liste in SEHIR_MERDIVEN.items():
    for _s in _liste:
        _s.dolgu = _s.dolgu.replace("{ALT_CI}", _yer_alt(False)).replace("{ALT_CS}", _yer_alt(True))

# Yüksek güvenilirlikli bağlam şablonu: "Konum: [ostim / yenimahalle]" (küçük harfe de izin verir)
_KONUM = Sablon("SEH_KONUM", "sehir", "(?:{ALT_CI})",
                oncul=r"(?:konum|lokasyon|çalışma\s+yeri|iş\s+yeri|adres|şehir)\s*:\s*[\[\(]?[^\n\]\):]{0,30}?",
                devam=r"(?!\p{L})", uzunluk=4)
_KONUM.dolgu = _KONUM.dolgu.replace("{ALT_CI}", _yer_alt(False))

_UZAKTAN = Sablon("SEH_UZAKTAN", "sehir", r"uzaktan\s+çalış\p{L}*|remote|evden\s+çalış\p{L}*|home\s*office",
                  uzunluk=2)


def sehir_bul(metin: str, seviye: str = "S3") -> list[dict]:
    _, belirsiz = _yer_adlari()
    n = int(seviye[1])
    cikti = []
    for s in SEHIR_MERDIVEN[seviye]:
        for bas, son, ham in s.bul(metin):
            kok_m = re.match(_yer_alt(n > 1), ham, flags=0 if n > 1 else re.I)
            kok = kok_m.group() if kok_m else ham
            sonrasi = metin[bas + len(kok):]
            if n >= 3:
                if _YER_DEGIL.match(metin[son:]):
                    continue
                baglam = metin[max(0, bas - 50):son + 50]
                kok_std = kok if kok in belirsiz else kok.title()
                if kok_std in belirsiz and not (_LOKATIF.match(sonrasi) or _YER_BAGLAM.search(baglam)):
                    continue
            if n >= 4:
                baglam = metin[max(0, bas - 50):son + 50]
                if not (_LOKATIF.match(sonrasi) or _YER_BAGLAM.search(baglam)):
                    continue
            deger = sehir_normalize(kok)
            if deger:
                cikti.append({"alan": "sehir", "deger": deger, "ham": ham, "bas": bas, "son": son,
                              "kaynak": s.ad})
    if n >= 3:
        for bas, son, ham in _KONUM.bul(metin):
            deger = sehir_normalize(ham)
            if deger:
                cikti.append({"alan": "sehir", "deger": deger, "ham": ham, "bas": bas, "son": son,
                              "kaynak": _KONUM.ad})
    if n >= 2:
        for bas, son, ham in _UZAKTAN.bul(metin):
            cikti.append({"alan": "sehir", "deger": UZAKTAN, "ham": ham, "bas": bas, "son": son,
                          "kaynak": _UZAKTAN.ad})
    return cikti


# =================================================================== BECERİ
_SIRKET_BAGLAM = re.compile(r"^\s*(?:\p{L}+\s+){0,2}?(?:firma|şirket|sektör|grubu|markası|"
                            r"alanında\s+faaliyet|faaliyet|mağaza)", re.I)


def beceri_bul(metin: str) -> list[dict]:
    dolu = [False] * len(metin)
    cikti = []
    for ad, desen in beceri_desenleri():
        for m in desen.finditer(metin):
            if any(dolu[m.start():m.end()]):
                continue
            if _SIRKET_BAGLAM.match(metin[m.end():m.end() + 40]):
                continue  # "e-ticaret firmamız", "lojistik sektöründe" -> şirket tanımı
            for i in range(m.start(), m.end()):
                dolu[i] = True
            cikti.append({"alan": "beceri", "deger": ad, "ham": m.group(), "bas": m.start(),
                          "son": m.end(), "kaynak": "BEC_SOZLUK"})
    return cikti


# =================================================================== POZİSYON
POZ_BASLIK = Sablon("POZ_BASLIK", "pozisyon", r"[^\n]{2,120}", oncul=r"^", devam=r"\n",
                    aciklama="öncül: belge başı, devam: satır sonu (başlık satırı)")
POZ_METIN = Sablon("POZ_METIN", "pozisyon", r"(?:\p{L}+\s+){0,3}\p{L}+",
                   devam=r"\s+(?:arıyoruz|aranmaktadır|alınacaktır|aramaktayız|istihdam\s+edilecektir)",
                   aciklama="devam: arıyoruz/alınacaktır...")


def pozisyon_bul(metin: str) -> list[dict]:
    for s in (POZ_BASLIK, POZ_METIN):
        for bas, son, ham in s.bul(metin):
            deger = pozisyon_normalize(ham)
            if deger and len(deger) > 2:
                return [{"alan": "pozisyon", "deger": deger, "ham": ham, "bas": bas, "son": son,
                         "kaynak": s.ad}]
    return []


# =================================================================== MAAŞ
_TUTAR = r"\d{1,3}(?:[.\s]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?\s*(?:bin|k)\b|\d{4,7}"
_TUTAR_ARALIK = rf"(?:{_TUTAR})(?:\s*(?:TL|₺)?\s*(?:-|–|ile|ila|/)\s*(?:{_TUTAR}))?"
_PARA = r"(?:TL|₺|TRY|lira|türk\s+lirası|USD|\$|EUR|€|euro|dolar)"
_MAAS_K = r"(?:maaş|ücret|net|brüt|aylık|kazanç|gelir|hakediş)\p{L}*"
_MAAS_DEGIL = re.compile(r"(yemek|yol|prim|ikramiye|kart|harcırah|bonus|ciro|satış|sermaye|"
                         r"metrekare|m2|adet|ödül|kira|tazminat|bütçe)\p{L}*[^.\n]{0,20}$", re.I)

MAAS_SABLONLAR = [
    Sablon("MAAS_ONCUL", "maas", _TUTAR_ARALIK, oncul=rf"{_MAAS_K}[^.\n\d]{{0,25}}?",
           devam=rf"\s*{_PARA}?", aciklama="öncül: maaş/ücret/net... sözcüğü"),
    Sablon("MAAS_PARA", "maas", _TUTAR_ARALIK, devam=rf"\s*{_PARA}[^.\n]{{0,30}}?{_MAAS_K}",
           aciklama="devam: para birimi + maaş sözcüğü"),
    Sablon("MAAS_ASGARI", "maas", r"asgari\s+ücret(?!\s*(?:in|ten|den)?\s*(?:üzeri|üstü|fazla))",
           aciklama="asgari ücret"),
]


def maas_bul(metin: str) -> list[dict]:
    cikti, goruldu = [], set()
    for s in MAAS_SABLONLAR:
        for bas, son, ham in s.bul(metin):
            if any(b <= bas < e for b, e in goruldu):
                continue
            if _MAAS_DEGIL.search(metin[max(0, bas - 40):bas]):
                continue
            # sayılar yalnız yakalanan değerden; para birimi/net-brüt yakın bağlamdan (rakamsız)
            pencere = re.sub(r"\d", "", metin[max(0, bas - 25):son + 20])
            deger = maas_degeri(ham + " " + pencere)
            if deger:
                goruldu.add((bas, son))
                cikti.append({"alan": "maas", "deger": deger, "ham": ham, "bas": bas, "son": son,
                              "kaynak": s.ad})
    return cikti


# =================================================================== ANA
def cikar(metin: str) -> list[dict]:
    return (pozisyon_bul(metin) + sehir_bul(metin, "S3") + deneyim_bul(metin) +
            beceri_bul(metin) + maas_bul(metin))


def ozet(metin: str) -> dict:
    return ozetle(cikar(metin))
