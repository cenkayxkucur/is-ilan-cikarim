"""Bileşik sorgu ayrıştırıcısının değerlendirmesi: data/gold/sorgu_testi.yaml.

Alan bazında doğruluk + sorgu bazında tam eşleşme. Beceri grupları sırasız (grup içi ve gruplar arası) karşılaştırılır.
    uv run python scripts/sorgu_testi.py          -> results/tablolar/sorgu_testi.md
"""
import json
import sys
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.normalize.meslek import katla  # noqa: E402
from src.sorgu import sorgu_coz  # noqa: E402

ALANLAR = ["sehirler", "haric_sehirler", "uzaktan", "beceri_gruplari", "haric_beceriler", "pozisyonlar",
           "haric_pozisyonlar", "deneyim_min", "deneyim_max", "maas_min", "maas_para", "maas_var", "ilan_dili"]


def norm(alan, v):
    if v is None:
        return None
    if alan == "beceri_gruplari":
        return frozenset(frozenset(g) for g in v)
    if alan in ("pozisyonlar", "haric_pozisyonlar"):
        return frozenset(katla(x) for x in v)
    if isinstance(v, list):
        return frozenset(v)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return v


def main(dosya="sorgu_testi"):
    testler = yaml.safe_load((KOK / f"data/gold/{dosya}.yaml").read_text(encoding="utf-8"))["sorgular"]
    alan_dogru = {a: [0, 0] for a in ALANLAR}
    satirlar, tam = [], 0
    for t in testler:
        f = sorgu_coz(t["q"])
        hatalar = []
        for a in ALANLAR:
            g, p = norm(a, t["beklenen"].get(a)), norm(a, f.get(a))
            if g is None and p is None:
                continue
            alan_dogru[a][1] += 1
            if g == p:
                alan_dogru[a][0] += 1
            else:
                hatalar.append(f"{a}: beklenen={t['beklenen'].get(a)} bulunan={f.get(a)}")
        tam += not hatalar
        satirlar.append((t["q"], f.get("aciklama"), hatalar))
    n = len(testler)
    md = [f"**Tam doğru yorumlanan sorgu: {tam}/{n}**", "", "| Alan | Doğru / ilgili sorgu |", "|---|---|"]
    md += [f"| {a} | {d}/{t} |" for a, (d, t) in alan_dogru.items() if t]
    md += ["", "**Hatalı sorgular:**"]
    md += [f"- `{q}`\n  - yorum: {' · '.join(ac or [])}\n  - " + "\n  - ".join(h) for q, ac, h in satirlar if h]
    (KOK / f"results/tablolar/{dosya}.md").write_text("\n".join(md), encoding="utf-8")
    (KOK / f"results/tablolar/{dosya}.json").write_text(json.dumps(
        [{"q": q, "yorum": ac, "hatalar": h} for q, ac, h in satirlar], ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sorgu_testi")
