import streamlit as st

from ortak import lejant, ozet_karti, vurgula
from src.common.ozet import ozetle

st.set_page_config(page_title="Canlı Çıkarım", page_icon="🧪", layout="wide")
st.title("🧪 Canlı Çıkarım: yeni bir ilan yapıştırın")

ORNEK = ("Python Geliştirici\n\nİstanbul'daki ekibimize en az 2 yıl Python deneyimli yazılımcı arıyoruz. "
         "Django ve PostgreSQL bilgisi gereklidir. Alanında 5 yıl deneyim tercih edilir, 2 yıl yeterlidir. "
         "İngilizce bilen, tercihen Docker kullanmış. Net maaş 60.000 - 75.000 TL. "
         "Firmamız sektörde 20 yıllık tecrübesiyle hizmet vermektedir.")
ORNEK_EN = ("Senior Backend Engineer (m/f/d)\n\nJoin our team in Berlin. Requirements:\n"
            "- 5+ years of experience with Python and PostgreSQL\n- Fluent English\n"
            "Nice to have\n- 2 years of experience with Kubernetes\n"
            "We were founded 15 years ago and have offices in London, Paris and Madrid.\n"
            "Compensation: €70K – €85K")
dil = st.radio("Dil", ["tr", "en"], horizontal=True, format_func={"tr": "Türkçe", "en": "İngilizce"}.get)
metin = st.text_area("İlan metni (ilk satır başlık)", ORNEK if dil == "tr" else ORNEK_EN, height=180, key=f"m_{dil}")


@st.cache_resource(show_spinner="NER modelleri yükleniyor (ilk seferde ~20 sn)...")
def modeller():
    from src.ner import modeller as m
    for yukle in (lambda: m._hf(m.B1_LOC), lambda: m._hf(m.B1_MONEY), m._gliner):
        yukle()
    return m


if st.button("Çıkar", type="primary"):
    from src.rules.kurallar import cikar
    from src.rules.kurallar_en import cikar as cikar_en
    m = modeller()
    sonuclar = {"A · Kural": cikar_en(metin) if dil == "en" else cikar(metin),
                "B2+ · GLiNER+bağlam": m.b2_cikar(metin, baglam=True, dil=dil),
                "B1 · BERTurk-NER": m.b1_cikar(metin, dil=dil)}
    st.markdown("Vurgu renkleri: " + lejant() + " · `·T` = tercih edilen", unsafe_allow_html=True)
    for kol, (ad, b) in zip(st.columns(3), sonuclar.items()):
        with kol:
            st.subheader(ad)
            with st.container(border=True):
                ozet_karti(ozetle(b))
            with st.container(border=True):
                st.markdown(vurgula(metin, b), unsafe_allow_html=True)
