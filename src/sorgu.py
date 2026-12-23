"""Doğal dil arama sorgusunu yapılandırılmış filtreye çevirir (Türkçe + İngilizce, bileşik sorgular).

Yöntem (kural tabanlı, projenin kendi sözlükleri ve şablonlarıyla):
 1) Maskeleme: önce deneyim, maaş ve "İngilizce ilanlar" gibi çok sözcüklü ifadeler bulunur ve maskelenir
    (sayıları başka alanlar yanlış okumasın).
 2) Varlık tanıma: şehir (TR il/ilçe + dünya şehirleri sözlüğü), beceri (beceri sözlüğü), pozisyon (meslek grubu
    terimleri + yanındaki niteleyici/baş sözcük: "senior Java developer", "CNC operatörü"), uzaktan çalışma.
 3) Olumsuzluk: varlığın hemen sağında "hariç/dışında/olmayan/gerektirmeyen", solunda "except/excluding/not/
    without" varsa varlık 'hariç' listesine gider.
 4) Bağlaç çözümleme (koordinasyon): ardışık aynı türden varlıkların arasındaki metne bakılır.
    Beceriler: "ve/and/ile/&" -> VE; "veya/ya da/or//" -> VEYA; virgüller listenin son bağlacını izler
    ("A, B veya C" = hepsi VEYA; "A, B ve C" = hepsi VE); karışıkta VEYA daha sıkı bağlar
    ("A ve B veya C" = A VE (B VEYA C)). Şehir ve pozisyonlar her zaman VEYA (ilan tek yerde/tek unvanda).

Çıktı: {sehirler, haric_sehirler, uzaktan, beceri_gruplari, haric_beceriler, pozisyonlar, haric_pozisyonlar,
        deneyim_min, deneyim_max, maas_min, maas_para, ilan_dili, egitim, calisma, haric_calisma, aciklama}
Geriye uyumluluk: beceriler (düz liste), pozisyon (ilk), deneyim + deneyim_modu da doldurulur.
"""
from __future__ import annotations

import functools

import regex as re

from src.common.metin import sozluk, tr_lower
from src.normalize.egitim import SEVIYELER, egitim_normalize
from src.normalize.meslek import _desenler as meslek_desenleri
from src.normalize.normal import beceri_desenleri, beceri_sadelestir, sehir_normalize, tutar_coz_en

# ------------------------------------------------------------------ yardımcılar
_KATLA1 = str.maketrans("şŞıİöÖüÜçÇğĞâÂîÎûÛIABCDEFGHJKLMNOPQRSTUVWXYZ",
                        "ssiioouuccggaaiiuuiabcdefghjklmnopqrstuvwxyz")


def katla1(s: str) -> str:
    """Uzunluğu koruyan katlama (konumlar orijinal metinle hizalı kalsın)."""
    return s.translate(_KATLA1).lower()


def _maskele(s: str, bas: int, son: int) -> str:
    return s[:bas] + " " * (son - bas) + s[son:]


_SAYI = r"\d+(?:[.,]5)?"
_YIL = r"(?:yıl\p{L}*|sene\p{L}*|years?|yrs?)"
_NEG_SAG = re.compile(r"^[\s,]*(?:\p{L}+\s+){0,1}?(?:hariç|dışında|olmayan|olmasın|değil|istemeyen|gerektirmeyen|"
                      r"olmaksızın|olmadan|harici)\b", re.I)
_NEG_SOL = re.compile(r"(?:\bexcept|\bexcluding|\bnot|\bno|\bwithout|\bnon|\boutside(?:\s+of)?)"
                      r"(?:\s+(?:in|from|at|based\s+in))?[\s-]*$", re.I)
