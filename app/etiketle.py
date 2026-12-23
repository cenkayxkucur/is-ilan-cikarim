"""Altın etiket aracı. Çalıştırma:
    uv run streamlit run app/etiketle.py            # test kümesi
    uv run streamlit run app/etiketle.py -- dev     # geliştirme kümesi (geliştirme havuzundan 25 ilan)

Sistem çıktısı ve sitenin yapılandırılmış alanları bilerek GÖSTERİLMEZ (bağımsız etiket).
Kayıt: data/gold/<küme>.jsonl  (her kaydetmede tüm dosya yeniden yazılır)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.common.metin import sozluk  # noqa: E402
from src.normalize.normal import beceri_kumesi  # noqa: E402

ILANLAR = KOK / "data" / "interim" / "ilanlar.jsonl"
KUME = "dev" if "dev" in sys.argv[1:] else "test"
ALTIN = KOK / "data" / "gold" / f"{KUME}.jsonl"
DEV_SAYISI = 25

st.set_page_config(page_title="Etiketleme", layout="wide")


def _etiketleme():
    """Tek sayfalık menü: app/pages altındaki genel uygulama sayfaları (sistem çıktıları) burada görünmesin."""


st.navigation([st.Page(_etiketleme, title="Geliştirme etiketleme" if KUME == "dev" else "Test etiketleme")], position="hidden")


@st.cache_data
def ilanlari_yukle(kume: str, etiketli: frozenset):
    """dev: etiketlenmiş ilanlar + havuzun başından DEV_SAYISI'na tamamlanan ilanlar (etiketledikçe küme değişmez)."""
    hepsi = [d for d in map(json.loads, filter(str.strip, ILANLAR.read_text(encoding="utf-8").split("\n")))
             if d["kume"] == ("gelistirme" if kume == "dev" else kume)]
    if kume != "dev":
        return hepsi
    kalan = [d["id"] for d in hepsi if d["id"] not in etiketli]
    secilen = etiketli | set(kalan[:max(0, DEV_SAYISI - len(etiketli))])
    return [d for d in hepsi if d["id"] in secilen]


def altin_yukle() -> dict:
    if not ALTIN.exists():
        return {}
    return {d["id"]: d for d in map(json.loads, ALTIN.read_text(encoding="utf-8").rstrip("\n").split("\n")) if d}


def altin_yaz(veri: dict):
    ALTIN.parent.mkdir(parents=True, exist_ok=True)
    with ALTIN.open("w", encoding="utf-8") as f:
        for d in veri.values():
            f.write(json.dumps(d, ensure_ascii=False) + "\n")


def sayi(s: str):
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        st.warning(f"Sayı değil: {s!r} (boş bırakıldı)")
        return None


if not ILANLAR.exists():
    st.info("Test ilanlarının metni depoda yoktur (kaynakların kullanım koşulları). Önce ilan toplayın: docs/KURULUM.md, 4. bölüm.")
    st.stop()
altin = altin_yukle()
ilanlar = ilanlari_yukle(KUME, frozenset(altin))
iller = ["UZAKTAN"] + sorted(sozluk("iller")["iller"])

if "i" not in st.session_state:
    bos = [k for k, il in enumerate(ilanlar) if il["id"] not in altin]
    st.session_state.i = bos[0] if bos else 0

with st.sidebar:
    st.header("İlerleme")
    st.progress(len(altin) / len(ilanlar), text=f"{len(altin)} / {len(ilanlar)} etiketli")
    secim = st.selectbox("İlan", range(len(ilanlar)), index=st.session_state.i,
                         format_func=lambda k: f"{k + 1:02d}. {'✅' if ilanlar[k]['id'] in altin else '⬜'} "
                                               f"{ilanlar[k]['baslik'][:35]}")
    st.session_state.i = secim
    duzenle = st.toggle("Düzenlemeye izin ver", len(altin) < len(ilanlar),
                        help="Bütün ilanlar etiketlenince kendiliğinden kapanır; kapalıyken Kaydet çalışmaz.")
    st.markdown("---")
    st.markdown((KOK / "docs" / "etiketleme_kilavuzu.md").read_text(encoding="utf-8"))

