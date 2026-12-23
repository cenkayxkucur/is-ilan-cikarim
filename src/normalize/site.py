"""Kaynağın yapılandırılmış kart alanları (site_alanlari) -> ortak biçim.

Neden ayrı katman: değerlendirme yalnız ilan METNİNDEN çıkarımı ölçer (proje konusu), bu yüzden kart
alanları altın etiket ya da yöntem girdisi olarak KULLANILMAZ. Ama uygulama (arama, kartlar, ajan) için
bu alanlar değerlidir: isbul'un "Çalışma Yeri: Denizli - Merkezefendi" kartı, metindeki "İzmir limanına
sevkiyat" anmasından daha güvenilir bir iş yeri bilgisidir. Birleştirme kuralı veritabani.py'dedir:
  * şehir : kartta şehir varsa o (kaynak='kart'), yoksa metinden çıkarılan (kaynak='metin');
  * uzaktan: kartta açık bir uzaktan bayrağı varsa o, yoksa metin;
  * maaş  : metinden çıkarılan varsa o, yoksa kartınki.

Desteklenen biçimler: isbul (city/district/salary/work_type), location dizgesi (Arbeitnow, Remotive,
RemoteOK, Jobicy, Himalayas, ATS panoları, Jooble, Adzuna), sayısal maaş alanları (salary_min/max,
minSalary/maxSalary, annualSalaryMin/Max), maaş dizgesi ('$120k - $150k', '40000 - 45000').
"""
from __future__ import annotations

import regex as re

from src.normalize.normal import UZAKTAN, maas_degeri, maas_degeri_en, sehir_normalize

_UZAKTAN_YER = re.compile(r"\b(remote|anywhere|worldwide|work from home|uzaktan|evden)\b", re.I)
_ULKE_BOLGE = re.compile(r"^(usa?|united states|uk|united kingdom|germany|deutschland|france|spain|netherlands|"
                         r"europe|emea|americas?|apac|latam|north america|global|türkiye|turkey|canada|india|"
                         r"remote|anywhere|worldwide|hybrid|on-?site)$", re.I)


def _sayi(x) -> float | None:
    try:
        v = float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _yer_cozumle(yer: str, dil: str) -> tuple[list[str], bool]:
    """'Berlin, Germany' -> (['Berlin'], False); 'Remote - Europe' -> ([], True); 'İstanbul Avrupa' -> İstanbul."""
    sehirler, uzaktan = [], bool(_UZAKTAN_YER.search(yer))
    for p in re.split(r"[,/;|·•]|\s[-–]\s|\bor\b|\band\b", yer):
        p = p.strip(" .()")
        if not p or _ULKE_BOLGE.match(p):
            continue
        s = (sehir_normalize(p, "en") if dil == "en" else None) or sehir_normalize(p) or sehir_normalize(p, "en")
        if s and s != UZAKTAN and s not in sehirler:
            sehirler.append(s)
    return sehirler, uzaktan


_CALISMA = [("Staj", r"staj|intern(?!et|ational)"), ("Freelance", r"freelanc"), ("Yarı Zamanlı", r"part[\s_-]?time|yarı\s+zamanlı"),
            ("Tam Zamanlı", r"full[\s_-]?time|tam\s+zamanlı|vollzeit"), ("Vardiyalı", r"vardiyalı"), ("Dönemsel", r"dönemsel"),
            ("Sözleşmeli", r"contract|sözleşmeli|befristet")]


def calisma_normalize(x) -> str | None:
    """'Part Time', ['Full Time'], 'full_time' -> ortak ad; tanınmayan değer olduğu gibi kalmaz (None)."""
    ham = " ".join(map(str, x)) if isinstance(x, list) else str(x or "")
    return next((ad for ad, d in _CALISMA if re.search(d, ham, re.I)), None)


