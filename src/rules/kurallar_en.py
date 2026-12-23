"""Yaklaşım A — İngilizce genişleme: aynı öncül/şablon/devam yapısı, İngilizce dolgu ve bağlam.

Türkçe kurallardan farkı (raporda 'dile taşınabilirlik' bulgusu olarak kullanılır):
  * Çekim eki yok: 'İstanbul'daki' sorunu yerine 'Berlin-based company' (şirket merkezi) sorunu var.
  * İngilizce ilanlar bölüm başlıklıdır ('Requirements', 'Nice to have', 'Bonus points'):
    istenen/tercih ayrımı yan cümleciğe EK OLARAK bölüm başlığından da yapılır.
  * Maaş çoğunlukla yıllık ve 'K' kısaltmalı (€65K – €90K), saatlik de olabilir.
Ortak normalizasyon (src.normalize.normal) dil='en' ile kullanılır.
"""
from __future__ import annotations

import functools

import regex as re

from src.common.metin import SAYI_RE, cumleler, kapsayan, sozluk
from src.normalize.normal import (TERCIH, UZAKTAN, beceri_desenleri, deneyim_degeri, maas_degeri_en,
                                  pozisyon_normalize, sehir_normalize)
from src.rules.sablon import Sablon

DIL = "en"

# =================================================================== POZİSYON
POZ_BASLIK = Sablon("EN_POZ_BASLIK", "pozisyon", r"[^\n]{2,120}", oncul=r"^", devam=r"\n",
                    aciklama="öncül: belge başı, devam: satır sonu (başlık satırı)")
_POZ_GURULTU_EN = re.compile(r"\b(?:m/f/d|f/m/d|m/w/d|w/m/d|all\s+genders|remote|hybrid|"
                             r"full[\s-]?time|part[\s-]?time|freelance|contract)\b", re.I)


def pozisyon_bul(metin: str) -> list[dict]:
    for bas, son, ham in POZ_BASLIK.bul(metin):
        s = _POZ_GURULTU_EN.sub(" ", ham)
        s = re.sub(r"^[A-ZÄÖÜ]{3,}\s+-\s+", "", s)          # "HANNOVER - Fleet ..." -> şehir öneki
        s = re.split(r"\s+[-–|]\s+(?=[A-Z][\w ]*$)", s)[0] if " - " in s or " – " in s else s
        deger = pozisyon_normalize(s, DIL)
        if deger and len(deger) > 2:
            return [{"alan": "pozisyon", "deger": deger, "ham": ham, "bas": bas, "son": son,
                     "kaynak": POZ_BASLIK.ad}]
    return []


# =================================================================== DENEYİM
_BIRIM = r"(?:years?|yrs?|months?)"
_SAYI = rf"{SAYI_RE}(?:\s*\+)?(?:\s*(?:-|–|to)\s*{SAYI_RE}(?:\s*\+)?)?"
_DENEYIM_K = r"(?:experience|exp\b|background|track\s+record|hands-on|working\s+(?:as|in|with)|in\s+(?:a|an)\s+\w+\s+role)"
DENEYIM_SABLONLAR = [
    # "5+ years of experience", "3-5 years' professional experience in ..."
    Sablon("EN_DEN_SONRA", "deneyim", rf"{_SAYI}\s*{_BIRIM}", oncul=r"(?<![\w.])",
           devam=rf"(?=['’]?\s*(?:of\s+)?[^.\n;]{{0,60}}?{_DENEYIM_K})", uzunluk=3,
           aciklama="devam: aynı cümlede 60 karakter içinde experience/background..."),
    # "experience: 3 years", "experience of at least 2 years", "Ruby (5+ years, expert-level)"
    Sablon("EN_DEN_ONCE", "deneyim", rf"{_SAYI}\s*{_BIRIM}",
           oncul=rf"(?:{_DENEYIM_K}[^.\n;]{{0,40}}?|\((?=[^)]*\)))", devam=r"(?![\w-])", uzunluk=3,
           aciklama="öncül: experience sözcüğü ya da parantez içi '(5+ years)'"),
]
_SURE_DEGIL_EN = re.compile(r"^\s*(?:old|of\s+age|warranty|contract|ago|in\s+business|of\s+(?:growth|history))", re.I)
_SIRKET_EN = re.compile(r"\b(?:we|we've|we have|our|company|founded|since|team\s+has|business|"
                        r"for\s+(?:over|more\s+than)|grow\s+with\s+us|build(?:ing)?\s+for)\b", re.I)