ilan = ilanlar[st.session_state.i]
eski = altin.get(ilan["id"], {})
eski_maas = eski.get("maas") or {}

sol, sag = st.columns([3, 2])
with sol:
    st.subheader(f"{st.session_state.i + 1}. {ilan['baslik']}")
    st.caption(ilan["id"])
    baslik, _, govde = ilan["metin"].partition("\n\n")
    st.markdown(f"**{baslik}**")
    with st.container(height=600, border=True):
        guvenli = govde.replace("$", "\\$").replace("*", "\\*").replace("#", "\\#")
        guvenli = guvenli.replace(" • ", "\n\n• ").replace("\n", "  \n")
        st.markdown(guvenli)

with sag:
    with st.form(key=f"f_{ilan['id']}"):
        pozisyon = st.text_input("Pozisyon", eski.get("pozisyon") or "")
        sehir = st.multiselect("Şehir (metinde geçen iş yeri)", iller, default=eski.get("sehir", []))
        c1, c2 = st.columns(2)
        d_ist = c1.text_input("Deneyim — istenen (yıl)", "" if eski.get("deneyim_istenen") is None
                              else str(eski["deneyim_istenen"]))
        d_ter = c2.text_input("Deneyim — tercih (yıl)", "" if eski.get("deneyim_tercih") is None
                              else str(eski["deneyim_tercih"]))
        beceri_ham = st.text_area("Beceriler (virgülle)", eski.get("beceriler_ham", ""), height=100)
        st.markdown("**Maaş**")
        asgari = st.checkbox("Asgari ücret", eski_maas.get("min") == "ASGARI")
        m1, m2 = st.columns(2)
        mmin = m1.text_input("Min", "" if eski_maas.get("min") in (None, "ASGARI") else str(eski_maas["min"]))
        mmax = m2.text_input("Max", "" if eski_maas.get("max") in (None, "ASGARI") else str(eski_maas["max"]))
        m3, m4 = st.columns(2)
        paralar = ["TRY", "USD", "EUR"]
        tipler = ["belirsiz", "net", "brüt"]
        para = m3.selectbox("Para", paralar, index=paralar.index(eski_maas.get("para") or "TRY"))
        tip = m4.selectbox("Tip", tipler, index=tipler.index(eski_maas.get("tip") or "belirsiz"))
        notlar = st.text_input("Not (kararsız kalınan durum)", eski.get("not", ""))
        kaydet = st.form_submit_button("💾 Kaydet ve sonraki", type="primary", use_container_width=True,
                                       disabled=not duzenle)
        if not duzenle:
            st.caption("🔒 Yalnız gösterim: etiketler donduruldu.")

    if beceri_ham.strip():
        st.caption("Beceriler şöyle normalize edilecek: " + ", ".join(
            sorted({b for p in beceri_ham.split(",") if p.strip() for b in beceri_kumesi(p.strip())})))

    if kaydet and duzenle:
        if asgari:
            maas = {"min": "ASGARI", "max": "ASGARI", "para": "TRY", "tip": "net"}
        elif sayi(mmin) is not None or sayi(mmax) is not None:
            lo = sayi(mmin) if sayi(mmin) is not None else sayi(mmax)
            hi = sayi(mmax) if sayi(mmax) is not None else lo
            maas = {"min": lo, "max": hi, "para": para, "tip": None if tip == "belirsiz" else tip}
        else:
            maas = None
        parcalar = [p.strip() for p in beceri_ham.split(",") if p.strip()]
        altin[ilan["id"]] = {
            "id": ilan["id"], "pozisyon": pozisyon.strip() or None, "sehir": sehir,
            "deneyim_istenen": sayi(d_ist), "deneyim_tercih": sayi(d_ter),
            "beceriler_ham": beceri_ham.strip(),
            "beceriler": sorted({b for p in parcalar for b in beceri_kumesi(p)}),
            "maas": maas, "not": notlar.strip(),
        }
        altin_yaz(altin)
        st.session_state.i = min(st.session_state.i + 1, len(ilanlar) - 1)
        st.rerun()
