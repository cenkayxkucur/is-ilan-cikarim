"""Canlı ilan kaynakları: her biri için arama (getir) ve aktiflik kontrolü (durum).

Ortak kayıt biçimi (getir çıktısı):
  {id, kaynak_kod, kaynak, url (ilanın TAM bağlantısı), durum_url, baslik, sirket, aciklama, dil,
   yayin, site_alanlari}
Kurallar: kibar istek (kaynak başına bekleme), önbellek (en_az_aralik_dk), UA'da akademik kimlik,
kullanım şartı data/canli/kaynaklar.yaml'da. Yalnız Türkçe ve İngilizce ilanlar alınır (sistem bu iki dili işler).
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import time
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

import regex as re
import requests
import yaml

import src.common.ortam  # noqa: F401  (.env'deki API anahtarlarını yükler)
from src.collect.ingilizce import html_metin, ingilizce_mi
from src.common.metin import KOK, normalize_metin
from src.normalize.meslek import katla
from src.normalize.normal import sehir_normalize
from src.preprocess.hazirla import kvkk_maskele

UA = "TR-JobIE-Academic/0.1 (non-commercial university NLP project)"
ONBELLEK = KOK / "data" / "raw" / "canli_onbellek"
_oturum = requests.Session()
_oturum.headers["User-Agent"] = UA
_son_istek: dict[str, float] = {}


@functools.cache
def ayarlar() -> dict:
    return yaml.safe_load((KOK / "data/canli/kaynaklar.yaml").read_text(encoding="utf-8"))["kaynaklar"]


def _bekle(alan: str, sn: float = 1.0):
    gecen = time.time() - _son_istek.get(alan, 0)
    if gecen < sn:
        time.sleep(sn - gecen)
    _son_istek[alan] = time.time()


class KotaDoldu(Exception):
    """Kaynağın günlük istek sınırına ulaşıldı (önbellekteki sonuçlar kullanılmaya devam eder)."""


def _kota(kod: str, artir: bool = False) -> int:
    """Kaynağın bugünkü gerçek (önbellek dışı) istek sayısı; artir=True ise bir artırır."""
    yol = ONBELLEK / "kota.json"
    veri = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    bugun = time.strftime("%Y-%m-%d")
    k = veri.get(kod, {})
    sayi = k.get("sayi", 0) if k.get("tarih") == bugun else 0
    if artir:
        sayi += 1
        veri[kod] = {"tarih": bugun, "sayi": sayi}
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(veri), encoding="utf-8")
    return sayi


def _istek(url: str, params: dict | None = None, *, kod: str, json_mu: bool = True, yontem: str = "GET",
           govde: dict | None = None, dk: int | None = None):
    """Önbellekli istek. dk: önbellek ömrü (dakika); None -> kaynağın en_az_aralik_dk değeri.
    Kaynağın 'gunluk_sinir' ayarı varsa yalnız gerçek ağ istekleri sayılır; sınırda KotaDoldu fırlatılır."""
    dk = ayarlar().get(kod, {}).get("en_az_aralik_dk", 60) if dk is None else dk
    anahtar = hashlib.sha1(json.dumps([url, params, govde], sort_keys=True).encode()).hexdigest()[:16]
    yol = ONBELLEK / kod / f"{anahtar}.json"
    if yol.exists() and time.time() - yol.stat().st_mtime < dk * 60:
        icerik = yol.read_text(encoding="utf-8")
        return json.loads(icerik) if json_mu else icerik
    sinir = ayarlar().get(kod, {}).get("gunluk_sinir")
    if sinir and _kota(kod) >= sinir:
        raise KotaDoldu(f"{kod}: günlük {sinir} istek sınırı doldu")
    _bekle(kod, 1.5 if kod == "isbul" else 1.0)
    r = _oturum.request(yontem, url, params=params, json=govde, timeout=30)
    if sinir:
        _kota(kod, artir=True)
    r.raise_for_status()
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(r.text, encoding="utf-8")
    return r.json() if json_mu else r.text


# ------------------------------------------------------------------ yardımcılar
_TR = re.compile(r"(?<!['’\p{L}])(ve|bir|için|ile|olan|olarak|veya|aranmaktadır|arıyoruz|deneyimli|tecrübeli|"
                 r"maaş|çalışma|sahip|bilgisi)(?![\p{L}'’])", re.I)
_EN = re.compile(r"\b(the|and|you|with|our|will|for|are|your|experience)\b", re.I)


def dil_bul(metin: str) -> str | None:
    """'tr' | 'en' | None. Türkçe sözcük + Türkçe harf puanı İngilizce işlev sözcükleriyle karşılaştırılır."""
    tr = len(_TR.findall(metin)) + len(re.findall(r"[ğşıİĞŞ]", metin)) / 3
    en = len(_EN.findall(metin))
    if tr >= 4 and tr > en / 2:
        return "tr"
    return "en" if ingilizce_mi(metin) else None


def _eslesir(kayit: dict, q: str | None, sehir: str | None) -> bool:
    """Arama parametresi olmayan kaynaklarda yerel süzgeç (katlanmış metinde tüm sorgu sözcükleri)."""
    if q:
        hedef = katla(f"{kayit['baslik']} {kayit.get('aciklama', '')}")
        if not all(s in hedef for s in katla(q).split()):
            return False
    if sehir and sehir != "UZAKTAN":
        yer = " ".join(str(v) for v in (kayit.get("site_alanlari") or {}).values() if v)
        bulunan = {sehir_normalize(p, "en") or sehir_normalize(p) for p in re.split(r"[,/;|]", yer)}
        if sehir not in bulunan and katla(sehir) not in katla(yer):
            return False
    return True


def _kayit(kod, id_, url, baslik, sirket, aciklama_html, site=None, durum_url=None, yayin=None) -> dict | None:
    aciklama = normalize_metin(html_metin(aciklama_html) if "<" in (aciklama_html or "") else aciklama_html or "")
    if len(aciklama) < 150:
        return None
    metin = kvkk_maskele(f"{normalize_metin(baslik)}\n\n{aciklama}")
    dil = dil_bul(metin)
    if dil is None:
        return None
    return {"id": f"{kod}_{id_}", "kaynak_kod": kod, "kaynak": ayarlar()[kod]["ad"] if kod in ayarlar() else kod,
            "url": url, "durum_url": durum_url or url, "baslik": baslik, "sirket": sirket, "metin": metin,
            "aciklama": aciklama, "dil": dil, "yayin": yayin, "site_alanlari": site or {}}


def _tarih(s):
    try:
        return parsedate_to_datetime(s).isoformat()
    except Exception:  # noqa: BLE001
        return s


# ------------------------------------------------------------------ kaynaklar
# Agent API'nin verdiği bütün kart alanları (sürücü belgesi, SRC ve pozisyon seviyesi API'de yoktur, yalnız sayfada görünür)
ISBUL_KART = ("city", "district", "position", "sector", "work_type", "salary", "experience_level", "education_level",
              "vacancy_count", "published_at", "expires_at")


def isbul(q=None, sehir=None, limit=20):
    prm = {"per_page": min(limit, 25)}
    if q:
        prm["q"] = q
    if sehir and sehir != "UZAKTAN":
        prm["city"] = katla(sehir).replace(" ", "-")
    out = []
    for j in _istek("https://www.isbul.net/api/agent/jobs", prm, kod="isbul")["data"][:limit]:
        d = _istek(f"https://www.isbul.net/api/agent/jobs/{j['slug']}", kod="isbul", dk=24 * 60)["data"]
        if d.get("is_open") is False:
            continue
        k = _kayit("isbul", j["slug"].rsplit("-", 1)[-1], d.get("url") or j["url"], d["title"], d.get("company"),
                   d.get("description") or "", {k: d.get(k) for k in ISBUL_KART},
                   durum_url=f"https://www.isbul.net/api/agent/jobs/{j['slug']}", yayin=d.get("published_at"))
        if k:
            out.append(k)
    return out


def arbeitnow(q=None, sehir=None, limit=20):
    out = []
    for sayfa in (1, 2):
        for j in _istek("https://www.arbeitnow.com/api/job-board-api", {"page": sayfa}, kod="arbeitnow")["data"]:
            k = _kayit("arbeitnow", j["slug"].rsplit("-", 1)[-1], j["url"], j["title"], j.get("company_name"),
                       j.get("description"), {"location": j.get("location"), "remote": j.get("remote"),
                                                 "job_types": j.get("job_types")},
                       yayin=j.get("created_at"))
            if k and _eslesir(k, q, sehir):
                out.append(k)
    return out[:limit]


def remotive(q=None, sehir=None, limit=20):
    prm = {"limit": 100} | ({"search": q} if q else {})
    out = []
    for j in _istek("https://remotive.com/api/remote-jobs", prm, kod="remotive")["jobs"]:
        k = _kayit("remotive", j["id"], j["url"], j["title"], j.get("company_name"), j.get("description"),
                   {"location": j.get("candidate_required_location"), "salary": j.get("salary"), "remote": True,
                    "job_type": j.get("job_type")},
                   yayin=j.get("publication_date"))
        if k and _eslesir(k, None, sehir if sehir != "UZAKTAN" else None):
            out.append(k)
    return out[:limit]


def remoteok(q=None, sehir=None, limit=20):
    out = []
    for j in _istek("https://remoteok.com/api", kod="remoteok")[1:]:
        k = _kayit("remoteok", j["id"], j.get("url"), j.get("position"), j.get("company"), j.get("description"),
                   {"location": j.get("location"), "tags": j.get("tags"), "remote": True,
                    "salary_min": j.get("salary_min"), "salary_max": j.get("salary_max")}, yayin=j.get("date"))
        if k and _eslesir(k, q, sehir if sehir != "UZAKTAN" else None):
            out.append(k)
    return out[:limit]


def jobicy(q=None, sehir=None, limit=20):
    prm = {"count": 50} | ({"tag": q} if q else {})
    out = []
    for j in _istek("https://jobicy.com/api/v2/remote-jobs", prm, kod="jobicy").get("jobs", []):
        k = _kayit("jobicy", j["id"], j["url"], j["jobTitle"], j.get("companyName"), j.get("jobDescription"),
                   {"location": j.get("jobGeo"), "remote": True, "salary_min": j.get("salaryMin"), "salary_max": j.get("salaryMax"),
                    "currency": j.get("salaryCurrency"), "salary_period": j.get("salaryPeriod"),
                    "job_types": j.get("jobType"), "expiryDate": j.get("expiryDate")},
                   yayin=j.get("pubDate"))
        if k and _eslesir(k, None, sehir if sehir != "UZAKTAN" else None):
            out.append(k)
    return out[:limit]


def himalayas(q=None, sehir=None, limit=20):
    if q:
        d = _istek("https://himalayas.app/jobs/api/search", {"q": q}, kod="himalayas")
    else:
        d = _istek("https://himalayas.app/jobs/api", {"limit": 20}, kod="himalayas")
    out = []
    for j in d.get("jobs", []):
        url = j.get("applicationLink") or j.get("guid")
        k = _kayit("himalayas", hashlib.sha1(url.encode()).hexdigest()[:10], url, j["title"], j.get("companyName"),
                   j.get("description"), {"location": ", ".join(j.get("locationRestrictions") or []), "remote": True,
                                          "expiryDate": j.get("expiryDate"), "minSalary": j.get("minSalary"),
                                          "maxSalary": j.get("maxSalary"), "currency": j.get("currency")},
                   yayin=j.get("pubDate"))
        if k and _eslesir(k, None, sehir if sehir != "UZAKTAN" else None):
            out.append(k)
    return out[:limit]


def ats(q=None, sehir=None, limit=20):
    out = []
    for altyapi, pano in ayarlar()["ats"]["sirketler"]:
        try:
            if altyapi == "greenhouse":
                d = _istek(f"https://boards-api.greenhouse.io/v1/boards/{pano}/jobs", {"content": "true"}, kod="ats")
                ham = [(j["id"], j["absolute_url"], j["title"], pano, j.get("content", ""), j["location"]["name"],
                        f"https://boards-api.greenhouse.io/v1/boards/{pano}/jobs/{j['id']}") for j in d["jobs"]]
            elif altyapi == "lever":
                d = _istek(f"https://api.lever.co/v0/postings/{pano}", {"mode": "json"}, kod="ats")
                ham = [(j["id"], j["hostedUrl"], j["text"], pano, j.get("descriptionPlain") or j.get("description", ""),
                        (j.get("categories") or {}).get("location"),
                        f"https://api.lever.co/v0/postings/{pano}/{j['id']}") for j in d]
            elif altyapi == "ashby":
                d = _istek(f"https://api.ashbyhq.com/posting-api/job-board/{pano}", kod="ats")
                ham = [(j["id"], j["jobUrl"], j["title"], pano, j.get("descriptionHtml") or j.get("descriptionPlain", ""),
                        j.get("location"), j["jobUrl"]) for j in d["jobs"]]
            elif altyapi == "smartrecruiters":
                d = _istek(f"https://api.smartrecruiters.com/v1/companies/{pano}/postings", {"limit": 100}, kod="ats")
                ham = []
                for j in d.get("content", []):
                    ham.append((j["id"], f"https://jobs.smartrecruiters.com/{pano}/{j['id']}", j["name"], pano, None,
                                ", ".join(v for v in (j["location"].get("city"), j["location"].get("country")) if v),
                                f"https://api.smartrecruiters.com/v1/companies/{pano}/postings/{j['id']}"))
            else:
                continue
        except requests.RequestException:
            continue
        for id_, url, baslik, sirket, aciklama, yer, durum_url in ham:
            on = {"baslik": baslik, "aciklama": aciklama or "", "site_alanlari": {"location": yer}}
            if not _eslesir(on, q, sehir if sehir != "UZAKTAN" else None):
                continue
            if aciklama is None:  # SmartRecruiters: açıklama detay ucunda
                try:
                    det = _istek(durum_url, kod="ats", dk=24 * 60)
                    aciklama = " ".join(s.get("text", "") for s in det.get("jobAd", {}).get("sections", {}).values())
                except requests.RequestException:
                    continue
            k = _kayit("ats", f"{altyapi}_{pano}_{id_}", url, baslik, sirket, aciklama,
                       {"location": yer, "altyapi": altyapi}, durum_url=durum_url)
            if k:
                k["kaynak"] = f"{sirket} kariyer ({altyapi})"
                out.append(k)
            if len(out) >= limit:
                return out
    return out


def rss(q=None, sehir=None, limit=20):
    out = []
    for ad, url in ayarlar()["rss"]["akislar"]:
        try:
            kok = ElementTree.fromstring(_istek(url, kod="rss", json_mu=False))
        except (requests.RequestException, ElementTree.ParseError):
            continue
        for it in kok.iter("item"):
            g = {c.tag.split("}")[-1]: (c.text or "") for c in it}
            link = g.get("link", "").strip()
            k = _kayit("rss", hashlib.sha1(link.encode()).hexdigest()[:10], link, g.get("title", ""),
                       g.get("creator") or ad, g.get("encoded") or g.get("description", ""), {"akis": ad},
                       yayin=_tarih(g.get("pubDate", "")))
            if k and _eslesir(k, q, sehir if sehir != "UZAKTAN" else None):
                k["kaynak"] = f"{ad} (RSS)"
                out.append(k)
    return out[:limit]


def adzuna(q=None, sehir=None, limit=20):
    kimlik, anahtar = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (kimlik and anahtar):
        return []
    out = []
    for ulke in ayarlar()["adzuna"]["ulkeler"]:
        prm = {"app_id": kimlik, "app_key": anahtar, "results_per_page": 20, "content-type": "application/json"}
        if q:
            prm["what"] = q
        if sehir and sehir != "UZAKTAN":
            prm["where"] = sehir
        try:
            d = _istek(f"https://api.adzuna.com/v1/api/jobs/{ulke}/search/1", prm, kod="adzuna")
        except requests.RequestException:
            continue
        for j in d.get("results", []):
            k = _kayit("adzuna", j["id"], j["redirect_url"], j["title"], (j.get("company") or {}).get("display_name"),
                       j.get("description"), {"location": (j.get("location") or {}).get("display_name"),
                                              "salary_min": j.get("salary_min"), "salary_max": j.get("salary_max")},
                       yayin=j.get("created"))
            if k:
                out.append(k)
    return out[:limit]


def jooble(q=None, sehir=None, limit=20):
    anahtar = os.environ.get("JOOBLE_KEY")
    if not anahtar:
        return []
    govde = {"keywords": q or "", "location": "" if sehir in (None, "UZAKTAN") else sehir}
    out = []
    for alan in ayarlar()["jooble"].get("alan_adlari", ["jooble.org"]):
        d = _istek(f"https://{alan}/api/{anahtar}", kod="jooble", yontem="POST", govde=govde)
        out += _jooble_kayitlar(d)
    return out[:limit]


def _jooble_kayitlar(d: dict) -> list[dict]:
    out = []
    for j in d.get("jobs", []):
        k = _kayit("jooble", j["id"], j["link"], j["title"], j.get("company"), j.get("snippet"),
                   {"location": j.get("location"), "salary": j.get("salary")}, yayin=j.get("updated"))
        if k:
            out.append(k)
    return out


KAYNAKLAR = {"isbul": isbul, "arbeitnow": arbeitnow, "remotive": remotive, "remoteok": remoteok,
             "jobicy": jobicy, "himalayas": himalayas, "ats": ats, "rss": rss, "adzuna": adzuna, "jooble": jooble}


def etkin_kaynaklar() -> list[str]:
    out = []
    for kod, a in ayarlar().items():
        if not a.get("etkin"):
            continue
        if kod == "adzuna" and not (os.environ.get("ADZUNA_APP_ID") and os.environ.get("ADZUNA_APP_KEY")):
            continue
        if kod == "jooble" and not os.environ.get("JOOBLE_KEY"):
            continue
        out.append(kod)
    return out


def getir(q: str | None = None, sehir: str | None = None, kaynaklar: list[str] | None = None,
          limit: int = 15) -> tuple[list[dict], dict[str, str]]:
    """Seçili kaynaklardan güncel ilanları getirir. Döner: (kayıtlar, {kaynak: durum mesajı})."""
    kayitlar, rapor, gorulen = [], {}, set()
    for kod in kaynaklar or etkin_kaynaklar():
        try:
            k = [x for x in KAYNAKLAR[kod](q, sehir, limit) if x["url"] not in gorulen]  # kaynaklar arası tekrar
            gorulen |= {x["url"] for x in k}
            rapor[kod] = f"{len(k)} ilan"
            kayitlar += k
        except KotaDoldu as e:
            rapor[kod] = str(e)
        except Exception as e:  # noqa: BLE001 — bir kaynağın hatası diğerlerini durdurmaz
            rapor[kod] = f"hata: {type(e).__name__}"
    return kayitlar, rapor


# ------------------------------------------------------------------ aktiflik
def durum(kayit: dict) -> tuple[bool | None, str]:
    """(aktif mi, açıklama). isbul: is_open; ATS: pano API'si; diğerleri: ilan URL'sinin HTTP durumu."""
    kod = kayit.get("kaynak_kod") or kayit["id"].split("_", 1)[0]
    if kod == "isbul":
        slug = (kayit.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
        _bekle("isbul", 1.5)
        r = _oturum.get(f"https://www.isbul.net/api/agent/jobs/{slug}", timeout=30)
        if r.status_code == 404:
            return False, "isbul: 404"
        r.raise_for_status()
        d = r.json()["data"]
        return bool(d.get("is_open")), f"isbul: status={d.get('status')}, is_open={d.get('is_open')}"
    if kod == "himalayas":  # sayfalar bot isteklerine 403 verir; API'nin bildirdiği bitiş tarihi kullanılır
        bitis = (kayit.get("site_alanlari") or {}).get("expiryDate")
        if bitis:
            return (time.time() < int(bitis)), f"himalayas: bitiş {time.strftime('%Y-%m-%d', time.gmtime(int(bitis)))}"
    hedef = kayit.get("durum_url") or kayit.get("url")
    if not hedef:
        return None, "bağlantı yok"
    alan = re.sub(r"^https?://([^/]+).*", r"\1", hedef)
    _bekle(alan, 1.0)
    try:
        r = _oturum.get(hedef, timeout=30, allow_redirects=True)
    except requests.RequestException as e:
        return None, f"erişilemedi: {type(e).__name__}"
    if r.status_code in (404, 410):
        return False, f"HTTP {r.status_code}"
    if r.status_code == 200:
        if re.search(r"(no longer (available|accepting)|this job (has )?expired|position (has been )?filled|"
                     r"ilan(ın)? süresi dol|yayından kaldır)", r.text[:200000], re.I):
            return False, "sayfa: ilan kapanmış"
        return True, "HTTP 200"
    return None, f"HTTP {r.status_code}"

