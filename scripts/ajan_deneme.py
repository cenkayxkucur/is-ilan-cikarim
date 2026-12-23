"""Agentic RAG için küçük davranış deneyi: araç seçimi, kaynak doğrulama, uydurma kimlik, süre.

    uv run python scripts/ajan_deneme.py   -> results/tablolar/ajan_deneme.md / .json
Beklenen araç elle belirlenmiştir; doğruluk 'ilk çağrılan araç beklenenle aynı mı' ölçüsüdür.
"""
import json
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.rag.ajan import calistir  # noqa: E402

SORULAR = [
    ("İstanbul'da Excel bilen muhasebe ilanları hangileri?", "ilan_ara"),
    ("Ankara'daki ilanlarda en çok hangi beceriler isteniyor?", "istatistik"),
    ("SRC belgesi isteyen şoför ilanlarının maaşlarını karşılaştır.", "ilan_ara"),
    ("Remote jobs that require Python and at least 3 years of experience?", "ilan_ara"),
    ("2 yıllık deneyimi olan biri için uygun, maaşı yazan ilanlar var mı?", "ilan_ara"),
    ("isbul_101220 numaralı ilanda ne isteniyor?", "ilan_detay"),
    ("Which cities have the most English job ads?", "istatistik"),
    ("Konya'da çalışabileceğim ilanlar ve şartları neler?", "ilan_ara"),
]


def main():
    kayitlar = []
    for soru, beklenen in SORULAR:
        t0 = time.perf_counter()
        araclar, son = [], None
        for tur, icerik in calistir(soru):
            if tur == "arac":
                araclar.append(icerik)
            elif tur == "yanit":
                son = icerik
        sure = time.perf_counter() - t0
        kayitlar.append({"soru": soru, "beklenen": beklenen, "araclar": araclar,
                         "ilk_arac_dogru": bool(araclar) and araclar[0]["ad"] == beklenen,
                         "kaynak_sayisi": len(son["kaynaklar"]), "uydurma": son["uydurma"],
                         "sure_sn": round(sure, 1), "yanit": son["metin"]})
        print(f"{sure:5.1f}s  {beklenen:11s} -> {[a['ad'] for a in araclar]}  kaynak={len(son['kaynaklar'])} "
              f"uydurma={son['uydurma']}", flush=True)
    out = KOK / "results" / "tablolar"
    (out / "ajan_deneme.json").write_text(json.dumps(kayitlar, ensure_ascii=False, indent=1), encoding="utf-8")
    n = len(kayitlar)
    satir = ["| Soru | Beklenen araç | Çağrılan araçlar | Doğrulanan kaynak | Uydurma kimlik | Süre (sn) |",
             "|---|---|---|---|---|---|"]
    for k in kayitlar:
        satir.append(f"| {k['soru']} | {k['beklenen']} | " +
                     " → ".join(f"{a['ad']}" for a in k["araclar"]) +
                     f" | {k['kaynak_sayisi']} | {len(k['uydurma'])} | {k['sure_sn']} |")
    ozet = (f"\n\n**Özet:** ilk araç doğruluğu {sum(k['ilk_arac_dogru'] for k in kayitlar)}/{n}; "
            f"uydurma kimlik içeren yanıt {sum(bool(k['uydurma']) for k in kayitlar)}/{n}; "
            f"ortalama süre {sum(k['sure_sn'] for k in kayitlar) / n:.1f} sn.")
    (out / "ajan_deneme.md").write_text("\n".join(satir) + ozet, encoding="utf-8")
    print(ozet)


if __name__ == "__main__":
    main()
