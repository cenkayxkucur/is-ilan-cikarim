"""isbul.net resmi Agent API'sinden ilan toplayıcı.

Kaynak ve izin gerekçesi:
- https://www.isbul.net/llms.txt ve /api/agent: yapay zekâ araçlarının kimlik
  doğrulamasız kullanması için yayınlanmış herkese açık API.
- Kullanım koşulları md. 6: ticari olmayan, yalnızca kişisel kullanım için,
  bir defaya özgü kopyalamaya izin verilir. Bu proje akademiktir; ham veri
  yeniden dağıtılmaz (data/raw .gitignore'dadır).

Kibar toplama: istekler arası >= 1.5 sn, tek iş parçacığı, tekrar çekmez (önbellek).

Kullanım:
    uv run python -m src.collect.isbul --hedef 200
"""
from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import requests

API = "https://www.isbul.net/api/agent"
UA = "TR-JobIE-Academic/0.1 (non-commercial university NLP project)"
KOK = Path(__file__).resolve().parents[2]
RAW = KOK / "data" / "raw" / "isbul"
BEKLE = 1.5

oturum = requests.Session()
oturum.headers["User-Agent"] = UA


def _get(url: str, params: dict | None = None) -> dict:
    for deneme in range(4):
        r = oturum.get(url, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(10 * (deneme + 1))
            continue
        r.raise_for_status()
        time.sleep(BEKLE)
        return r.json()
    raise RuntimeError(f"Çok fazla 429: {url}")


def liste_cek() -> list[dict]:
    """Tüm aktif ilanların özet listesini çeker (sayfa başı 25)."""
    yol = RAW / "liste.json"
    if yol.exists():
        return json.loads(yol.read_text(encoding="utf-8"))
    ilk = _get(f"{API}/jobs", {"per_page": 25, "page": 1})
    ilanlar = list(ilk["data"])
    son = ilk["meta"]["last_page"]
    for sayfa in range(2, son + 1):
        ilanlar += _get(f"{API}/jobs", {"per_page": 25, "page": sayfa})["data"]
        print(f"  liste sayfa {sayfa}/{son}  toplam={len(ilanlar)}")
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(ilanlar, ensure_ascii=False, indent=1), encoding="utf-8")
    return ilanlar


def tabakali_sec(ilanlar: list[dict], hedef: int, tohum: int = 42) -> list[dict]:
    """Sektöre göre tabakalı seçim; maaş bilgisi olan ilanlara hafif ağırlık.

    Amaç: tek bir sektörün (ör. hizmet) baskın olmasını önlemek ve maaş alanında
    test kümesinde yeterli örnek bulunmasını sağlamak (plan §5.2).
    """
    rnd = random.Random(tohum)
    tekil = {i["slug"]: i for i in ilanlar}.values()
    gruplar: dict[str, list[dict]] = defaultdict(list)
    for i in tekil:
        gruplar[i.get("sector") or "Diğer"].append(i)
    for g in gruplar.values():
        rnd.shuffle(g)
        g.sort(key=lambda i: i.get("salary") is None)  # maaşlılar öne (karışık kalır)
    secilen: list[dict] = []
    # round-robin: her sektörden sırayla birer ilan
    while len(secilen) < hedef and any(gruplar.values()):
        for ad in sorted(gruplar, key=lambda k: -len(gruplar[k])):
            if gruplar[ad] and len(secilen) < hedef:
                secilen.append(gruplar[ad].pop(0))
    return secilen


def detay_cek(slug: str) -> dict:
    yol = RAW / "detay" / f"{slug}.json"
    if yol.exists():
        return json.loads(yol.read_text(encoding="utf-8"))
    veri = _get(f"{API}/jobs/{slug}")["data"]
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return veri


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hedef", type=int, default=200)
    a = ap.parse_args()
    print("Liste çekiliyor...")
    ilanlar = liste_cek()
    print(f"Aktif ilan: {len(ilanlar)}")
    secilen = tabakali_sec(ilanlar, a.hedef + 20)  # boş/kısa metinler elenecek diye pay
    detaylar = []
    for n, i in enumerate(secilen, 1):
        d = detay_cek(i["slug"])
        detaylar.append(d)
        if n % 20 == 0:
            print(f"  detay {n}/{len(secilen)}")
    cikti = KOK / "data" / "raw" / "isbul_detaylar.jsonl"
    with cikti.open("w", encoding="utf-8") as f:
        for d in detaylar:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"Yazıldı: {cikti} ({len(detaylar)} ilan)")


if __name__ == "__main__":
    main()
