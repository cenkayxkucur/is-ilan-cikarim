"""İngilizce ilan genişlemesi: kullanım koşulları otomatik erişime izin veren iki resmi API.

Kaynaklar ve izin gerekçesi
- Arbeitnow Job Board API  https://www.arbeitnow.com/api/job-board-api
  Yanıtın kendi 'terms' alanı: "free public API for jobs, please do not abuse ... linking back".
  Ticari kullanım için ücret istenir; bu proje ticari değildir.
- Remotive Public API  https://remotive.com/api/remote-jobs
  API sayfası: işleri paylaşmak için verilir; Remotive kaynak olarak anılmalı ve ilan
  URL'sine bağlantı verilmelidir; günde birkaç istekten fazlası yapılmamalıdır.
  -> Arayüzde her ilanın kaynak bağlantısı ve kaynak adı gösterilir.
Kullanılmayanlar: LinkedIn, Indeed, Upwork, Fiverr kullanıcı sözleşmeleri otomatik
toplamayı (scraping) yasaklar; bu yüzden projeye alınmadı.

Toplam istek: Arbeitnow 2 sayfa + Remotive 1 istek (önbellekli; tekrar çalıştırmak istek atmaz).

    uv run python -m src.collect.ingilizce
"""
from __future__ import annotations

import hashlib
import json
import random
import time

import regex as re
import requests
from bs4 import BeautifulSoup

from src.common.metin import KOK, normalize_metin
from src.preprocess.hazirla import kvkk_maskele

UA = "TR-JobIE-Academic/0.1 (non-commercial university NLP project)"
RAW = KOK / "data" / "raw" / "en"
CIKTI = KOK / "data" / "interim" / "ilanlar_en.jsonl"
HEDEF, TEST_N, TOHUM = 80, 25, 2026
MIN_UZ, MAX_UZ = 500, 5000


def _cek(ad: str, url: str, params: dict | None = None) -> dict:
    yol = RAW / f"{ad}.json"
    if yol.exists():
        return json.loads(yol.read_text(encoding="utf-8"))
    r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=60)
    r.raise_for_status()
    time.sleep(2)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(r.text, encoding="utf-8")
    return r.json()


def html_metin(h: str) -> str:
    soup = BeautifulSoup(h or "", "html.parser")
    for li in soup.find_all("li"):
        li.insert_before("\n- ")
    for tag in soup.find_all(["p", "br", "h1", "h2", "h3", "h4", "div", "ul", "ol"]):
        tag.insert_after("\n")
    s = soup.get_text()
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


_EN = re.compile(r"\b(the|and|you|with|our|will|for|are|your|experience)\b", re.I)
_DE = re.compile(r"\b(und|der|die|das|mit|wir|sie|für|ist|eine|bei|oder)\b", re.I)


def ingilizce_mi(s: str) -> bool:
    en, de = len(_EN.findall(s)), len(_DE.findall(s))
    return en >= 15 and en > 3 * de


def topla() -> list[dict]:
    kayitlar = []
    for sayfa in (1, 2):
        d = _cek(f"arbeitnow_p{sayfa}", "https://www.arbeitnow.com/api/job-board-api", {"page": sayfa})
        for j in d["data"]:
            kayitlar.append({
                "id": f"arbeitnow_{j['slug'].rsplit('-', 1)[-1]}", "kaynak": "arbeitnow.com",
                "url": j["url"], "baslik": j["title"], "sirket": j.get("company_name"),
                "aciklama": html_metin(j.get("description")),
                "site_alanlari": {"location": j.get("location"), "remote": j.get("remote"),
                                  "tags": j.get("tags"), "job_types": j.get("job_types")}})
    d = _cek("remotive", "https://remotive.com/api/remote-jobs", {"limit": 300})
    for j in d["jobs"]:
        kayitlar.append({
            "id": f"remotive_{j['id']}", "kaynak": "remotive.com", "url": j["url"],
            "baslik": j["title"], "sirket": j.get("company_name"),
            "aciklama": html_metin(j.get("description")),
            "site_alanlari": {"location": j.get("candidate_required_location"), "remote": True,
                              "salary": j.get("salary"), "category": j.get("category"),
                              "job_type": j.get("job_type")}})
    return kayitlar


def main() -> None:
    ham = topla()
    gorulen, uygun = set(), []
    for k in ham:
        acik = normalize_metin(k.pop("aciklama"))
        if not (MIN_UZ <= len(acik) <= MAX_UZ) or not ingilizce_mi(acik):
            continue
        h = hashlib.sha256(acik.encode()).hexdigest()[:16]
        if h in gorulen:
            continue
        gorulen.add(h)
        k |= {"metin": kvkk_maskele(f"{normalize_metin(k['baslik'])}\n\n{acik}"), "hash": h, "dil": "en"}
        uygun.append(k)
    rnd = random.Random(TOHUM)
    # kaynak dengesi: yarı yarıya (yetmezse diğerinden tamamla)
    gruplar = {s: [k for k in uygun if k["kaynak"] == s] for s in ("arbeitnow.com", "remotive.com")}
    for g in gruplar.values():
        rnd.shuffle(g)
    secilen = []
    while len(secilen) < HEDEF and any(gruplar.values()):
        for g in gruplar.values():
            if g and len(secilen) < HEDEF:
                secilen.append(g.pop())
    # Bazı Arbeitnow açıklamaları çift kaçışlı HTML içerir; seçimden SONRA artık etiketleri temizle
    # (seçimi değiştirmemek için uzunluk filtresinden sonra yapılır).
    for k in secilen:
        if re.search(r"</?(?:p|li|ul|div|span|strong|h\d)\b", k["metin"]):
            baslik, _, govde = k["metin"].partition("\n\n")
            k["metin"] = f"{baslik}\n\n{normalize_metin(html_metin(govde))}"
    # test kümesi kaynaklara orantılı (tabakalı)
    for s in gruplar:
        ks = [k for k in secilen if k["kaynak"] == s]
        n_test = round(TEST_N * len(ks) / len(secilen))
        for i, k in enumerate(ks):
            k["kume"] = "en_test" if i < n_test else "en_gelistirme"
    CIKTI.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in secilen), encoding="utf-8")
    print(f"{len(ham)} ham -> {len(uygun)} İngilizce & uygun uzunlukta -> {len(secilen)} seçildi "
          f"({TEST_N} en_test). Kaynak: " +
          ", ".join(f"{s}={sum(k['kaynak'] == s for k in secilen)}" for s in gruplar))


if __name__ == "__main__":
    main()