_SADECE_BAGLAC = re.compile(r"^[\s,;]*(?:(?:ve|veya|ya\s+da|ile|and|or|nor)[\s,;]*)?$", re.I)
_DURAK = re.compile(r"^(?:bilen|olan|isteyen|kullanan|deneyimli|tecrübeli|aranan|ve|veya|ile|and|or|with|in|for|the|"
                    r"a|an|of|uzaktan|remote|ya|da|de|belgesi|belgeli|ehliyetli|hariç|dışında|harici|olmayan|"
                    r"değil|except|excluding|not|no|without|non|her|yerde|tüm|bütün|all|any)$", re.I)
_BAS_TEK = re.compile(r"(?:şoför\p{L}*|operatör\p{L}*|usta\p{L}*|eleman\p{L}*|personel\p{L}*|uzman\p{L}*|"
                      r"teknisyen\p{L}*|temsilci\p{L}*|geliştirici\p{L}*|mühendis\p{L}*|driver|operator|technician|"
                      r"assistant|developer|engineer)", re.I)
# beceri olduğunu gösteren sağ bağlam: "forklift ehliyeti olan", "excel bilen"
_BECERI_IPUCU = re.compile(r"^\s*(?:ehliyet\p{L}*|belge\p{L}*|sertifika\p{L}*|bilen|bilgisi|kullanan|kullanabilen|"
                           r"deneyimi|tecrübesi|skills?|knowledge|experience\s+with)\b", re.I)
_VEYA = re.compile(r"\b(?:veya|ya\s+da|yahut|yada|or)\b|/", re.I)
_VE = re.compile(r"\b(?:ve|ile|and|plus|as\s+well\s+as)\b|&", re.I)

# deneyim kalıpları (adlandırılmış gruplar: a, b)
_DENEYIM = [
    ("aralik", rf"(?:between\s+)?(?P<a>{_SAYI})\s*(?:ile|ila|-|–|to|and)\s*(?P<b>{_SAYI})\s*{_YIL}(?:\s+aras\p{{L}}*)?"),
    ("min_max", rf"en\s+az\s+(?P<a>{_SAYI})\s*(?:{_YIL})?[\s,]*(?:ve\s+)?en\s+fazla\s+(?P<b>{_SAYI})\s*{_YIL}"),
    ("bana", rf"(?P<a>{_SAYI})\s*{_YIL}(?:\s+\p{{L}}+){{0,2}}?\s+(?:deneyimim\p{{L}}*|tecrübem\p{{L}}*|uygun)"),
    ("bana", rf"(?:someone|candidate|me|i)\s+(?:with|have|having)\s+(?P<a>{_SAYI})\s*{_YIL}"),
    ("max", rf"(?:en\s+fazla|maksimum|maximum|max\.?|at\s+most|no\s+more\s+than|up\s+to|less\s+than)\s+"
            rf"(?P<a>{_SAYI})\s*{_YIL}"),
    ("max", rf"(?P<a>{_SAYI})\s*{_YIL}\s*(?:a\s+kadar|e\s+kadar|dan\s+az|den\s+az|or\s+less)"),
    ("min", rf"(?:en\s+az|minimum|min\.?|at\s+least)\s+(?P<a>{_SAYI})\s*\+?\s*{_YIL}"),
    ("min", rf"(?P<a>{_SAYI})\s*\+\s*{_YIL}?"),
    ("min", rf"(?P<a>{_SAYI})\s*{_YIL}\s*(?:ve\s+üzeri|ve\s+üstü|dan\s+fazla|den\s+fazla|or\s+more)"),
    ("min", rf"(?<!no\s)(?:more\s+than|over)\s+(?P<a>{_SAYI})\s*{_YIL}"),
    ("min", rf"(?P<a>{_SAYI})\s*{_YIL}(?:\s+\p{{L}}+){{0,2}}?\s+(?:deneyim|tecrübe|experience)\p{{L}}*"),
]
_DENEYIM = [(t, re.compile(d, re.I)) for t, d in _DENEYIM]
_SIFIR = re.compile(r"deneyimsiz|tecrübesiz|deneyim\s+(?:şartı\s+)?(?:olmayan|aranmayan|gerektirmeyen|yok)|"
                    r"tecrübe\s+(?:şartı\s+)?(?:olmayan|aranmayan|gerektirmeyen)|yeni\s+mezun|entry[\s-]level|"
                    r"no\s+experience(?:\s+required)?", re.I)

