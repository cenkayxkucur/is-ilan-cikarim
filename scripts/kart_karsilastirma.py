"""Metinden çıkarılan şehir ↔ kaynağın ilan kartındaki şehir (gümüş etiket) karşılaştırması.

Kartta şehir olan tüm ilanlarda (sabit derlem + canlı), her yöntem için:
  * kart şehri metinden de bulundu mu (gümüş duyarlılık),
  * metinde hiç şehir bulunamadı mı (bilgi yalnız kartta → kart katmanının kazandırdığı),
  * metinden kartta olmayan şehir çıktı mı (iş yeri değil, anılan yer: "İzmir limanına sevkiyat").
Kart alanı altın etiket DEĞİLDİR (şirket merkezi/şube girilmiş olabilir); bu yüzden 'gümüş' denir.

    uv run python scripts/kart_karsilastirma.py   -> results/tablolar/kart_karsilastirma.md
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.db.veritabani import YONTEMLER, baglan  # noqa: E402
from src.eval.degerlendir import YONTEM_AD  # noqa: E402


def main():
    con = baglan()
    kart = {r["ilan_id"]: set(json.loads(r["sehirler"] or "[]")) for r in
            con.execute("SELECT ilan_id, sehirler FROM site_bilgi")}
    kart = {i: s for i, s in kart.items() if s}
    dil = dict(con.execute("SELECT id, dil FROM ilan").fetchall())
    md = [f"Kartında şehir bulunan ilan: **{len(kart)}** "
          f"(Türkçe {sum(dil[i] == 'tr' for i in kart)}, İngilizce {sum(dil[i] == 'en' for i in kart)})", "",
          "| Yöntem | Dil | Kart şehri metinden de bulundu | Metinde hiç şehir yok (yalnız kartta) | "
          "Metinden karttakine ek şehir (anılan yer) |", "|---|---|---|---|---|"]
    ornek = []
    for y in YONTEMLER:
        metin = {}
        for i, s in con.execute("SELECT ilan_id, sehir FROM ozet_sehir WHERE yontem=? AND sehir!='UZAKTAN'", (y,)):
            metin.setdefault(i, set()).add(s)
        for d in ("tr", "en"):
            idler = [i for i in kart if dil[i] == d]
            if not idler:
                continue
            bulundu = sum(bool(kart[i] & metin.get(i, set())) for i in idler)
            yok = sum(not metin.get(i) for i in idler)
            ek = [i for i in idler if metin.get(i, set()) - kart[i]]
            n = len(idler)
            md.append(f"| {YONTEM_AD[y]} | {d} | {bulundu}/{n} (%{100 * bulundu / n:.0f}) | "
                      f"{yok}/{n} (%{100 * yok / n:.0f}) | {len(ek)}/{n} (%{100 * len(ek) / n:.0f}) |")
            if y == "kural" and d == "tr":
                ornek = [(i, sorted(kart[i]), sorted(metin[i] - kart[i])) for i in ek[:8]]
    md += ["", "Kural (TR) — metinden karttakine ek şehir çıkan örnekler (kart → metindeki ek):"]
    md += [f"- `{i}`: kart {k} · metinde ayrıca {e}" for i, k, e in ornek]
    (KOK / "results/tablolar/kart_karsilastirma.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