def site_bilgisi(site: dict | None, dil: str = "tr") -> dict:
    """Döner: {sehirler, ilce, uzaktan (True/False/None), maas ({min,max,para,tip}|None), calisma, pozisyon, egitim, tecrube,
    sektor, kontenjan, bitis (yayının API'de bildirilen bitişi)}."""
    site = site or {}
    sehirler, uzaktan = [], None
    if site.get("city"):  # isbul
        s = sehir_normalize(re.sub(r"\s+(Avrupa|Anadolu)$", "", site["city"]))
        if s:
            sehirler.append(s)
    if site.get("location"):
        y, u = _yer_cozumle(str(site["location"]), dil)
        sehirler += [s for s in y if s not in sehirler]
        uzaktan = True if u else None
    if isinstance(site.get("remote"), bool):
        uzaktan = site["remote"] or uzaktan
        if site["remote"] is False and uzaktan is None:
            uzaktan = False

    maas = None
    alt = _sayi(site.get("salary_min") or site.get("minSalary") or site.get("annualSalaryMin"))
    ust = _sayi(site.get("salary_max") or site.get("maxSalary") or site.get("annualSalaryMax"))
    if alt or ust:
        para = site.get("currency") or site.get("salaryCurrency") or ("USD" if site.get("salary_min") else None)
        maas = {"min": alt or ust, "max": ust or alt, "para": para,
                "tip": {"hourly": "saatlik", "monthly": "aylik"}.get(site.get("salary_period"), "yillik")}
    elif site.get("salary"):
        ham = str(site["salary"])
        maas = maas_degeri(ham) if dil == "tr" else maas_degeri_en(ham)
        if maas and dil == "tr" and maas.get("min") != "ASGARI":
            maas = {**maas, "tip": maas.get("tip") or "aylik"}
        if maas and maas.get("min") == "ASGARI":
            maas = None
    # Akla yatkınlık denetimi: '$35,3k- $52k' gibi biçimler yanlış ayrışabiliyor (35 – 3000) -> kullanma.
    if maas and (maas["max"] < maas["min"] or (maas.get("tip") != "saatlik" and maas["min"] < 1000)
                 or maas["max"] > 20 * maas["min"]):
        maas = None
    return {"sehirler": sehirler, "ilce": site.get("district"), "uzaktan": uzaktan, "maas": maas,
            "calisma": calisma_normalize(site.get("work_type") or site.get("job_types") or site.get("job_type")),
            "pozisyon": site.get("position"), "egitim": site.get("education_level"), "tecrube": site.get("experience_level"),
            "sektor": site.get("sector"), "kontenjan": site.get("vacancy_count"),
            "bitis": str(site["expires_at"])[:10] if site.get("expires_at") else None}


# ------------------------------------------------------------------ gösterim (arayüz kartları + ajan)
def _al(r, k):
    """Satırda sütun yoksa None (eski şemayla açılmış bir veritabanı/oturum çökmesin)."""
    try:
        return r[k]
    except (IndexError, KeyError):
        return None


def _sayi_metni(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def yer_metni(r) -> str:
    """Arama satırından iş yeri: 'Denizli / Merkezefendi (ilan kartı) · metinde ayrıca: İzmir'.
    r: ara/ara_filtre satırı (yer_list 'Şehir:kaynak, ...', kart_ilce, sehirler = metinden çıkarılan)."""
    yer = [p.rsplit(":", 1) for p in (_al(r, "yer_list") or "").split(", ") if ":" in p]
    if not yer:  # birleşik yer yoksa metinden çıkarılan şehirler
        return _al(r, "sehirler") or ""
    kart = [s for s, k in yer if k == "kart" and s != "UZAKTAN"]
    parca = []
    if kart:
        ilce = _al(r, "kart_ilce")
        ilk = kart[0] + (f" / {ilce}" if ilce else "")
        parca.append(", ".join([ilk, *kart[1:]]) + " (ilan kartı)")
    metin_yer = [s for s, k in yer if k == "metin" and s != "UZAKTAN"]
    if metin_yer:
        parca.append(", ".join(metin_yer) + " (metinden)")
    if any(s == "UZAKTAN" for s, _ in yer):
        parca.append("uzaktan")
    ek = [s for s in (r["sehirler"] or "").split(", ") if s and s != "UZAKTAN" and s not in kart] if kart else []
    return " · ".join(parca) + (f" · metinde ayrıca anılan: {', '.join(ek)}" if ek else "")


_TIP = {"aylik": "aylık", "yillik": "yıllık", "saatlik": "saatlik", "net": "net", "brut": "brüt", "brüt": "brüt"}


def _aralik(a, b, para, tip) -> str:
    tutar = _sayi_metni(a) if not b or a == b else f"{_sayi_metni(a)}–{_sayi_metni(b)}"
    return " ".join(x for x in (tutar, para, _TIP.get(tip or "", tip)) if x)


def maas_metni(r) -> str:
    """Metinden çıkarılan maaş; yoksa kart maaşı '(ilan kartı)' notuyla."""
    if r["maas_asgari"]:
        return "asgari ücret"
    if r["maas_min"]:
        return _aralik(r["maas_min"], r["maas_max"], r["maas_para"], r["maas_tip"])
    if _al(r, "kart_maas_min"):
        return _aralik(r["kart_maas_min"], r["kart_maas_max"], r["kart_maas_para"], r["kart_maas_tip"]) + " (ilan kartı)"
    return ""