_PARA = {"tl": "TRY", "₺": "TRY", "lira": "TRY", "try": "TRY", "$": "USD", "usd": "USD", "dolar": "USD",
         "€": "EUR", "eur": "EUR", "euro": "EUR", "£": "GBP", "gbp": "GBP", "chf": "CHF"}
_TUTAR = r"\d{1,3}(?:[.,\s]\d{3})+|\d+(?:[.,]\d+)?\s*(?:bin|k)\b|\d{4,7}"
_PB = r"(?:tl|₺|lira|try|usd|\$|dolar|eur|€|euro|£|gbp|chf)"
_MAAS = [
    re.compile(rf"(?P<p1>{_PB})?\s?(?P<t>{_TUTAR})\s*(?P<p2>{_PB})?\s*(?:ve\s+)?(?:üzeri|üstü|den\s+fazla|dan\s+fazla|"
               rf"maaşlı|\+)", re.I),
    re.compile(rf"(?:maaş\p{{L}}*|ücret\p{{L}}*|salary|pay|compensation)\s*(?:en\s+az|over|above|at\s+least|"
               rf"minimum|from|of\s+at\s+least|>=?)?\s*(?P<p1>{_PB})?\s?(?P<t>{_TUTAR})\s*(?P<p2>{_PB})?", re.I),
    re.compile(rf"(?:over|above|at\s+least|minimum)\s+(?P<p1>{_PB})\s?(?P<t>{_TUTAR})\s*(?P<p2>{_PB})?", re.I),
]
_ILAN_DILI = re.compile(r"\b(?P<d>ingilizce|english|türkçe|turkish)\s+(?:dilindeki\s+)?(?:ilan\p{L}*|iş\p{L}*|jobs?|"
                        r"postings?|ads?|listings?)", re.I)
_MAAS_VAR = re.compile(r"maaş\p{L}*\s+(?:bilgisi\s+)?(?:yazan\p{L}*|belirtil\p{L}*|açık\p{L}*|yazılı|olan\p{L}*|"
                       r"görünen\p{L}*)(?!\p{L})|maaşı\s+belli|(?:salary|pay)\s+(?:is\s+)?(?:listed|shown|stated|disclosed|"
                       r"included|range\s+(?:listed|shown))|with\s+(?:a\s+)?(?:listed\s+)?salary", re.I)
_UZAKTAN = re.compile(r"\b(?:uzaktan|evden|home\s+office|remote(?:ly)?|work\s+from\s+home|wfh)\b", re.I)
_YERINDE = re.compile(r"\b(?:on[\s-]?site|in[\s-]office|ofisten|yerinde\s+çalış\p{L}*)\b", re.I)
_BAGLAM_ATLA = re.compile(r"\b(?:bilen|kullanan|isteyen|gerektiren|aranan|deneyimli|tecrübeli|olan|sahip|"
                          r"knowing|requiring|required|with|skills?|experience|ilan\p{L}*|jobs?|roles?|for|in|the|a|an|"
                          r"de|da|te|ta|'da|'de|üzerinde|konusunda)\b", re.I)

# ilan kartı alanları: eğitim seviyesi ("lise veya ön lisans mezunu", "en az lisans mezunu") ve çalışma şekli
_SEV = r"(?:ilköğretim|ilkokul|ortaokul|lise|ön\s*lisans|yüksek\s*lisans|lisans|üniversite|fakülte|yüksek\s*okul|doktora)"
_EGITIM = re.compile(rf"(?<!\p{{L}})(?P<az>en\s+az\s+)?(?P<l>{_SEV}(?:(?:\s*,\s*|\s+(?:veya|ya\s+da|ve)\s+){_SEV})*)\s+"
                     r"(?:mezun(?P<ben>\p{L}*um|\s+biri\p{L}*)?\p{L}*|düzey\p{L}*|seviye\p{L}*)(?!\p{L})", re.I)
