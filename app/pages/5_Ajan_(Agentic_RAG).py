"""Agentic RAG: yerel LLM, bilgi çıkarımı veritabanı üzerinde araç çağırarak soruları yanıtlar."""
import streamlit as st

import ortak  # noqa: F401  (sys.path)
from src.rag.ajan import MODEL, YONTEM, calistir

st.set_page_config(page_title="Ajan (Agentic RAG)", page_icon="🤖", layout="wide")
st.title("🤖 İlan Asistanı: Agentic RAG")
st.caption(f"Yerel model: `{MODEL}` · Getirme: çıkarılmış alanlar ({YONTEM}) + SQLite FTS5 · "
           "Model hangi aracı hangi filtreyle çağıracağına kendisi karar verir; yanıttaki her ilan kimliği "
           "araç sonuçlarıyla doğrulanır.")

ORNEKLER = ["İstanbul'da Excel bilen muhasebe ilanları hangileri?",
            "Ankara'daki ilanlarda en çok hangi beceriler isteniyor?",
            "SRC belgesi isteyen şoför ilanlarının maaşlarını karşılaştır.",
            "Remote jobs that require Python and at least 3 years of experience?",
            "2 yıllık deneyimi olan biri için uygun, maaşı yazan ilanlar var mı?"]


@st.cache_resource(show_spinner="Yerel LLM yükleniyor (ilk seferde ~30 sn, ~8 GB VRAM)...")
def yukle():
    from src.rag.ajan import _model
    _model()
    return True


if "sohbet" not in st.session_state:
    st.session_state.sohbet = []

c = st.columns(len(ORNEKLER))
for k, o in zip(c, ORNEKLER):
    if k.button(o, use_container_width=True):
        st.session_state.bekleyen = o

for m in st.session_state.sohbet:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

soru = st.chat_input("Sorunuzu yazın…") or st.session_state.pop("bekleyen", None)
if soru:
    yukle()
    with st.chat_message("user"):
        st.markdown(soru)
    gecmis = [{"role": m["role"], "content": m["content"]} for m in st.session_state.sohbet[-4:]]
    with st.chat_message("assistant"):
        iz = st.status("Ajan çalışıyor…", expanded=True)
        son = None
        for tur, icerik in calistir(soru, gecmis):
            if tur == "arac":
                iz.markdown(f"🔧 **{icerik['ad']}** `{icerik['arguman']}`")
            elif tur == "sonuc":
                with iz.expander("araç sonucu", expanded=False):
                    st.json(icerik)
            else:
                son = icerik
        iz.update(label="Ajan tamamlandı", state="complete", expanded=False)
        st.markdown(son["metin"])
        if son["kaynaklar"]:
            st.caption("✅ Doğrulanan kaynaklar: " + ", ".join(son["kaynaklar"]))
        if son.get("aracsiz"):
            st.warning("⚠️ Bu yanıt veritabanına bakılmadan yazıldı; ilan bilgisi olarak kullanmayın.")
        if son["uydurma"]:
            st.warning("⚠️ Araç sonuçlarında olmayan kimlik(ler): " + ", ".join(son["uydurma"]))
    st.session_state.sohbet += [{"role": "user", "content": soru}, {"role": "assistant", "content": son["metin"]}]
