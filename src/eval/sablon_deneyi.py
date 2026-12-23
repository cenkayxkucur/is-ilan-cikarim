"""Deney: "Üretken şablon ile güvenilir şablon birbiriyle çelişir" (plan §11).

Deneyim (L1→L4) ve şehir (S1→S4) şablon merdivenlerinin her basamağı TEK BAŞINA, istisna
kuralları KAPALI çalıştırılır. Ölçülenler:
  - Üretkenlik: 200 ilanın tamamında eşleşme sayısı ve kapsanan ilan oranı (etiket gerekmez)
  - P / R / F1 : altın etiketlere göre (değer kümesi düzeyinde)
Ek olarak KASKAD: her ilanda önce en güvenilir basamak denenir, eşleşme yoksa bir alta inilir.

    uv run python -m src.eval.sablon_deneyi --kume test
"""
from __future__ import annotations

import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from src.common.metin import KOK  # noqa: E402
from src.eval.degerlendir import prf, yukle_altin  # noqa: E402
from src.rules.kurallar import DENEYIM_MERDIVEN, SEHIR_MERDIVEN, deneyim_bul, sehir_bul  # noqa: E402

ILANLAR = KOK / "data" / "interim" / "ilanlar.jsonl"


def _deneyim(metin: str, seviye: str) -> list[dict]:
    return deneyim_bul(metin, DENEYIM_MERDIVEN[seviye], istisna=False)


def _sehir(metin: str, seviye: str) -> list[dict]:
    return sehir_bul(metin, seviye)


ALANLAR = {
    "deneyim": {"fn": _deneyim, "seviyeler": list(DENEYIM_MERDIVEN), "merdiven": DENEYIM_MERDIVEN,
                "altin": lambda g: {v for v in (g.get("deneyim_istenen"), g.get("deneyim_tercih")) if v is not None}},
    "sehir": {"fn": _sehir, "seviyeler": list(SEHIR_MERDIVEN), "merdiven": SEHIR_MERDIVEN,
              "altin": lambda g: set(g.get("sehir") or [])},
}


def deney(kume: str) -> dict:
    ilanlar = [json.loads(x) for x in ILANLAR.read_text(encoding="utf-8").rstrip("\n").split("\n") if x.strip()]
    altin = yukle_altin(kume)
    sonuc = {}
    for alan, c in ALANLAR.items():
        satirlar = []
        tahmin_seviye = {}  # (seviye, id) -> değer kümesi
        for sev in c["seviyeler"]:
            eslesme, kapsanan, ornek_fp = 0, 0, []
            for il in ilanlar:
                b = c["fn"](il["metin"], sev)
                tahmin_seviye[(sev, il["id"])] = ({x["deger"] for x in b}, b)
                eslesme += len(b)
                kapsanan += bool(b)
            tp = fp = fn = 0
            for i, g in altin.items():
                P, bulgular = tahmin_seviye[(sev, i)]
                G = c["altin"](g)
                tp, fp, fn = tp + len(P & G), fp + len(P - G), fn + len(G - P)
                metin = next(x["metin"] for x in ilanlar if x["id"] == i)
                for x in bulgular:
                    if x["deger"] not in G and len(ornek_fp) < 6:
                        ornek_fp.append(metin[max(0, x["bas"] - 40):x["son"] + 40].replace("\n", " "))
            p, r, f = prf(tp, fp, fn)
            s0 = c["merdiven"][sev][0]
            satirlar.append({"seviye": sev, "uzunluk": s0.uzunluk, "aciklama": s0.aciklama,
                             "eslesme": eslesme, "kapsanan_ilan": kapsanan,
                             "kapsama_orani": kapsanan / len(ilanlar), "P": p, "R": r, "F1": f,
                             "TP": tp, "FP": fp, "FN": fn, "ornek_fp": ornek_fp})
        # Kaskad: güvenilirden üretkene geri düşme (tam: en alta kadar; sınırlı: 2. basamakta dur)
        sev = c["seviyeler"]
        for ad, zincir in ((f"KASKAD {sev[-1]}→{sev[0]}", list(reversed(sev))),
                           (f"KASKAD {sev[-1]}→{sev[1]}", list(reversed(sev[1:])))):
            tp = fp = fn = 0
            for i, g in altin.items():
                P = set()
                for s_ in zincir:
                    P = tahmin_seviye[(s_, i)][0]
                    if P:
                        break
                G = c["altin"](g)
                tp, fp, fn = tp + len(P & G), fp + len(P - G), fn + len(G - P)
            p, r, f = prf(tp, fp, fn)
            satirlar.append({"seviye": ad, "kaskad": True, "uzunluk": None,
                             "aciklama": "güvenilirden üretkene geri düşme",
                             "P": p, "R": r, "F1": f, "TP": tp, "FP": fp, "FN": fn})
        sonuc[alan] = satirlar
    return sonuc


