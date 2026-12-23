"""Canlı getirmenin bileşik sorgularla testi: canlı getirme öncesi/sonrası sonuç sayısı, getirilen/eklenen ilan,
süre ve eklenen ilanların filtreye uyup uymadığı (hibrit yöntemle).
    uv run python scripts/canli_testi.py   -> results/tablolar/canli_testi.md
"""
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.canli.depo import canli_ara_filtre, canli_sorgular  # noqa: E402
from src.canli.kaynaklar import _kota  # noqa: E402
from src.db.veritabani import ara_filtre, baglan  # noqa: E402
from src.sorgu import sorgu_coz  # noqa: E402

SORGULAR = [
    "Ankara veya İzmir'de Excel ve SAP bilen muhasebe ilanları",
    "İstanbul'da Logo veya Mikro bilen ön muhasebe elemanı, en az 1 yıl deneyim",
    "C sınıfı ehliyet ve SRC isteyen şoför ilanları",
    "remote Python or Go backend jobs with at least 3 years of experience",
    "data scientist roles in London or Berlin requiring Python and SQL",
    "Kubernetes, Docker and Terraform devops engineer jobs, salary over $120k",
]


def main():
    con = baglan()
    satir = ["| Sorgu | Kaynaklara giden sorgular | Önce | Getirilen / yeni | Sonra | Süre (sn) |",
             "|---|---|---|---|---|---|"]
    kota0 = _kota("jooble")
    for q in SORGULAR:
        f = sorgu_coz(q)
        once = len(ara_filtre(con, "hibrit", f))
        t0 = time.perf_counter()
        r = canli_ara_filtre(f, limit=8, con=con)
        sure = time.perf_counter() - t0
        sonra = ara_filtre(con, "hibrit", f)
        yeni_uyan = [x["id"] for x in sonra if x["id"] in set(r["eklenen_idler"])]
        satir.append(f"| {q} | {'; '.join(a + (' @ ' + s if s else '') for a, s in canli_sorgular(f))} | {once} | {r['getirilen']} / {r['eklenen']} | "
                     f"{len(sonra)} (yeni: {len(yeni_uyan)}) | {sure:.0f} |")
        print(satir[-1], flush=True)
    md = "\n".join(satir) + (f"\n\nJooble günlük kotasından bu testte harcanan: {_kota('jooble') - kota0} istek. "
                             "'Getirilen' kaynakların anahtar sözcük/şehir araması; 'Sonra' bütün bileşik koşullar "
                             "(VE grupları, hariçler, deneyim, maaş) uygulandıktan sonra kalan ilan sayısı.")
    (KOK / "results/tablolar/canli_testi.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
