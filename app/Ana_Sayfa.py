"""Türkçe İş İlanlarından Bilgi Çıkarımı — arama arayüzü.

    uv run streamlit run app/Ana_Sayfa.py
"""
import json

import streamlit as st

from ortak import KOK, YONTEM_AD, db, meslek_metni, yontem_sec  # noqa: F401  (KOK sys.path ayarlar)
from src.normalize.meslek import grup_adi, gruplar, meslek_gruplari
from src.common.metin import sozluk
from src.db.veritabani import ara, ara_filtre
from src.sorgu import sorgu_coz
from src.normalize.egitim import SEVIYELER
from src.normalize.site import maas_metni, yer_metni

st.set_page_config(page_title="İş İlanı Arama", page_icon="🔎", layout="wide")
con = db()

# Günlük aktiflik denetimi: 24 saat dolduysa arka planda başlar (src/canli/denetle.py)
from src.canli.denetle import arka_planda_baslat, son_denetim  # noqa: E402
from src.canli.kaynaklar import ayarlar as kaynak_ayarlari, etkin_kaynaklar  # noqa: E402
if "denetim_baslatildi" not in st.session_state:
    st.session_state.denetim_baslatildi = arka_planda_baslat()

st.title("🔎 İş İlanlarında Yapılandırılmış Arama")
_n = dict(con.execute("SELECT kume = 'canli', COUNT(*) FROM ilan GROUP BY 1").fetchall())
_d = dict(con.execute("SELECT dil, COUNT(*) FROM ilan GROUP BY dil").fetchall())
st.caption(f"Serbest metin ilanlardan otomatik çıkarılan alanlarla arama · sabit derlem {_n.get(0, 0)} ilan "
           f"(isbul.net, Arbeitnow, Remotive) + canlı kaynaklardan eklenen {_n.get(1, 0)} güncel ilan · "
           f"{_d.get('tr', 0)} Türkçe / {_d.get('en', 0)} İngilizce · "
           "Sorgu kutusu, projenin kendi kural tabanlı çıkarıcısıyla çözülür.")

ornekler = ["İstanbul'da en az 2 yıl Python isteyen ilanlar",
            "Ankara veya İzmir'de Excel bilen, en fazla 2 yıl deneyim isteyen muhasebe ilanları",
            "C sınıfı ehliyet ve SRC isteyen, İstanbul hariç şoför ilanları",
            "remote Python or Go backend jobs with at least 3 years of experience",
            "uzaktan olmayan, garson veya aşçı ilanlarından maaşı yazanlar"]
sorgu = st.text_input("Ne arıyorsunuz?", placeholder=ornekler[0], key="sorgu")
st.caption("Örnekler: " + " · ".join(f"*{o}*" for o in ornekler))
f = sorgu_coz(sorgu) if sorgu.strip() else {}
sorgu_modu = bool(sorgu.strip())

tum_sehir = sorted(set(sozluk("iller")["iller"]) |
                   {r[0] for r in con.execute("SELECT DISTINCT sehir FROM ozet_sehir")})
tum_beceri = [r[0] for r in con.execute("SELECT DISTINCT beceri FROM ozet_beceri ORDER BY beceri")]

