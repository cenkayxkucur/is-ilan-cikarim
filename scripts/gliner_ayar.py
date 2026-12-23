"""GLiNER etiket adı ve eşik seçimi — YALNIZCA geliştirme (dev) kümesinde.

    uv run python scripts/gliner_ayar.py
Çıktı: results/tablolar/gliner_ayar_dev.md
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.common.ozet import ozetle  # noqa: E402
from src.eval.degerlendir import ilan_sayimlari, prf, toplam, yukle_altin  # noqa: E402
from src.ner.modeller import b2_cikar  # noqa: E402

ETIKET_SETLERI = {
    "TR-genel": {"iş pozisyonu": "pozisyon", "şehir": "sehir", "deneyim süresi": "deneyim",
                 "beceri": "beceri", "maaş": "maas"},
    "TR-ayrıntılı": {"iş pozisyonu": "pozisyon", "şehir": "sehir", "deneyim süresi": "deneyim",
                     "beceri": "beceri", "yazılım programı": "beceri", "yabancı dil": "beceri",
                     "ehliyet veya belge": "beceri", "maaş": "maas"},
    "TR-teknik": {"aranan pozisyon": "pozisyon", "şehir": "sehir", "deneyim süresi": "deneyim",
                  "teknik beceri": "beceri", "bilgisayar programı": "beceri", "yabancı dil": "beceri",
                  "sürücü belgesi": "beceri", "sertifika": "beceri", "maaş": "maas"},
    "EN": {"job title": "pozisyon", "city": "sehir", "years of experience": "deneyim",
           "skill": "beceri", "software": "beceri", "language": "beceri",
           "driving license": "beceri", "certificate": "beceri", "salary": "maas"},
    "EN-teknik": {"job title": "pozisyon", "city": "sehir", "years of experience": "deneyim",
                  "technical skill": "beceri", "software tool": "beceri", "foreign language": "beceri",
                  "license or certificate": "beceri", "salary": "maas"},
}
ESIKLER = [0.3, 0.4, 0.5, 0.6]
ALANLAR = ["sehir", "deneyim_istenen", "beceriler", "pozisyon_gevsek", "maas"]

altin = yukle_altin("dev")
ilanlar = {d["id"]: d for d in map(json.loads, (KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").rstrip("\n").split("\n"))}
satirlar = ["| Etiket seti | Eşik | " + " | ".join(ALANLAR) + " | ort. F1 |", "|---|---|" + "---|" * (len(ALANLAR) + 1)]
en_iyi = None
for ad, etk in ETIKET_SETLERI.items():
    for esik in ESIKLER:
        sayimlar = [ilan_sayimlari(ozetle(b2_cikar(ilanlar[i]["metin"], baglam=True, esik=esik, etiketler=etk)),
                                   altin[i]) for i in altin]
        f1 = [prf(*toplam(sayimlar, a))[2] for a in ALANLAR]
        ort = sum(f1) / len(f1)
        satirlar.append(f"| {ad} | {esik} | " + " | ".join(f"{x:.2f}" for x in f1) + f" | **{ort:.2f}** |")
        if en_iyi is None or ort > en_iyi[0]:
            en_iyi = (ort, ad, esik)
        print(satirlar[-1], flush=True)
md = "### GLiNER etiket/eşik taraması (dev, 25 ilan, F1)\n\n" + "\n".join(satirlar) + \
     f"\n\n**Seçilen:** {en_iyi[1]} @ {en_iyi[2]} (ort. F1 {en_iyi[0]:.2f})\n"
(KOK / "results/tablolar").mkdir(parents=True, exist_ok=True)
(KOK / "results/tablolar/gliner_ayar_dev.md").write_text(md, encoding="utf-8")
print(md.splitlines()[-1])