_CALISMA = [("Tam Zamanlı", r"tam\s+zamanlı|full[\s-]?time"), ("Yarı Zamanlı", r"yarı\s+zamanlı|part[\s-]?time"),
            ("Staj", r"staj(?=\s+(?:ilan|program|imkan|yer|iş))|internships?"), ("Freelance", r"freelance\p{L}*"),
            ("Sözleşmeli", r"sözleşmeli")]
_CALISMA = [(ad, re.compile(rf"(?<!\p{{L}})(?:{d})(?!\p{{L}})(?:\s+çalış\p{{L}}*)?", re.I)) for ad, d in _CALISMA]

# pozisyon genişletme sözcükleri
_NITELEYICI = r"(?:senior|junior|lead|principal|staff|kıdemli|uzman|stajyer|intern|head|chief)"
_BAS = (r"(?:developer|engineer|geliştirici\p{L}*|mühendis\p{L}*|uzman\p{L}*|eleman\p{L}*|personel\p{L}*|"
        r"operatör\p{L}*|temsilci\p{L}*|asistan\p{L}*|tasarımcı\p{L}*|usta\p{L}*|şoför\p{L}*|writer|scientist|"
        r"analyst|analist\p{L}*|manager|müdür\p{L}*|sorumlu\p{L}*|designer|architect|specialist|consultant|"
        r"danışman\p{L}*|teknisyen\p{L}*|technician|administrator|yöneticisi)")


@functools.cache
def _sehir_deseni():
    """Türk illeri/ilçeleri/varyantları + dünya şehirleri (uzun adlar önce)."""
    d = sozluk("iller")
    tr = set(d["iller"]) | set(d["varyant"])
    for il, ilceler in sozluk("ilceler").items():
        tr |= set(ilceler)
    en = {str(v) for ad, vs in sozluk("sehirler_en")["sehirler"].items() for v in [ad, *(vs or [])]}
    belirsiz = set(d.get("belirsiz", [])) | set(sozluk("sehirler_en").get("belirsiz", []))
    adlar = sorted(tr | en, key=len, reverse=True)
    alt = "|".join(re.escape(a) for a in adlar)
    return re.compile(rf"(?<![\p{{L}}])(?P<ad>{alt})(?P<ek>['’]?\p{{Ll}}{{0,6}})(?![\p{{L}}])", re.I), belirsiz


def _sehir_std(ad: str) -> str | None:
    """Önce Türkiye (il, ilçe -> il), sonra dünya şehirleri; 'Istanbul' -> 'İstanbul'."""
    return sehir_normalize(ad) or sehir_normalize(ad, "en")


