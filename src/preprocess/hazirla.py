"""Ham ilanları temizler, KVKK maskelemesi yapar, test/geliştirme kümelerine ayırır.

Girdi : data/raw/isbul_detaylar.jsonl
Çıktı : data/interim/ilanlar.jsonl   (her satır bir ilan; 'kume' = test | gelistirme)

Sistemler yalnızca 'metin' alanını görür (başlık + açıklama). Sitenin kendi yapılandırılmış
alanları 'site_alanlari' içinde saklanır; altın etiket yerine KULLANILMAZ (plan §2.1).
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict

import regex as re

from src.common.metin import KOK, normalize_metin

HAM = KOK / "data" / "raw" / "isbul_detaylar.jsonl"
CIKTI = KOK / "data" / "interim" / "ilanlar.jsonl"
HEDEF, TEST_N, TOHUM = 200, 50, 2026

EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TELEFON = re.compile(r"(?:\+?90[\s-]?)?\(?0?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}\b")
WEB = re.compile(r"https?://\S+|www\.\S+")


def kvkk_maskele(s: str) -> str:
    s = EPOSTA.sub("[EPOSTA]", s)
    s = TELEFON.sub("[TELEFON]", s)
    return WEB.sub("[URL]", s)


def main() -> None:
    ham = [json.loads(x) for x in HAM.read_text(encoding="utf-8").rstrip("\n").split("\n") if x.strip()]
    gorulen, ilanlar = set(), []
    for d in ham:
        aciklama = normalize_metin(d.get("description") or "")
        if len(aciklama) < 150:
            continue  # neredeyse boş ilanlar çıkarım için anlamsız
        metin = kvkk_maskele(f"{normalize_metin(d['title'])}\n\n{aciklama}")
        h = hashlib.sha256(aciklama.encode()).hexdigest()[:16]
        if h in gorulen:
            continue
        gorulen.add(h)
        ilanlar.append({
            "id": f"isbul_{d['slug'].rsplit('-', 1)[-1]}",
            "kaynak": "isbul.net", "url": d["url"], "baslik": d["title"],
            "sirket": d.get("company"), "metin": metin, "hash": h,
            "site_alanlari": {k: d.get(k) for k in (
                "city", "district", "position", "sector", "work_type", "salary",
                "experience_level", "education_level", "vacancy_count", "published_at", "expires_at")},
        })
    ilanlar = ilanlar[:HEDEF]
    # Tabakalı test seçimi: sektör grupları içinden orantılı
    rnd = random.Random(TOHUM)
    gruplar = defaultdict(list)
    for i in ilanlar:
        gruplar[i["site_alanlari"]["sector"] or "Diğer"].append(i)
    sira = []
    for g in gruplar.values():
        rnd.shuffle(g)
    while any(gruplar.values()):
        for ad in sorted(gruplar):
            if gruplar[ad]:
                sira.append(gruplar[ad].pop())
    test_idler = {i["id"] for i in sira[:TEST_N]}
    for i in ilanlar:
        i["kume"] = "test" if i["id"] in test_idler else "gelistirme"
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    with CIKTI.open("w", encoding="utf-8") as f:
        for i in ilanlar:
            f.write(json.dumps(i, ensure_ascii=False) + "\n")
    n_test = sum(i["kume"] == "test" for i in ilanlar)
    print(f"{len(ham)} ham -> {len(ilanlar)} ilan ({n_test} test, {len(ilanlar) - n_test} geliştirme)")
    print("Test kümesinde site-maaşlı ilan:",
          sum(1 for i in ilanlar if i["kume"] == "test" and i["site_alanlari"]["salary"]))
    print("Sektör sayısı:", len({i['site_alanlari']['sector'] for i in ilanlar}))


if __name__ == "__main__":
    main()
