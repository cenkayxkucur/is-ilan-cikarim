"""Alan bazında Precision / Recall / F1 + bootstrap güven aralığı + eşleştirilmiş fark testi.

    uv run python -m src.eval.degerlendir --kume test
    uv run python -m src.eval.degerlendir --kume dev

Eşleşme kuralları (plan §9.1), normalize değerler üzerinde:
- sehir, beceriler      : küme  -> TP=|P∩G|, FP=|P−G|, FN=|G−P|
- deneyim_*, maas       : tek değer -> altın boş & tahmin boş: sayılmaz; yalnız tahmin: FP;
                          yalnız altın: FN; ikisi de dolu ve farklı: FP+FN
- pozisyon (katı)       : normalize metin eşitliği
- pozisyon (gevşek)     : jeton örtüşme F1 >= 0.5 ise doğru
"""
from __future__ import annotations

import argparse
import json
import random

from src.common.metin import KOK
from src.normalize.normal import pozisyon_normalize

YONTEMLER = ["kural", "ner_bert", "ner_gliner", "ner_gliner_baglam", "hibrit"]
INCE = ["gliner_ince", "berturk_ince"]   # öğrenci etiketleriyle ince ayar; çıktı dosyası varsa tabloya girer
YONTEM_AD = {"kural": "A · Kural", "ner_bert": "B1 · BERTurk-NER", "ner_gliner": "B2 · GLiNER",
             "ner_gliner_baglam": "B2+ · GLiNER+bağlam", "hibrit": "C · Hibrit",
             "gliner_ince": "B3 · GLiNER (ince ayarlı)", "berturk_ince": "B4 · BERTurk (ince ayarlı)"}
ALANLAR = ["sehir", "deneyim_istenen", "deneyim_tercih", "beceriler", "pozisyon_kati",
           "pozisyon_gevsek", "maas"]
ALAN_AD = {"sehir": "Şehir", "deneyim_istenen": "Deneyim (istenen)", "deneyim_tercih": "Deneyim (tercih)",
           "beceriler": "Beceri", "pozisyon_kati": "Pozisyon (katı)", "pozisyon_gevsek": "Pozisyon (gevşek)",
           "maas": "Maaş"}


def _jeton_f1(a: str, b: str) -> float:
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return 0.0
    ortak = len(ta & tb)
    if not ortak:
        return 0.0
    p, r = ortak / len(ta), ortak / len(tb)
    return 2 * p * r / (p + r)


def _tekli(p, g, esit) -> tuple[int, int, int]:
    if p is None and g is None:
        return 0, 0, 0
    if p is None:
        return 0, 0, 1
    if g is None:
        return 0, 1, 0
    return (1, 0, 0) if esit(p, g) else (0, 1, 1)


def _maas_esit(p, g) -> bool:
    if p["min"] == "ASGARI" or g["min"] == "ASGARI":
        return p["min"] == g["min"]
    # Altında para birimi belirsizse (ör. "USD-EURO-TL") para karşılaştırılmaz.
    para_ok = g.get("para") is None or p.get("para") == g["para"]
    return abs(p["min"] - g["min"]) < 1 and abs(p["max"] - g["max"]) < 1 and para_ok


def ilan_sayimlari(tahmin: dict, altin: dict) -> dict[str, tuple[int, int, int]]:
    s = {}
    for alan in ("sehir", "beceriler"):
        P, G = set(tahmin.get(alan) or []), set(altin.get(alan) or [])
        s[alan] = (len(P & G), len(P - G), len(G - P))
    for alan in ("deneyim_istenen", "deneyim_tercih"):
        s[alan] = _tekli(tahmin.get(alan), altin.get(alan), lambda a, b: abs(a - b) < 0.01)
    s["maas"] = _tekli(tahmin.get("maas"), altin.get("maas"), _maas_esit)
    dil = altin.get("dil", "tr")
    pp = pozisyon_normalize(tahmin["pozisyon"], dil) if tahmin.get("pozisyon") else None
    gp = pozisyon_normalize(altin["pozisyon"], dil) if altin.get("pozisyon") else None
    s["pozisyon_kati"] = _tekli(pp, gp, lambda a, b: a == b)
    s["pozisyon_gevsek"] = _tekli(pp, gp, lambda a, b: _jeton_f1(a, b) >= 0.5)
    return s


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def toplam(sayimlar: list[dict], alan: str) -> tuple[int, int, int]:
    return tuple(sum(s[alan][k] for s in sayimlar) for k in range(3))


def bootstrap(sayimlar: list[dict], alan: str, n: int = 1000, tohum: int = 7) -> tuple[float, float]:
    rnd = random.Random(tohum)
    fler = sorted(prf(*toplam([rnd.choice(sayimlar) for _ in sayimlar], alan))[2] for _ in range(n))
    return fler[int(0.025 * n)], fler[int(0.975 * n) - 1]


