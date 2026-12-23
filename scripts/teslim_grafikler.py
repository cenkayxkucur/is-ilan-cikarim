"""Rapor grafikleri (statik PNG, açık zemin): alan bazında F1 + %95 bootstrap GA, ilan uzunluğu dağılımı.

Sayılar results/tablolar/*.json ve data/interim/*.jsonl'den okunur (elle sayı kopyalanmaz).
Grafikte üç yöntem gösterilir (A, B2+, C); beş yöntemin tamamı rapordaki tablolardadır.
    uv run python scripts/teslim_grafikler.py
"""
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
T, CIKTI = KOK / "results" / "tablolar", KOK / "results" / "sekiller"
YONTEM = [("kural", "A · Kural", "#257de0"), ("ner_gliner_baglam", "B2+ · GLiNER+bağlam", "#f47230"),
          ("hibrit", "C · Hibrit", "#00b894")]
ALAN = [("sehir", "Şehir"), ("deneyim_istenen", "Deneyim\n(istenen)"), ("deneyim_tercih", "Deneyim\n(tercih)"),
        ("beceriler", "Beceri"), ("pozisyon_kati", "Pozisyon\n(katı)"), ("pozisyon_gevsek", "Pozisyon\n(gevşek)"),
        ("maas", "Maaş")]
YAZI, IKINCIL, IZGARA = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "Calibri", "font.size": 10, "axes.edgecolor": IKINCIL,
                     "axes.labelcolor": YAZI, "xtick.color": YAZI, "ytick.color": IKINCIL})


def f1_grafigi(dosya: str, baslik: str, cikti: str) -> None:
    s = json.loads((T / dosya).read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(8.6, 3.5), dpi=200)
    gen, ara = 0.25, 0.03
    for k, (y, ad, renk) in enumerate(YONTEM):
        for i, (alan, _) in enumerate(ALAN):
            v = s["yontemler"][y][alan]
            x = i + (k - 1) * (gen + ara)
            cikti_yok = (v["TP"] + v["FP"]) == 0
            if cikti_yok:
                ax.text(x, 0.02, "—", ha="center", va="bottom", color=IKINCIL, fontsize=9)
                continue
            ax.bar(x, v["F1"], gen, color=renk, label=ad if i == 0 else None, zorder=2)
            alt, ust = v["F1_GA"]
            ax.plot([x, x], [alt, ust], color=YAZI, lw=0.9, zorder=3)
            ax.plot([x - 0.05, x + 0.05], [alt, alt], color=YAZI, lw=0.9, zorder=3)
            ax.plot([x - 0.05, x + 0.05], [ust, ust], color=YAZI, lw=0.9, zorder=3)
    ax.set_xticks(range(len(ALAN)))
    ax.set_xticklabels([f"{a}\n(n={s['yontemler']['kural'][k]['destek']})" for k, a in ALAN], fontsize=8.5)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("F1 (%95 bootstrap GA)")
    ax.yaxis.grid(True, color=IZGARA, lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    ax.set_title(baslik, fontsize=10.5, color=YAZI, loc="left")
    ax.legend(ncol=3, frameon=False, fontsize=8.5, loc="upper right", bbox_to_anchor=(1, 1.14))
    fig.tight_layout()
    fig.savefig(CIKTI / cikti, facecolor="white")
    plt.close(fig)


def uzunluk_grafigi() -> None:
    def oku(ad):
        return [json.loads(x) for x in (KOK / "data/interim" / ad).read_text(encoding="utf-8").rstrip("\n").split("\n")]
    tr = [len(d["metin"]) for d in oku("ilanlar.jsonl")]
    en = [len(d["metin"]) for d in oku("ilanlar_en.jsonl")]
    fig, eksen = plt.subplots(1, 2, figsize=(8.6, 2.6), dpi=200, sharey=False)
    for ax, veri, ad in ((eksen[0], tr, f"Türkçe (isbul.net, {len(tr)} ilan)"),
                         (eksen[1], en, f"İngilizce (Arbeitnow + Remotive, {len(en)} ilan)")):
        ax.hist(veri, bins=20, color="#257de0", edgecolor="white", linewidth=1.0, zorder=2)
        med = int(statistics.median(veri))
        ax.axvline(med, color=YAZI, lw=1, ls="--", zorder=3)
        ax.text(med, ax.get_ylim()[1] * 0.92, f" medyan {med}", color=YAZI, fontsize=8.5)
        ax.set_title(ad, fontsize=9.5, color=YAZI, loc="left")
        ax.set_xlabel("ilan metni uzunluğu (karakter)")
        ax.yaxis.grid(True, color=IZGARA, lw=0.8, zorder=0)
        for k in ("top", "right"):
            ax.spines[k].set_visible(False)
    eksen[0].set_ylabel("ilan sayısı")
    fig.tight_layout()
    fig.savefig(CIKTI / "uzunluk_dagilimi.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    CIKTI.mkdir(parents=True, exist_ok=True)
    f1_grafigi("sonuclar_test.json", "Türkçe test kümesi (50 ilan)", "f1_test.png")
    ilk = "sonuclar_en_test_ilk.json" if (T / "sonuclar_en_test_ilk.json").exists() else "sonuclar_en_test.json"
    f1_grafigi(ilk, "İngilizce test kümesi (25 ilan) — dondurulmuş kurallar", "f1_en_test.png")
    uzunluk_grafigi()
    print("yazıldı:", *(p.name for p in sorted(CIKTI.glob("*.png"))))
