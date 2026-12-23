import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ortak import KOK, YONTEM_AD
from src.eval.degerlendir import ALAN_AD, ALANLAR

st.set_page_config(page_title="Değerlendirme", page_icon="📊", layout="wide")
st.title("📊 Alan Bazında Karşılaştırma")

kumeler = [k for k in ("test", "dev", "en_test") if (KOK / f"results/tablolar/sonuclar_{k}.json").exists()]
if not kumeler:
    st.warning("Henüz değerlendirme sonucu yok: `uv run python -m src.eval.degerlendir --kume test`")
    st.stop()
kume = st.radio("Küme", kumeler, horizontal=True,
                format_func=lambda k: {"test": "Türkçe test (50 ilan)", "dev": "Türkçe geliştirme (25 ilan)",
                                       "en_test": "İngilizce test (25 ilan)"}[k])
s = json.loads((KOK / f"results/tablolar/sonuclar_{kume}.json").read_text(encoding="utf-8"))
if kume == "dev":
    st.info("Geliştirme kümesi kuralların yazıldığı ve GLiNER ayarının yapıldığı kümedir; skorlar iyimserdir.")

ys = list(s["yontemler"])
fig = go.Figure()
for y in ys:
    f1 = [s["yontemler"][y][a]["F1"] for a in ALANLAR]
    ga = [s["yontemler"][y][a]["F1_GA"] for a in ALANLAR]
    fig.add_bar(name=YONTEM_AD[y], x=[ALAN_AD[a] for a in ALANLAR], y=f1,
                error_y=dict(type="data", symmetric=False, array=[g[1] - f for g, f in zip(ga, f1)],
                             arrayminus=[f - g[0] for g, f in zip(ga, f1)], thickness=1))
fig.update_layout(barmode="group", yaxis_title="F1 (%95 bootstrap GA)", yaxis_range=[0, 1.05], height=430,
                  legend=dict(orientation="h", y=1.12))
st.plotly_chart(fig, use_container_width=True)

satirlar = []
for a in ALANLAR:
    r = {"Alan": ALAN_AD[a], "Destek": s["yontemler"][ys[0]][a]["destek"]}
    for y in ys:
        m = s["yontemler"][y][a]
        r[YONTEM_AD[y]] = "—" if m["TP"] + m["FP"] == 0 else f"{m['P']:.2f} / {m['R']:.2f} / {m['F1']:.2f}"
    satirlar.append(r)
satirlar.append({"Alan": "Makro F1", "Destek": "", **{YONTEM_AD[y]: f"{s['yontemler'][y]['makro_F1']:.2f}" for y in ys}})
st.markdown("**P / R / F1** (— : yöntem bu alanda hiç çıktı üretmiyor)")
st.dataframe(pd.DataFrame(satirlar), hide_index=True, use_container_width=True)

if "fark_kural_vs" in s:
    st.subheader("Kural tabanlı sistemle fark (eşleştirilmiş bootstrap)")
    rows = []
    for y, d in s["fark_kural_vs"].items():
        for a in ALANLAR:
            rows.append({"Karşılaştırma": f"A − {YONTEM_AD[y]}", "Alan": ALAN_AD[a],
                         "F1 farkı": round(d[a]["fark"], 3), "p": round(d[a]["p"], 3),
                         "Anlamlı (p<0.05)": "✓" if d[a]["p"] < 0.05 and d[a]["fark"] != 0 else ""})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

hiz = KOK / "results/hiz.json"
if hiz.exists():
    st.subheader("Hız (ilan/sn, RTX 5070 Ti)")
    st.dataframe(pd.DataFrame([{"Yöntem": YONTEM_AD.get(k, k), "ilan/sn": v}
                               for k, v in json.loads(hiz.read_text(encoding="utf-8")).items()]), hide_index=True)
