import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ortak import KOK

st.set_page_config(page_title="Şablon Deneyi", page_icon="📈", layout="wide")
st.title("📈 Üretken şablon ↔ güvenilir şablon")
st.markdown("> *Derste: \"Üretken şablon ile güvenilir şablon birbiriyle çelişir.\"* "
            "Her basamak bir öncekine kısıt ekler (öncül/devam şablonu uzar). Basamaklar tek başına, "
            "istisna kuralları kapalı çalıştırılır.")

kumeler = [k for k in ("test", "dev") if (KOK / f"results/tablolar/sablon_deneyi_{k}.json").exists()]
if not kumeler:
    st.warning("`uv run python -m src.eval.sablon_deneyi --kume test` çalıştırın.")
    st.stop()
kume = st.radio("Küme", kumeler, horizontal=True)
s = json.loads((KOK / f"results/tablolar/sablon_deneyi_{kume}.json").read_text(encoding="utf-8"))

for alan, satirlar in s.items():
    st.header("Deneyim" if alan == "deneyim" else "Şehir")
    mer = [r for r in satirlar if not r.get("kaskad")]
    kas = [r for r in satirlar if r.get("kaskad")]
    fig = go.Figure()
    x = [r["seviye"] for r in mer]
    fig.add_bar(x=x, y=[r["kapsama_orani"] for r in mer], name="Kapsanan ilan oranı (üretkenlik)",
                marker_color="rgba(17,24,39,0.12)", yaxis="y2")
    for k, renk, ad in (("P", "#2563eb", "Precision"), ("R", "#dc2626", "Recall"), ("F1", "#6b7280", "F1")):
        fig.add_scatter(x=x, y=[r[k] for r in mer], name=ad, mode="lines+markers", line=dict(color=renk))
    for r, renk in zip(kas, ("#16a34a", "#ca8a04")):
        fig.add_hline(y=r["F1"], line_dash="dot", line_color=renk, annotation_text=f"{r['seviye']} F1={r['F1']:.2f}")
    fig.update_layout(yaxis=dict(range=[0, 1.05], title="Skor"),
                      yaxis2=dict(range=[0, 1.05], overlaying="y", side="right", showgrid=False),
                      height=380, legend=dict(orientation="h", y=1.15))
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(pd.DataFrame([{"Basamak": r["seviye"], "Kısıt": r["aciklama"],
                                "Eşleşme (200 ilan)": r.get("eslesme", "—"),
                                "Kapsama": f"%{100 * r['kapsama_orani']:.0f}" if "kapsama_orani" in r else "—",
                                "P": round(r["P"], 2), "R": round(r["R"], 2), "F1": round(r["F1"], 2)}
                               for r in satirlar]), hide_index=True, use_container_width=True)
    sec = st.selectbox("Yanlış pozitif örnekleri göster", [r["seviye"] for r in mer], key=f"fp_{alan}")
    for o in next(r for r in mer if r["seviye"] == sec)["ornek_fp"]:
        st.markdown(f"- …{o}…")