# ------------------------------------------------------------------ ana fonksiyon
def sorgu_coz(sorgu: str) -> dict:
    s = " " + (sorgu or "").strip() + " "
    f: dict = {}
    aciklama: list[str] = []

    # 1) maskeleme gerektiren çok sözcüklü kalıplar
    m = _ILAN_DILI.search(s)
    if m:
        f["ilan_dili"] = "en" if katla1(m["d"]) in ("ingilizce", "english") else "tr"
        s = _maskele(s, m.start(), m.end())
    for m in list(_SIFIR.finditer(s)):
        f["deneyim_max"] = 0.0
        s = _maskele(s, m.start(), m.end())
    for tur, d in _DENEYIM:
        for m in list(d.finditer(s)):
            a = float(m["a"].replace(",", "."))
            b = float(m["b"].replace(",", ".")) if "b" in m.groupdict() and m["b"] else None
            if tur in ("aralik", "min_max"):
                f["deneyim_min"], f["deneyim_max"] = min(a, b), max(a, b)
            elif tur == "min":
                f.setdefault("deneyim_min", a)
            elif tur in ("max", "bana"):
                f.setdefault("deneyim_max", a)
            s = _maskele(s, m.start(), m.end())
    for d in _MAAS:
        m = d.search(s)
        if not m:
            continue
        ham = m["t"].lower().replace(" ", "")
        if "bin" in ham:
            tutar = float(ham.replace("bin", "").replace(",", ".")) * 1000
        else:
            tutar = tutar_coz_en(ham)
        if tutar and tutar >= 100:
            f["maas_min"] = tutar
            pb = (m["p1"] or m["p2"] or "").lower()
            f["maas_para"] = _PARA.get(pb) or ("TRY" if re.search(r"maaş|ücret|bin\b", m.group(), re.I) else None)
            if not f["maas_para"]:
                f.pop("maas_para")
            s = _maskele(s, m.start(), m.end())
            break
    m = _MAAS_VAR.search(s)
    if m and "maas_min" not in f:
        f["maas_var"] = True
        s = _maskele(s, m.start(), m.end())

    m = _EGITIM.search(s)
    if m:
        sev = {SEVIYELER.index(egitim_normalize(x)) for x in re.findall(_SEV, m["l"], re.I)}
        aralik = range(min(sev), len(SEVIYELER)) if m["az"] else range(max(sev) + 1) if m["ben"] else sorted(sev)
        f["egitim"] = [SEVIYELER[i] for i in aralik]
        s = _maskele(s, m.start(), m.end())
    for ad, d in _CALISMA:
        for m in list(d.finditer(s)):
            sag, sol = _NEG_SAG.match(s[m.end():]), _NEG_SOL.search(s[:m.start()])
            liste = f.setdefault("haric_calisma" if sag or sol else "calisma", [])
            if ad not in liste:
                liste.append(ad)
            s = _maskele(s, sol.start() if sol else m.start(), m.end() + (sag.end() if sag else 0))

    # 2) varlıklar: (bas, son, tur, deger, yuzey)
    varliklar: list[tuple[int, int, str, str, str]] = []
    dolu = [False] * len(s)

    def ekle(bas, son, tur, deger, yuzey):
        if any(dolu[bas:son]):
            return False
        for i in range(bas, son):
            dolu[i] = True
        varliklar.append((bas, son, tur, deger, yuzey))
        return True

    for m in _UZAKTAN.finditer(s):
        ekle(m.start(), m.end(), "uzaktan", "UZAKTAN", m.group())
    for m in _YERINDE.finditer(s):
        ekle(m.start(), m.end(), "yerinde", "YERINDE", m.group())

    # pozisyonlar: meslek terimleri, ardışık olanlar ve niteleyici/baş sözcükler birleştirilir
    k = katla1(s)
    poz_aralik = []
    for gid, t, d in meslek_desenleri():
        for m in d.finditer(k):
            poz_aralik.append((m.start(), m.end()))
    # beceri adayları (pozisyonla birleşebilecek teknoloji adları için önce topla)
    bec_aralik = []
    for ad, d in [*beceri_desenleri("en"), ("Go", re.compile(r"(?-i:\bGo\b)"))]:
        for m in d.finditer(s):
            bec_aralik.append((m.start(), m.end(), ad))
    poz_aralik.sort()
    birlesik = []
    for b, e in poz_aralik:
        if birlesik and b <= birlesik[-1][1] + 1:
            birlesik[-1] = (birlesik[-1][0], max(e, birlesik[-1][1]))
        else:
            birlesik.append((b, e))
    poz_ifadeler = []
    for b, e in birlesik:
        # sağa baş sözcük, sola niteleyici / teknoloji adı (teknoloji yalnız çıplak baş sözcüğe: "Python developer")
        ciplak_bas = bool(re.fullmatch(_BAS, s[b:e].strip(), re.I))
        sag = re.match(rf"\s+{_BAS}\b", s[e:], re.I)
        if sag:
            e += sag.end()
        while True:
            sol = re.search(rf"(?:{_NITELEYICI}|[\p{{L}}#+.]+)\s+$", s[:b], re.I)
            if not sol:
                break
            kelime = sol.group().strip()
            teknoloji = any(bb == sol.start() and ee == sol.start() + len(kelime) for bb, ee, _ in bec_aralik)
            if re.fullmatch(_NITELEYICI, kelime, re.I) or (teknoloji and kelime[:1].isupper() and ciplak_bas):
                b = sol.start()
            else:
                break
        if _BAS_TEK.fullmatch(s[b:e].strip()):
            sol = re.search(r"([\p{L}]+)\s+$", s[:b])
            if sol and not _DURAK.match(sol.group(1)) and \
                    not re.search(r"(?:[ae]n|y[ae]n|l[ıiuü]|s[ıi]z|maz|mez)$", sol.group(1), re.I) and \
                    not any(bb <= sol.start(1) < ee for bb, ee, _ in bec_aralik):
                b = sol.start(1)
        poz_ifadeler.append((b, e))
    # yalnız baş sözcükten oluşan pozisyonlar ("C# geliştirici" gibi zaten kapsanır); teknoloji + baş: "Java developer"
    for m in re.finditer(rf"(?:{_NITELEYICI}\s+)?(?P<t>[\p{{Lu}}][\p{{L}}#+.]*)\s+{_BAS}\b", s):
        if not any(b <= m.start() < e for b, e in poz_ifadeler):
            poz_ifadeler.append((m.start(), m.end()))
    for b, e in sorted(poz_ifadeler):
        yuzey = s[b:e].strip()
        # pozisyon ifadesi tümüyle bir beceri adıysa ve büyük harfli/teknik yazıldıysa ("Java", "React", "MS Office")
        # beceridir; küçük harfli alan adı ("lojistik ilanları") pozisyondur
        bas0 = b + (len(s[b:e]) - len(s[b:e].lstrip()))
        kapsayan = [(bb, ee) for bb, ee, _ in bec_aralik if bb <= bas0 and bas0 + len(yuzey) <= ee]
        if kapsayan and (re.search(r"[\p{Lu}#+]", s[kapsayan[0][0]:kapsayan[0][1]]) or
                         _BECERI_IPUCU.match(s[kapsayan[0][1]:])):
            continue
        ekle(b, e, "pozisyon", tr_lower(yuzey) if re.search(r"[çğışöüÇĞİŞÖÜ]", yuzey) else yuzey.lower(), yuzey)

    # şehirler (pozisyon/uzaktan aralıklarıyla çakışmayan)
    desen, belirsiz = _sehir_deseni()
    for m in desen.finditer(s):
        ad = m["ad"]
        if ad in belirsiz and not ad[:1].isupper():
            continue
        std = _sehir_std(ad)
        if std and std != "UZAKTAN":
            ekle(m.start(), m.end(), "sehir", std, m.group())

    # beceriler: pozisyon ifadesinin TAMAMI olan beceri pozisyon sayılır ("lojistik ilanları"),
    # pozisyonun bir parçası olan teknoloji adı ise beceri olarak da alınır ("CNC operatörü", "Java developer")
    for b, e, ad in sorted(bec_aralik, key=lambda x: -(x[1] - x[0])):
        icinde = [(pb, pe) for pb, pe, t, _, _ in varliklar if t == "pozisyon" and pb <= b and e <= pe]
        if icinde:
            pb, pe = icinde[0]
            if s[pb:pe].strip() == s[b:e].strip() or not re.search(r"[\p{Lu}#+]", s[b:e]):
                continue
            if not any(x[2] == "beceri" and x[0] == b for x in varliklar):
                varliklar.append((b, e, "beceri", ad, s[b:e]))
            continue
        ekle(b, e, "beceri", ad, s[b:e])

    varliklar.sort()

    # 3) olumsuzluk
    def olumsuz(i):
        b, e = varliklar[i][0], varliklar[i][1]
        sonraki = varliklar[i + 1][0] if i + 1 < len(varliklar) else len(s)
        onceki = varliklar[i - 1][1] if i > 0 else 0
        sag = s[e:sonraki]
        sol = s[max(onceki, b - 25):b]
        return bool(_NEG_SAG.match(sag)) or bool(_NEG_SOL.search(sol))

    neg = [olumsuz(i) for i in range(len(varliklar))]
    # "Antalya ve Muğla dışında": olumsuzluk, yalnız bağlaçla bağlı aynı türden önceki ögelere de yayılır
    for i in range(len(varliklar) - 1, 0, -1):
        if neg[i] and not neg[i - 1] and varliklar[i - 1][2] == varliklar[i][2] and \
                _SADECE_BAGLAC.match(s[varliklar[i - 1][1]:varliklar[i][0]]) and _NEG_SAG.match(s[varliklar[i][1]:]):
            neg[i - 1] = True

    # 4) koordinasyon (yalnız beceriler için grup yapısı; diğerleri VEYA)
    sehirler, haric_sehir, pozlar, haric_poz, haric_bec = [], [], [], [], []
    uzaktan = None
    for (b, e, tur, deger, _), n in zip(varliklar, neg):
        if tur == "sehir":
            (haric_sehir if n else sehirler).append(deger)
        elif tur == "pozisyon":
            (haric_poz if n else pozlar).append(deger)
        elif tur == "uzaktan":
            uzaktan = False if n else (True if uzaktan is not False else uzaktan)
        elif tur == "yerinde":
            uzaktan = False if not n else uzaktan
        elif tur == "beceri" and n:
            haric_bec.append(deger)

    beceriler = [(b, e, deger) for (b, e, tur, deger, _), n in zip(varliklar, neg) if tur == "beceri" and not n]
    gruplar: list[list[str]] = []
    if beceriler:
        # bağlaçlar: ardışık beceriler arası metin
        baglac = []
        for (_, e1, _), (b2, _, _) in zip(beceriler, beceriler[1:]):
            ara = s[e1:b2]
            if _VEYA.search(ara):
                baglac.append("veya")
            elif _VE.search(ara) or ")" in ara or "(" in ara:
                baglac.append("ve")
            elif re.fullmatch(r"[\s,;]*", ara):
                baglac.append(",")
            elif re.fullmatch(r"[\s,;]*(?:" + _BAGLAM_ATLA.pattern + r"[\s,;]*)+", ara, re.I):
                baglac.append("ve")
            else:
                baglac.append("ve")
        # VE bağlaçlarında böl, her alt dizide VEYA varsa virgüller VEYA, yoksa virgüller VE
        alt, alt_bag = [beceriler[0][2]], []
        parcalar = []
        for bag, (_, _, d) in zip(baglac, beceriler[1:]):
            if bag == "ve":
                parcalar.append((alt, alt_bag))
                alt, alt_bag = [d], []
            else:
                alt.append(d)
                alt_bag.append(bag)
        parcalar.append((alt, alt_bag))
        for ogeler, baglar in parcalar:
            if "veya" in baglar:
                # "A, B veya C" -> hepsi VEYA (liste); "A veya B, C" -> (A VEYA B) VE C: son 'veya'dan sonraki
                # virgüller listeyi kapatır
                son = max(i for i, x in enumerate(baglar) if x == "veya")
                gruplar.append(list(dict.fromkeys(ogeler[:son + 2])))
                gruplar += [[o] for o in dict.fromkeys(ogeler[son + 2:])]
            else:
                gruplar += [[o] for o in dict.fromkeys(ogeler)]
        # genel 'Ehliyet' + özgül 'X Sınıfı Ehliyet' -> genel olanı at
        tum = {x for g in gruplar for x in g}
        sade = beceri_sadelestir(tum)
        gruplar = [[x for x in g if x in sade] for g in gruplar]
        gruplar = [g for i, g in enumerate(gruplar) if g and g not in gruplar[:i]]

    def tekil(liste):
        return list(dict.fromkeys(liste))

    if sehirler:
        f["sehirler"] = tekil(sehirler)
    if haric_sehir:
        f["haric_sehirler"] = tekil(haric_sehir)
    if uzaktan is not None:
        f["uzaktan"] = uzaktan
    if gruplar:
        f["beceri_gruplari"] = gruplar
    if haric_bec:
        f["haric_beceriler"] = tekil(haric_bec)
    if pozlar:
        f["pozisyonlar"] = tekil(pozlar)
    if haric_poz:
        f["haric_pozisyonlar"] = tekil(haric_poz)

    # açıklama (arayüz ve ajan için okunur yorum)
    if f.get("sehirler") or f.get("uzaktan"):
        yerler = list(f.get("sehirler", [])) + (["uzaktan"] if f.get("uzaktan") else [])
        aciklama.append("yer: " + " VEYA ".join(yerler))
    if f.get("uzaktan") is False:
        aciklama.append("uzaktan OLMAYAN")
    if f.get("haric_sehirler"):
        aciklama.append("hariç yer: " + ", ".join(f["haric_sehirler"]))
    if f.get("pozisyonlar"):
        aciklama.append("pozisyon: " + " VEYA ".join(f["pozisyonlar"]))
    if f.get("haric_pozisyonlar"):
        aciklama.append("hariç pozisyon: " + ", ".join(f["haric_pozisyonlar"]))
    if gruplar:
        aciklama.append("beceri: " + " VE ".join("(" + " VEYA ".join(g) + ")" if len(g) > 1 else g[0] for g in gruplar))
    if f.get("haric_beceriler"):
        aciklama.append("hariç beceri: " + ", ".join(f["haric_beceriler"]))
    if "deneyim_min" in f or "deneyim_max" in f:
        mn, mx = f.get("deneyim_min"), f.get("deneyim_max")
        aciklama.append("deneyim: " + (f"{mn:g}–{mx:g} yıl" if mn is not None and mx is not None else
                                       f"en az {mn:g} yıl" if mn is not None else
                                       ("deneyim istemeyen" if mx == 0 else f"en fazla {mx:g} yıl isteyen")))
    if "maas_min" in f:
        aciklama.append(f"maaş ≥ {f['maas_min']:,.0f} {f.get('maas_para', '')}".replace(",", ".").strip())
    if f.get("maas_var") and "maas_min" not in f:
        aciklama.append("maaşı belirtilen")
    if f.get("egitim"):
        aciklama.append("eğitim: " + " VEYA ".join(f["egitim"]))
    if f.get("calisma"):
        aciklama.append("çalışma şekli: " + " VEYA ".join(f["calisma"]))
    if f.get("haric_calisma"):
        aciklama.append("hariç çalışma şekli: " + ", ".join(f["haric_calisma"]))
    if f.get("ilan_dili"):
        aciklama.append("ilan dili: " + {"en": "İngilizce", "tr": "Türkçe"}[f["ilan_dili"]])
    f["aciklama"] = aciklama

    # geriye uyumluluk (eski arayüz alanları)
    if gruplar:
        f["beceriler"] = [x for g in gruplar for x in g]
    if pozlar:
        f["pozisyon"] = f["pozisyonlar"][0]
    if "deneyim_min" in f:
        f["deneyim"], f["deneyim_modu"] = f["deneyim_min"], "en_az_isteyen"
    elif "deneyim_max" in f:
        f["deneyim"], f["deneyim_modu"] = f["deneyim_max"], "bana_uygun"
    return f
