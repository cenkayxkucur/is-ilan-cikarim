"""Ajanın bileşik sorgularla testi.

Ölçülenler: (1) bileşik soruda sorgu_ile_ara seçildi mi, (2) cümle değiştirilmeden mi verildi (yorum, doğrudan
ayrıştırıcının yorumuyla aynı mı), (3) yanıttaki ilan kimlikleri araç sonuçlarında var mı (uydurma yok mu),
(4) yanıt, araç sonucu boşken ilan uyduruyor mu, (5) süre.
    uv run python scripts/ajan_bilesik_testi.py  -> results/tablolar/ajan_bilesik_testi.md
"""
import json
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.rag.ajan import calistir  # noqa: E402
from src.sorgu import sorgu_coz  # noqa: E402

SORULAR = [
    "Ankara veya İzmir'de Excel bilen, en fazla 2 yıl deneyim isteyen muhasebe ilanlarını listeler misin?",
    "C sınıfı ehliyet ve SRC isteyen, İstanbul hariç şoför ilanları var mı?",
    "Find remote Python or Go backend jobs with at least 3 years of experience.",
    "Kubernetes, Docker and Terraform devops engineer jobs with salary over $120k?",
    "Uzaktan olmayan, garson veya aşçı ilanlarından maaşı yazanlar hangileri?",
    "Show me entry level marketing or content writer jobs that require English.",
]


def main():
    kayit = []
    for soru in SORULAR:
        t0 = time.perf_counter()
        araclar, sonuclar, son = [], [], None
        for tur, ic in calistir(soru):
            if tur == "arac":
                araclar.append(ic)
            elif tur == "sonuc":
                sonuclar.append(ic)
            else:
                son = ic
        sure = time.perf_counter() - t0
        ilk = araclar[0] if araclar else {}
        sia = [a for a in araclar if a["ad"] == "sorgu_ile_ara"]
        yorum_ayni = bool(sia) and sorgu_coz(sia[0]["arguman"].get("sorgu", "")).get("aciklama") == \
            sorgu_coz(soru).get("aciklama")
        toplam = next((s.get("toplam") for s in sonuclar if isinstance(s, dict) and "toplam" in s), None)
        kayit.append({"soru": soru, "araclar": [a["ad"] for a in araclar], "ilk_arac": ilk.get("ad"),
                      "arguman": ilk.get("arguman"), "yorum_ayni": yorum_ayni, "toplam": toplam,
                      "kaynak": son["kaynaklar"], "uydurma": son["uydurma"], "sure": round(sure, 1),
                      "yanit": son["metin"]})
        print(f"{sure:5.1f}s {kayit[-1]['araclar']} yorum_ayni={yorum_ayni} toplam={toplam} "
              f"kaynak={len(son['kaynaklar'])} uydurma={son['uydurma']}", flush=True)
    n = len(kayit)
    md = ["| Soru | Çağrılan araçlar | Cümle aynen verildi | Uyan ilan | Yanıttaki doğrulanan ilan | Uydurma | Süre (sn) |",
          "|---|---|---|---|---|---|---|"]
    md += [f"| {k['soru']} | {' → '.join(k['araclar'])} | {'evet' if k['yorum_ayni'] else 'hayır'} | {k['toplam']} | "
           f"{len(k['kaynak'])} | {len(k['uydurma'])} | {k['sure']} |" for k in kayit]
    md.append(f"\n**Özet:** bileşik soruda sorgu_ile_ara seçimi {sum(k['ilk_arac'] == 'sorgu_ile_ara' for k in kayit)}/{n}; "
              f"cümle ayrıştırıcıya aynı yorumla ulaştı {sum(k['yorum_ayni'] for k in kayit)}/{n}; "
              f"uydurma kimlik içeren yanıt {sum(bool(k['uydurma']) for k in kayit)}/{n}; "
              f"ortalama süre {sum(k['sure'] for k in kayit) / n:.1f} sn.")
    (KOK / "results/tablolar/ajan_bilesik_testi.md").write_text("\n".join(md), encoding="utf-8")
    (KOK / "results/tablolar/ajan_bilesik_testi.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1),
                                                                 encoding="utf-8")
    print(md[-1])


if __name__ == "__main__":
    main()
