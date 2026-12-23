"""Veritabanı filtrelerinin doğrulanması: SQL (ara_filtre) sonucu, aynı anlamın Python'daki bağımsız bir
uygulamasıyla (referans) KÜME olarak karşılaştırılır. Fark varsa hangi ilanın neden ayrıştığı yazılır.

Sorgular: üç bileşik sorgu setinin hepsi (60 sorgu) × üç yöntem (kural, hibrit, GLiNER+bağlam).
    uv run python scripts/filtre_testi.py   -> results/tablolar/filtre_testi.md
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.db.veritabani import ara_filtre, baglan  # noqa: E402
from src.normalize.meslek import katla, meslek_gruplari  # noqa: E402
from src.normalize.site import site_bilgisi  # noqa: E402
from src.sorgu import sorgu_coz  # noqa: E402

YONTEMLER = ["kural", "hibrit", "ner_gliner_baglam"]


def veriyi_yukle(con, y):
    ilan = {}
    for r in con.execute("""SELECT o.*, i.dil, i.site_alanlari, COALESCE(d.aktif, 1) AS aktif FROM ozet o
                            JOIN ilan i ON i.id=o.ilan_id LEFT JOIN ilan_durum d ON d.id=i.id WHERE o.yontem=?""", (y,)):
        ilan[r["ilan_id"]] = dict(r) | {"sehir": set(), "beceri": set(), "meslek": set(),
                                        "kart": site_bilgisi(json.loads(r["site_alanlari"] or "{}"), r["dil"])}
    for tablo, kol, alan in (("ozet_sehir", "sehir", "sehir"), ("ozet_beceri", "beceri", "beceri"),
                             ("ozet_meslek", "meslek", "meslek")):
        for i, v in con.execute(f"SELECT ilan_id, {kol} FROM {tablo} WHERE yontem=?", (y,)):
            if i in ilan:
                ilan[i][alan].add(v)
    for x in ilan.values():  # iş yeri: kart şehri varsa o, yoksa metin; UZAKTAN: kart bayrağı varsa o, yoksa metin
        k = x["kart"]
        yer = set(k["sehirler"]) or (x["sehir"] - {"UZAKTAN"})
        if k["uzaktan"] is True or (k["uzaktan"] is None and "UZAKTAN" in x["sehir"]):
            yer.add("UZAKTAN")
        x["yer"] = yer
        if x["maas_max"] is None and k["maas"]:  # maaş: metin varsa o, yoksa kart
            x["maas_max"], x["maas_para"] = k["maas"]["max"], k["maas"]["para"]
    return ilan


def uyar(x, f):
    """Referans: aynı anlam kuralları, saf Python ile."""
    yerler = set(f.get("sehirler") or []) | ({"UZAKTAN"} if f.get("uzaktan") is True else set())
    if yerler and not (x["yer"] & yerler):
        return False
    if f.get("uzaktan") is False and "UZAKTAN" in x["yer"]:
        return False
    if x["yer"] & set(f.get("haric_sehirler") or []):
        return False
    if any(not (x["beceri"] & set(g)) for g in f.get("beceri_gruplari") or []):
        return False
    if x["beceri"] & set(f.get("haric_beceriler") or []):
        return False

    def poz_uyar(pozlar):
        for p in pozlar:
            if any(u and katla(p) in katla(u) for u in (x["pozisyon"], x["kart"]["pozisyon"])):
                return True
            if x["meslek"] & set(meslek_gruplari(p)):
                return True
        return False

    if f.get("pozisyonlar") and not poz_uyar(f["pozisyonlar"]):
        return False
    if f.get("haric_pozisyonlar") and poz_uyar(f["haric_pozisyonlar"]):
        return False
    di = x["deneyim_istenen"]
    if f.get("deneyim_min") is not None and (di is None or di < f["deneyim_min"]):
        return False
    if f.get("deneyim_max") is not None and di is not None and di > f["deneyim_max"]:
        return False
    if f.get("deneyim_max") == 0 and x["kart"]["tecrube"] == "Deneyimli":
        return False
    if any(f.get(k) and x["kart"][k] not in f[k] for k in ("egitim", "calisma")):
        return False
    if x["kart"]["calisma"] in (f.get("haric_calisma") or []):
        return False
    if f.get("maas_min"):
        if x["maas_max"] is None or x["maas_max"] < f["maas_min"]:
            return False
        if f.get("maas_para") and x["maas_para"] != f["maas_para"]:
            return False
    if f.get("maas_var") and x["maas_max"] is None and not x["maas_asgari"]:
        return False
    if f.get("ilan_dili") and x["dil"] != f["ilan_dili"]:
        return False
    return x["aktif"] == 1


def main():
    con = baglan()
    sorgular = [t["q"] for ad in ("sorgu_testi", "sorgu_testi_2", "sorgu_testi_3")
                for t in yaml.safe_load((KOK / f"data/gold/{ad}.yaml").read_text(encoding="utf-8"))["sorgular"]]
    tutarli, toplam, farklar, sayim = 0, 0, [], defaultdict(dict)
    for y in YONTEMLER:
        veri = veriyi_yukle(con, y)
        for q in sorgular:
            f = sorgu_coz(q)
            sql = {r["id"] for r in ara_filtre(con, y, f)}
            ref = {i for i, x in veri.items() if uyar(x, f)}
            toplam += 1
            sayim[q][y] = len(sql)
            if sql == ref:
                tutarli += 1
            else:
                farklar.append(f"- [{y}] `{q}`: yalnız SQL {sorted(sql - ref)[:5]}, yalnız referans {sorted(ref - sql)[:5]}")
    md = [f"**SQL filtresi ile bağımsız referans aynı sonucu verdi: {tutarli}/{toplam}** "
          f"({len(sorgular)} sorgu × {len(YONTEMLER)} yöntem)", ""]
    md += ["| Sorgu | Kural | Hibrit | GLiNER+bağlam |", "|---|---|---|---|"]
    md += [f"| {q} | {c.get('kural')} | {c.get('hibrit')} | {c.get('ner_gliner_baglam')} |" for q, c in sayim.items()]
    if farklar:
        md += ["", "**Farklar:**", *farklar]
    (KOK / "results/tablolar/filtre_testi.md").write_text("\n".join(md), encoding="utf-8")
    (KOK / "results/tablolar/filtre_testi.json").write_text(json.dumps(sayim, ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
    print("\n".join(md[:1] + (md[-len(farklar) - 2:] if farklar else [])))
    print("\nörnek sayılar:", list(sayim.items())[:5])


if __name__ == "__main__":
    main()