with st.sidebar:
    yontem = yontem_sec()
    diller = {"": "Tümü", "tr": "Türkçe", "en": "İngilizce"}
    dil = st.radio("İlan dili", list(diller), format_func=diller.get, horizontal=True, key="dil")
    benzer = st.toggle("Benzer pozisyonları da göster (meslek grubu)", True, key="bz",
                       help="'backend dev' araması yazılım geliştirme ailesindeki tüm ilanları da getirir "
                            "(fullstack, Java geliştirici, yazılım mühendisi...).")
    st.markdown("---")
    st.subheader("İlan kartı filtreleri")
    st.caption("Kaynağın kart bilgilerinden; sorgu cümlesiyle birlikte de çalışır. Bir seçim yapılınca o bilgiyi vermeyen ilanlar gelmez.")
    kart = {}
    for _kol, _ad in (("egitim", "Eğitim seviyesi"), ("calisma", "Çalışma şekli"), ("tecrube", "Tecrübe"), ("sektor", "Sektör")):
        _v = [r[0] for r in con.execute(f"SELECT {_kol} FROM site_bilgi WHERE {_kol} IS NOT NULL GROUP BY 1 ORDER BY COUNT(*) DESC, 1")]
        if _kol == "egitim":
            _v.sort(key=lambda e: SEVIYELER.index(e) if e in SEVIYELER else 99)
        kart[_kol] = st.multiselect(_ad, _v, key=f"kart_{_kol}")
    st.markdown("---")
    st.subheader("Elle filtre")
    if sorgu_modu:
        st.caption("Sorgu cümlesi yazıldığında filtreler cümleden çözülür (ve/veya, hariç, aralık). "
                   "Elle filtre için sorgu kutusunu boşaltın.")
    sehirler = st.multiselect("Şehir", tum_sehir, default=[s for s in f.get("sehirler", []) if s in tum_sehir],
                              key=f"seh_{sorgu}", disabled=sorgu_modu)
    beceriler = st.multiselect("Beceri", sorted(set(tum_beceri) | set(f.get("beceriler", []))),
                               default=f.get("beceriler", []), key=f"bec_{sorgu}",
                               disabled=sorgu_modu)
    hepsi = st.toggle("Becerilerin hepsi (VE)", True, key=f"ve_{sorgu}", disabled=sorgu_modu)
    den_aktif = st.checkbox("Deneyim filtresi", "deneyim" in f, key=f"da_{sorgu}", disabled=sorgu_modu)
    deneyim = st.slider("Deneyim (yıl)", 0.0, 15.0, float(f.get("deneyim", 2)), 0.5,
                        key=f"d_{sorgu}", disabled=not den_aktif)
    modlar = {"en_az_isteyen": "En az X yıl isteyen ilanlar", "bana_uygun": "X yıllık deneyime uygun ilanlar"}
    mod = st.radio("Deneyim anlamı", list(modlar), format_func=modlar.get,
                   index=list(modlar).index(f.get("deneyim_modu", "en_az_isteyen")), key=f"m_{sorgu}",
                   disabled=not den_aktif)
    maas_min = st.number_input("En düşük maaş (ilanın para biriminde)", 0, 500000, int(min(f.get("maas_min", 0), 500000)), 5000,
                               key=f"mm_{sorgu}", disabled=sorgu_modu)
    pozisyon = st.text_input("Pozisyon", f.get("pozisyon", ""), key=f"p_{sorgu}", disabled=sorgu_modu)
    if pozisyon and benzer and not sorgu_modu:
        _a = meslek_gruplari(pozisyon)
        st.caption("Genişletilen aile(ler): " + (meslek_metni(_a) or "bulunamadı → yalnız metin eşleşmesi"))
    meslekler = st.multiselect("Meslek grubu", list(gruplar()), format_func=grup_adi, key=f"mg_{sorgu}",
                               disabled=sorgu_modu)
    st.markdown("---")
    st.subheader("Güncel ilanlar")
    canli = st.toggle("Aramada canlı kaynaklardan da getir", True, key="canli",
                      help="Sorgu değişince seçili kaynakların API'lerinden güncel ilanlar çekilir, çıkarımdan "
                           "geçirilir ve sonuçlara eklenir (🟢 canlı).")
    kaynak_sec = st.multiselect("Kaynaklar", etkin_kaynaklar(), default=etkin_kaynaklar(), key="kaynaklar",
                                format_func=lambda k: kaynak_ayarlari()[k]["ad"])
    pasif = st.toggle("Kapanmış (pasif) ilanları da göster", False, key="pasif")
    _s = son_denetim(con)
    st.caption(f"Son aktiflik denetimi: {_s.astimezone().strftime('%d.%m.%Y %H:%M') if _s else 'henüz yapılmadı'}"
               + (" · şu an arka planda çalışıyor" if st.session_state.denetim_baslatildi and not _s else ""))

if sorgu_modu:
    st.markdown("**Sorgunun yorumu:** " + (" · ".join(f"`{x}`" for x in f.get("aciklama", [])) or
                                          "*yapılandırılmış koşul bulunamadı → tam metin araması*"))

# ---- canlı getirme: sorgu değiştiğinde bir kez (aynı sorgu tekrar kaynaklara gitmez; kaynaklar da önbellekli)
from src.canli.depo import canli_ara, canli_ara_filtre, canli_sorgular  # noqa: E402
if sorgu_modu:
    _ciftler = canli_sorgular(f) or ([(sorgu.strip(), None)] if not f.get("aciklama") else [])
else:
    _q = pozisyon or " ".join(beceriler[:2]) or None
    _ciftler = [(_q, (sehirler or [None])[0])] if _q else []
_anahtar = (tuple(_ciftler), tuple(kaynak_sec))
if canli and _ciftler and kaynak_sec and st.session_state.get("son_canli") != _anahtar:
    with st.spinner("Güncel ilanlar getiriliyor: " + "; ".join(a + (f" @ {s_}" if s_ else "") for a, s_ in _ciftler) +
                    " (yeni ilanlar çıkarımdan geçiriliyor)..."):
        if sorgu_modu and f.get("aciklama"):
            st.session_state.canli_rapor = canli_ara_filtre(f, kaynak_sec, limit=10, con=con)
        else:
            st.session_state.canli_rapor = canli_ara(_ciftler[0][0], _ciftler[0][1], kaynak_sec, limit=10, con=con)
    st.session_state.son_canli = _anahtar