_ADAY_EN = re.compile(r"\b(?:you|your|candidate|applicant|required|requirements?|must|minimum|at\s+least)\b", re.I)
_BOLUM_TERCIH = re.compile(r"nice[\s-]to[\s-]have|bonus|preferred|plus|desirable|ideal(?:ly)?|"
                           r"what\s+would\s+make\s+you\s+stand\s+out|extra\s+points|advantage", re.I)
_BOLUM_ISTENEN = re.compile(r"require|must|qualification|what\s+you\s+(?:bring|need|have)|"
                            r"you\s+(?:have|bring|are)|looking\s+for|about\s+you|profile|skills|"
                            r"experience|who\s+you\s+are", re.I)
_YAN_SINIR_EN = re.compile(r",|;|\bbut\b|\bwhile\b|\bwhereas\b|\bor\b|\(|\)", re.I)


def _baslik_mi(satir: str) -> bool:
    s = satir.strip()
    return bool(s) and len(s) <= 60 and not s.startswith(("-", "•", "·", "*")) and \
        (s.endswith(":") or not re.search(r"[.!?]$", s)) and len(s.split()) <= 8


def bolum_basligi(metin: str, bas: int) -> str:
    """Aralığın üstündeki en yakın bölüm başlığı ('Nice to have', 'Requirements:' ...)."""
    satirlar = metin[:bas].split("\n")
    for satir in reversed(satirlar[:-1][-25:]):
        if _baslik_mi(satir):
            return satir.strip()
    return ""


def nitelik_en(metin: str, bas: int, son: int) -> str:
    """İngilizce: önce yan cümlecik (preferred/ideally/a plus), sonra bölüm başlığı (Nice to have)."""
    cumle = _satir_cumle(metin, bas, son)
    cb = metin.find(cumle, max(0, bas - len(cumle)))
    yb, ys = bas - cb, son - cb
    parca_bas, parca_son = 0, len(cumle)
    for m in _YAN_SINIR_EN.finditer(cumle):
        if m.end() <= yb:
            parca_bas = m.end()
        elif m.start() >= ys:
            parca_son = m.start()
            break
    if TERCIH.search(cumle[parca_bas:parca_son]):
        return "tercih"
    # Sona eklenen niteleyici tüm maddeyi kapsar: "2 to 4 years of professional, non-academic writing
    # experience preferred" — sıfat listesindeki virgül yan cümle sınırı değildir (ilk sürümdeki hata).
    kalan = cumle[ys:]
    if _SON_TERCIH.search(kalan) and not _ZORUNLU_EN.search(kalan):
        return "tercih"
    # Listeyi açan giriş satırı: "Ideally, you will have the following:" altındaki maddeler tercihtir.
    giris = _giris_satiri(metin, bas)
    if giris and TERCIH.search(giris) and not _ZORUNLU_EN.search(giris):
        return "tercih"
    baslik = bolum_basligi(metin, bas)
    if baslik and _BOLUM_TERCIH.search(baslik) and not _BOLUM_ISTENEN.search(baslik.replace("experience", "")):
        return "tercih"
    return "istenen"


_SON_TERCIH = re.compile(r"(?:\bpreferred|\b(?:is\s+)?a\s+(?:big\s+|strong\s+|huge\s+)?plus|\bdesirable|"
                         r"\bnice[\s-]to[\s-]have|\b(?:is\s+)?an?\s+advantage|\b(?:is\s+)?a\s+bonus)\s*[.!)]?\s*$", re.I)
_ZORUNLU_EN = re.compile(r"\b(?:required|requirement|must|mandatory|essential|minimum|at\s+least)\b", re.I)


def _giris_satiri(metin: str, bas: int) -> str:
    """Aralığın satırı bir liste maddesiyse, listeyi açan ':' ile biten madde-dışı satır (yoksa '')."""
    satirlar = metin[:bas].split("\n")
    if not satirlar[-1].lstrip().startswith(("-", "•", "·", "*")):
        return ""
    for satir in reversed(satirlar[:-1][-25:]):
        s = satir.strip()
        if not s or s.startswith(("-", "•", "·", "*")):
            continue
        return s if s.endswith(":") else ""
    return ""


def _satir_cumle(metin: str, bas: int, son: int) -> str:
    """Cümle ile satırın kesişimi: madde işaretli listelerde nokta olmadığından cümle bölücü
    birden çok maddeyi birleştirebilir; bağlam yalnız aralığın kendi satırından alınır."""
    cb, cs = kapsayan(cumleler(metin), bas, son)
    lb = metin.rfind("\n", 0, bas) + 1
    ls = metin.find("\n", son)
    ls = len(metin) if ls == -1 else ls
    return metin[max(cb, lb):min(cs, ls)]


