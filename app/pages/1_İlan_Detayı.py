import json

import streamlit as st

from ortak import YONTEM_AD, YONTEM_SECENEK, db, lejant, ozet_karti, vurgula
from src.normalize.site import site_bilgisi

st.set_page_config(page_title="İlan Detayı", page_icon="📄", layout="wide")
con = db()

ilanlar = con.execute("SELECT id, baslik, kume, dil FROM ilan ORDER BY (kume='canli') DESC, dil DESC, id").fetchall()
if not ilanlar:
    st.info("Veritabanında henüz ilan yok. Ana Sayfa'da bir arama yapın; canlı kaynaklardan gelen ilanlar burada açılır.")
    st.stop()
idler = [r["id"] for r in ilanlar]
etiket = {r["id"]: ("🇬🇧 " if r["dil"] == "en" else "🇹🇷 ") + f"{r['baslik'][:60]} · {r['id']}" +
          (" · TEST" if r["kume"] in ("test", "en_test") else "") + (" · 🟢 canlı" if r["kume"] == "canli" else "")
          for r in ilanlar}
secili = st.session_state.get("secili_ilan", idler[0])
ilan_id = st.selectbox("İlan", idler, index=idler.index(secili) if secili in idler else 0, format_func=etiket.get)
st.session_state["secili_ilan"] = ilan_id
il = con.execute("SELECT * FROM ilan WHERE id=?", (ilan_id,)).fetchone()

st.title(il["baslik"])
_d = con.execute("SELECT aktif, aciklama, son_kontrol FROM ilan_durum WHERE id=?", (ilan_id,)).fetchone()
_durum = ("⏳ henüz denetlenmedi" if not _d or _d["son_kontrol"] is None else
          (f"✅ yayında (kontrol: {_d['son_kontrol'][:16]})" if _d["aktif"] else
           f"⛔ kapanmış — {_d['aciklama']} (kontrol: {_d['son_kontrol'][:16]})"))
st.markdown(f"🏢 **{il['sirket'] or '—'}** · kaynak: **{il['kaynak']}** · küme: `{il['kume']}` · {_durum}  \n"
            f"🔗 İlanın tam bağlantısı: [{il['url']}]({il['url']})")
_kart = site_bilgisi(json.loads(il["site_alanlari"] or "{}"), il["dil"])
_kp = []
if _kart["sehirler"]:
    _kp.append("📍 " + ", ".join(_kart["sehirler"]) + (f" / {_kart['ilce']}" if _kart["ilce"] else ""))
if _kart["uzaktan"] is not None:
    _kp.append("🏠 uzaktan" if _kart["uzaktan"] else "🏢 iş yerinde")
if _kart["maas"]:
    _m = _kart["maas"]
    _tip = {"aylik": "aylık", "yillik": "yıllık"}.get(_m.get("tip") or "", _m.get("tip") or "")
    _kp.append(f"💰 {_m['min']:,.0f}–{_m['max']:,.0f} {_m['para'] or ''} {_tip}".replace(",", "."))
if _kart["calisma"]:
    _kp.append(f"🕘 {_kart['calisma']}")
for _s, _k in (("🎓", "egitim"), ("🧭 tecrübe:", "tecrube"), ("🏭", "sektor"), ("👥 alınacak kişi:", "kontenjan"),
               ("📅 yayın bitişi:", "bitis")):
    if _kart[_k]:
        _kp.append(f"{_s} {_kart[_k]}")
if _kp:
    st.markdown("**İlan kartı (kaynağın yapılandırılmış alanları):** " + " · ".join(_kp))
    st.caption("Kart alanları değerlendirmede kullanılmaz (ölçülen: metinden çıkarım); arama ve sonuç kartlarında "
               "iş yeri için kart şehri, maaş için metin yoksa kart maaşı kullanılır.")
st.markdown("Vurgu renkleri: " + lejant() + " · `·T` = tercih edilen", unsafe_allow_html=True)


def bulgular(yontem):
    return [dict(r) for r in con.execute("SELECT * FROM cikarim WHERE ilan_id=? AND yontem=?", (ilan_id, yontem))]


def ozet(yontem):
    from src.common.ozet import ozetle
    b = bulgular(yontem)
    for x in b:
        x["deger"] = json.loads(x["deger"])
    return ozetle(b), b


c1, c2 = st.columns(2)
for kol, varsayilan, k in ((c1, "kural", "sol"), (c2, "ner_gliner_baglam", "sag")):
    with kol:
        y = st.selectbox("Yöntem", YONTEM_SECENEK, index=YONTEM_SECENEK.index(varsayilan),
                         format_func=YONTEM_AD.get, key=k)
        o, b = ozet(y)
        with st.container(border=True):
            st.markdown("**İş Özeti**")
            ozet_karti(o)
        with st.container(border=True, height=520):
            st.markdown(vurgula(il["metin"], b), unsafe_allow_html=True)

gold = None
_gold_ad = {"test": "test", "en_test": "en_test"}.get(il["kume"], "dev")
yol = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "gold" / f"{_gold_ad}.jsonl"
if yol.exists():
    for d in map(json.loads, yol.read_text(encoding="utf-8").rstrip("\n").split("\n")):
        if d["id"] == ilan_id:
            gold = d
if gold:
    with st.expander("🏅 Altın etiket (elle)"):
        st.json({k: gold[k] for k in ("pozisyon", "sehir", "deneyim_istenen", "deneyim_tercih", "beceriler", "maas")})
with st.expander("Sitenin ham yapılandırılmış alanları (çıkarım yöntemleri bunları görmez)"):
    st.json(json.loads(il["site_alanlari"]))