if canli and st.session_state.get("canli_rapor") and st.session_state.get("son_canli") == _anahtar:
    r_ = st.session_state.canli_rapor
    st.info(f"🟢 Canlı: kaynaklardan {r_['getirilen']} güncel ilan getirildi, {r_['eklenen']} yeni ilan eklendi · " +
            " · ".join(f"{kaynak_ayarlari()[k]['ad']}: {v}" for k, v in r_["kaynak_raporu"].items()))

if sorgu_modu and f.get("aciklama"):
    sonuc = ara_filtre(con, yontem, f, benzer, pasif, dil or None, kart)
elif sorgu_modu:   # koşul çıkmadıysa tam metin araması
    import regex as _re
    _fts = " OR ".join(f'"{w}"' for w in _re.findall(r"\p{L}[\p{L}\d+#.]*", sorgu)) or None
    sonuc = ara(con, yontem, metin=_fts, dil=dil or None, pasif_goster=pasif, kart=kart)
else:
    sonuc = ara(con, yontem, sehirler, beceriler, hepsi, deneyim if den_aktif else None, mod,
                maas_min or None, None, pozisyon or None, dil or None, benzer, meslekler or None, pasif, kart)
st.subheader(f"{len(sonuc)} ilan bulundu · {YONTEM_AD[yontem]}")

for r in sonuc[:60]:
    with st.container(border=True):
        c1, c2 = st.columns([4, 1])
        bayrak = "🇬🇧" if r["dil"] == "en" else "🇹🇷"
        if r["aktif"] == 0:
            rozet = f"<span style='color:#ef4444'>⛔ kapanmış · {r['durum_aciklama'] or ''}</span>"
        elif r["son_kontrol"]:
            rozet = f"<span style='color:#22c55e'>✅ yayında · kontrol {r['son_kontrol'][:10]}</span>"
        else:
            rozet = "<span style='opacity:0.7'>⏳ henüz denetlenmedi</span>"
        canli_rozet = "🟢 <b>canlı</b> · " if r["kume"] == "canli" else ""
        c1.markdown(f"{bayrak} {canli_rozet}**{r['baslik']}**  \n"
                    f"<span style='opacity:0.8'>🏢 {r['sirket'] or '—'} · kaynak: {r['kaynak']} · {rozet}</span>  \n"
                    f"🔗 <a href='{r['url']}' target='_blank' style='word-break:break-all'>{r['url']}</a>",
                    unsafe_allow_html=True)
        if c2.button("Detay →", key=f"det_{r['id']}"):
            st.session_state["secili_ilan"] = r["id"]
            st.switch_page("pages/1_İlan_Detayı.py")
        bilgi = []
        if yer_metni(r):
            bilgi.append(f"📍 {yer_metni(r)}")
        if r["deneyim_istenen"] is not None:
            bilgi.append(f"🧭 en az {r['deneyim_istenen']:g} yıl")
        if r["deneyim_tercih"] is not None:
            bilgi.append(f"⭐ tercihen {r['deneyim_tercih']:g} yıl")
        if maas_metni(r):
            bilgi.append(f"💰 {maas_metni(r)}")
        if "kart_calisma" in r.keys() and r["kart_calisma"]:
            bilgi.append(f"🕘 {r['kart_calisma']}")
        if "kart_egitim" in r.keys() and r["kart_egitim"]:
            bilgi.append(f"🎓 {r['kart_egitim']}")
        if "kart_sektor" in r.keys() and r["kart_sektor"]:
            bilgi.append(f"🏭 {r['kart_sektor']}")
        if r["deneyim_istenen"] is None and "kart_tecrube" in r.keys() and r["kart_tecrube"]:
            bilgi.append(f"🧭 {r['kart_tecrube']} (ilan kartı)")
        if r["pozisyon"]:
            bilgi.append(f"💼 {r['pozisyon']}")
        if r["meslek_list"]:
            bilgi.append(f"🗂 {meslek_metni(r['meslek_list'])}")
        st.markdown(" · ".join(bilgi) or "—")
        if r["beceri_list"]:
            st.caption("🛠 " + r["beceri_list"])
if len(sonuc) > 60:
    st.info(f"İlk 60 sonuç gösteriliyor ({len(sonuc)} toplam).")