def deneyim_bul(metin: str, istisna: bool = True) -> list[dict]:
    cikti, goruldu = [], set()
    for s in DENEYIM_SABLONLAR:
        for bas, son, ham in s.bul(metin):
            if any(b <= bas < e or b < son <= e for b, e in goruldu):
                continue
            deger = deneyim_degeri(ham)
            if deger is None or deger > 40:
                continue
            if istisna:
                if _SURE_DEGIL_EN.match(metin[son:]):
                    continue
                cumle = _satir_cumle(metin, bas, son)
                if _SIRKET_EN.search(cumle) and not _ADAY_EN.search(cumle):
                    continue
            goruldu.add((bas, son))
            cikti.append({"alan": "deneyim", "deger": deger, "nitelik": nitelik_en(metin, bas, son),
                          "ham": ham, "bas": bas, "son": son, "kaynak": s.ad})
    return cikti


# =================================================================== ŞEHİR
@functools.cache
def _sehir_alt() -> tuple[str, set[str]]:
    d = sozluk("sehirler_en")
    adlar = sorted({str(v) for ad, vs in d["sehirler"].items() for v in [ad, *(vs or [])]},
                   key=len, reverse=True)
    return "|".join(re.escape(a) for a in adlar), set(d.get("belirsiz", []))


_MERKEZ_EN = re.compile(r"^-?\s*(?:based\s+(?:company|startup|firm|team)|headquartered|HQ\b)", re.I)
_MERKEZ_ONCE = re.compile(r"(?:headquartered|founded|born|started|offices?|HQ|hubs?|teams?\s+(?:is\s+)?based|"
                          r"company)(?:\s+[\w-]+){0,3}?\s+(?:in|from|across)\s+$", re.I)
_KONUM_EN = re.compile(r"(?:location|based\s+in|office\s+in|located\s+in|on-site\s+in|onsite\s+in|"
                       r"work\s+(?:from|in)\s+(?:our|the)?\s*(?:\w+\s+)?office|role\s+is\s+based\s+in|"
                       r"relocate\s+to|in\s+our)\s*[:\-]?\s*$", re.I)
_UZAKTAN_EN = re.compile(r"\b(?:fully\s+remote|100%\s+remote|remote[\s-](?:first|friendly|role|position|work(?:ing)?)|"
                         r"work\s+(?:from\s+home|remotely)|remote\s*\(|location\s*:\s*remote|\bremote\b(?=\s*$))", re.I | re.M)
_OLUMSUZ_EN = re.compile(r"\b(?:not|no|isn't|aren't|don't|cannot|can't|without|non|hybrid|occasional)\b|"
                         r"up\s+to\s+(?:\w+\s+)?days?|this\s+role\s+isn['’]t\s+for\s+you|want\s+a\s+remote", re.I)
_SAYIM_ARA = re.compile(r"^\s*(?:,\s*(?:and\s+|&\s*)?|and\s+|&\s*|/\s*)$", re.I)


def _sayim_disla(eslesmeler: list[tuple[int, int, str]], metin: str) -> list[tuple[int, int, str]]:
    """'teams in London, Boston, New York, and San Francisco' gibi >=3 şehirlik sayımlar şirketin
    ayak izidir, işin yeri değil -> hepsi atılır (S4'teki 'bağlam şartı'nın İngilizce karşılığı)."""
    gruplar, cari = [], []
    for e in sorted(eslesmeler):
        if cari and _SAYIM_ARA.match(metin[cari[-1][1]:e[0]]):
            cari.append(e)
        else:
            if cari:
                gruplar.append(cari)
            cari = [e]
    if cari:
        gruplar.append(cari)
    return [e for g in gruplar if len(g) < 3 for e in g]


def sehir_bul(metin: str) -> list[dict]:
    """S3 düzeyinin İngilizce karşılığı: büyük harfli gazetteer adı + şirket merkezi istisnası +
    belirsiz adlarda konum bağlamı şartı + uzaktan çalışma (olumsuzluk kontrolüyle)."""
    alt, belirsiz = _sehir_alt()
    sablon = Sablon("EN_SEHIR", "sehir", f"(?:{alt})", oncul=r"(?<![\p{L}-])", devam=r"(?![\p{L}])",
                    uzunluk=3, bayrak=0)
    cikti = []
    for bas, son, ham in _sayim_disla(list(sablon.bul(metin)), metin):
        once, sonra = metin[max(0, bas - 60):bas], metin[son:son + 40]
        if _MERKEZ_EN.match(sonra) or _MERKEZ_ONCE.search(once):
            continue  # "Arizona-based company", "headquartered in Amsterdam", "offices in London, Zurich"
        if ham in belirsiz and not _KONUM_EN.search(once):
            continue
        deger = sehir_normalize(ham, dil=DIL)
        if deger:
            cikti.append({"alan": "sehir", "deger": deger, "ham": ham, "bas": bas, "son": son,
                          "kaynak": sablon.ad})
    for m in _UZAKTAN_EN.finditer(metin):
        if _OLUMSUZ_EN.search(_satir_cumle(metin, m.start(), m.end())):
            continue  # "uzaktan çalışma yoktur" tuzağının İngilizcesi
        cikti.append({"alan": "sehir", "deger": UZAKTAN, "ham": m.group(), "bas": m.start(),
                      "son": m.end(), "kaynak": "EN_UZAKTAN"})
    return cikti