def ciz(sonuc: dict, kume: str) -> None:
    out = KOK / "results" / "sekiller"
    out.mkdir(parents=True, exist_ok=True)
    fig, eksenler = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, (alan, satirlar) in zip(eksenler, sonuc.items()):
        mer = [s for s in satirlar if not s.get("kaskad")]
        kaslar = [s for s in satirlar if s.get("kaskad")]
        x = [s["seviye"] for s in mer]
        ax.plot(x, [s["P"] for s in mer], "o-", label="Precision", color="#2563eb")
        ax.plot(x, [s["R"] for s in mer], "s-", label="Recall", color="#dc2626")
        ax.plot(x, [s["F1"] for s in mer], "^--", label="F1", color="#6b7280")
        for kas, renk in zip(kaslar, ("#16a34a", "#ca8a04")):
            ax.axhline(kas["F1"], ls=":", color=renk, label=f"{kas['seviye']} F1 = {kas['F1']:.2f}")
        ax2 = ax.twinx()
        ax2.bar(x, [s["kapsama_orani"] for s in mer], alpha=0.12, color="#111827")
        ax2.set_ylim(0, 1.05)
        ax2.set_ylabel("Kapsanan ilan oranı (üretkenlik)", color="#6b7280", fontsize=8)
        ax.set_ylim(0, 1.05)
        ax.set_title(f"{'Deneyim' if alan == 'deneyim' else 'Şehir'}: kısa → uzun şablon")
        ax.set_xlabel("Şablon basamağı (kısıt sayısı artar →)")
        ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout()
    fig.savefig(out / f"sablon_deneyi_{kume}.png", dpi=160)


def tablo_md(sonuc: dict, kume: str) -> str:
    md = [f"### Üretken ↔ güvenilir şablon deneyi ({kume} kümesi)\n"]
    for alan, satirlar in sonuc.items():
        md += [f"\n**{alan.capitalize()}**\n", "| Basamak | Kısıt | Eşleşme (200 ilan) | Kapsanan ilan | P | R | F1 |",
               "|---|---|---|---|---|---|---|"]
        for s in satirlar:
            if s.get("kaskad"):
                md.append(f"| **{s['seviye']}** | {s['aciklama']} | — | — | {s['P']:.2f} | {s['R']:.2f} | **{s['F1']:.2f}** |")
            else:
                md.append(f"| {s['seviye']} | {s['aciklama']} | {s['eslesme']} | %{100 * s['kapsama_orani']:.0f} | "
                          f"{s['P']:.2f} | {s['R']:.2f} | **{s['F1']:.2f}** |")
    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kume", default="test", choices=["test", "dev"])
    k = ap.parse_args().kume
    s = deney(k)
    out = KOK / "results" / "tablolar"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"sablon_deneyi_{k}.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    md = tablo_md(s, k)
    (out / f"sablon_deneyi_{k}.md").write_text(md, encoding="utf-8")
    ciz(s, k)
    print(md)


if __name__ == "__main__":
    main()