def eslestirilmis_fark(s_a: list[dict], s_b: list[dict], alan: str, n: int = 1000, tohum: int = 11):
    """A−B F1 farkı; p ≈ farkın işaretinin bootstrap'te tersine dönme oranı (iki yönlü)."""
    rnd = random.Random(tohum)
    gercek = prf(*toplam(s_a, alan))[2] - prf(*toplam(s_b, alan))[2]
    ters = 0
    idx = list(range(len(s_a)))
    for _ in range(n):
        o = [rnd.choice(idx) for _ in idx]
        d = prf(*toplam([s_a[i] for i in o], alan))[2] - prf(*toplam([s_b[i] for i in o], alan))[2]
        if (d <= 0 < gercek) or (d >= 0 > gercek) or gercek == 0:
            ters += 1
    return gercek, min(1.0, 2 * ters / n)


def yukle_altin(kume: str) -> dict:
    """Altın etiketler; beceriler ham metinden ORTAK normalizasyonla yeniden üretilir (tutarlılık)."""
    from src.normalize.normal import beceri_kumesi, beceri_sadelestir
    yol = KOK / "data" / "gold" / f"{kume}.jsonl"
    if not yol.exists():
        raise FileNotFoundError(f"{yol.relative_to(KOK)} yok: etiketler depoda paylaşılmaz, önce kendi ilanlarınızı "
                                "etiketleyin (docs/KURULUM.md, 4. bölüm)")
    altin = {d["id"]: d for d in map(json.loads, yol.read_text(encoding="utf-8").rstrip("\n").split("\n")) if d}
    dil = "en" if kume.startswith("en") else "tr"
    for d in altin.values():
        d["dil"] = dil
        parcalar = [p.strip() for p in (d.get("beceriler_ham") or "").split(",") if p.strip()]
        d["beceriler"] = sorted(beceri_sadelestir({b for p in parcalar for b in beceri_kumesi(p, dil)}))
    return altin


def yukle_tahmin(yontem: str) -> dict:
    yol = KOK / "results" / "cikarimlar" / f"{yontem}.jsonl"
    return {d["id"]: d["ozet"] for d in map(json.loads, yol.read_text(encoding="utf-8").rstrip("\n").split("\n")) if d}


def degerlendir(kume: str, yontemler: list[str] | None = None) -> dict:
    altin = yukle_altin(kume)
    sonuc = {"kume": kume, "n_ilan": len(altin), "yontemler": {}}
    tum_sayim = {}
    var = [y for y in INCE if (KOK / "results" / "cikarimlar" / f"{y}.jsonl").exists()]
    for y in yontemler or YONTEMLER + var:
        tah = yukle_tahmin(y)
        sayimlar = [ilan_sayimlari(tah[i], altin[i]) for i in altin]
        tum_sayim[y] = sayimlar
        alanlar = {}
        for alan in ALANLAR:
            tp, fp, fn = toplam(sayimlar, alan)
            p, r, f = prf(tp, fp, fn)
            lo, hi = bootstrap(sayimlar, alan)
            alanlar[alan] = {"P": p, "R": r, "F1": f, "TP": tp, "FP": fp, "FN": fn,
                             "destek": tp + fn, "F1_GA": [lo, hi]}
        ana = [a for a in ALANLAR if a != "pozisyon_kati"]
        alanlar["makro_F1"] = sum(alanlar[a]["F1"] for a in ana) / len(ana)
        sonuc["yontemler"][y] = alanlar
    if "kural" in tum_sayim:
        sonuc["fark_kural_vs"] = {
            y: {a: dict(zip(("fark", "p"), eslestirilmis_fark(tum_sayim["kural"], tum_sayim[y], a)))
                for a in ALANLAR} for y in tum_sayim if y != "kural"}
    return sonuc


def tablo_md(sonuc: dict) -> str:
    ys = list(sonuc["yontemler"])
    satir = ["| Alan (destek) | " + " | ".join(YONTEM_AD[y] for y in ys) + " |",
             "|---|" + "---|" * len(ys)]
    for a in ALANLAR:
        d = sonuc["yontemler"][ys[0]][a]["destek"]
        hucre = []
        for y in ys:
            m = sonuc["yontemler"][y][a]
            if m["TP"] + m["FP"] == 0:
                hucre.append("—")
            else:
                hucre.append(f"{m['P']:.2f} / {m['R']:.2f} / **{m['F1']:.2f}**")
        satir.append(f"| {ALAN_AD[a]} ({d}) | " + " | ".join(hucre) + " |")
    satir.append("| **Makro F1** | " + " | ".join(f"**{sonuc['yontemler'][y]['makro_F1']:.2f}**" for y in ys) + " |")
    return "\n".join(satir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kume", default="test", choices=["test", "dev", "en_test"])
    a = ap.parse_args()
    s = degerlendir(a.kume)
    out = KOK / "results" / "tablolar"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"sonuclar_{a.kume}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    md = f"### {a.kume} kümesi ({s['n_ilan']} ilan) — P / R / **F1**\n\n" + tablo_md(s)
    (out / f"sonuclar_{a.kume}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