# =================================================================== BECERİ
_SIRKET_BAGLAM_EN = re.compile(r"^\s*(?:\p{L}+\s+){0,2}?(?:company|companies|industry|market|startup|"
                               r"customers|clients|users)\b", re.I)


def beceri_bul(metin: str) -> list[dict]:
    dolu = [False] * len(metin)
    cikti = []
    for ad, desen in beceri_desenleri(DIL):
        for m in desen.finditer(metin):
            if any(dolu[m.start():m.end()]):
                continue
            if _SIRKET_BAGLAM_EN.match(metin[m.end():m.end() + 30]):
                continue
            for i in range(m.start(), m.end()):
                dolu[i] = True
            cikti.append({"alan": "beceri", "deger": ad, "ham": m.group(), "bas": m.start(),
                          "son": m.end(), "kaynak": "EN_BEC_SOZLUK"})
    return cikti


# =================================================================== MAAŞ
_SEMBOL = r"(?:[$€£]|USD|EUR|GBP|CHF|CAD)"
_TUTAR = r"\d{1,3}(?:[,.]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?\s*[kK]\b|\d+(?:\.\d+)?"
_PARA_TUTAR = rf"{_SEMBOL}\s?(?:{_TUTAR})|(?:{_TUTAR})\s?{_SEMBOL}"
_ARALIK = rf"(?:{_PARA_TUTAR})(?:\s*(?:-|–|—|to|and)\s*(?:{_PARA_TUTAR}|{_TUTAR}))?"
_MAAS_K_EN = r"(?:salary|compensation|pay|base|rate|OTE|earn(?:ings)?|wage|range|gross|net)"
_MAAS_DEGIL_EN = re.compile(r"(?:bonus|stipend|budget|allowance|reimburs\w*|funding|raised|revenue|"
                            r"valuation|series\s+\w|million|billion|run\s+rate|contribution|market|"
                            r"per\s+meal|minimum\b(?=[^.\n]{0,10}$)|guaranteed)", re.I)
MAAS_SABLONLAR_EN = [
    Sablon("EN_MAAS_ONCUL", "maas", _ARALIK, oncul=rf"(?i:{_MAAS_K_EN})[^.\n\d$€£]{{0,40}}?",
           aciklama="öncül: salary/compensation/pay/range sözcüğü"),
    Sablon("EN_MAAS_PARA", "maas", _ARALIK,
           devam=r"(?=\s*(?:\(?\s*(?:USD|EUR|GBP|CAD|CHF)\s*\)?)?\s*(?:gross\s+|net\s+)?(?:per|/|an?\s+|annually|yearly|monthly|hourly))",
           aciklama="devam: per year / per hour / annually"),
]


def maas_bul(metin: str) -> list[dict]:
    cikti, goruldu = [], []
    for s in MAAS_SABLONLAR_EN:
        for bas, son, ham in s.bul(metin):
            if any(b <= bas < e for b, e in goruldu):
                continue
            onceki = metin[max(0, bas - 40):bas]
            sonraki = metin[son:son + 25]
            if _MAAS_DEGIL_EN.search(onceki) or re.match(r"\s*(?:bonus|stipend|in\s+funding|million|billion|[mb]n?\b)", sonraki, re.I):
                continue
            deger = maas_degeri_en(ham + " " + re.sub(r"\d", "", metin[son:son + 30]) + " " + ham)
            if deger:
                goruldu.append((bas, son))
                cikti.append({"alan": "maas", "deger": deger, "ham": ham, "bas": bas, "son": son,
                              "kaynak": s.ad})
    return cikti


# =================================================================== ANA
def cikar(metin: str) -> list[dict]:
    return pozisyon_bul(metin) + sehir_bul(metin) + deneyim_bul(metin) + beceri_bul(metin) + maas_bul(metin)
