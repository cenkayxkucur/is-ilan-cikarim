"""Arayüz sayfalarının ortak yardımcıları."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from src.db.veritabani import baglan  # noqa: E402
from src.eval.degerlendir import YONTEM_AD  # noqa: E402

# Açık ve koyu temada okunur olsun diye: ayırt edilebilir orta tonlar + sabit koyu yazı rengi (YAZI).
RENK = {"pozisyon": "#93c5fd", "sehir": "#86efac", "deneyim": "#fcd34d", "beceri": "#d8b4fe", "maas": "#fda4af",
        "pozisyon_ek": "#5eead4"}
YAZI = "#111827"
ALAN_ETIKET = {"pozisyon": "Pozisyon", "sehir": "Şehir", "deneyim": "Deneyim", "beceri": "Beceri", "maas": "Maaş",
               "pozisyon_ek": "Ek unvan"}
YONTEM_SECENEK = ["kural", "ner_gliner_baglam", "ner_gliner", "ner_bert", "hibrit"]


@st.cache_resource
def db():
    return baglan()


def yontem_sec(anahtar: str = "yontem", yatay: bool = False) -> str:
    return st.radio("Çıkarım yöntemi", YONTEM_SECENEK, format_func=lambda y: YONTEM_AD[y],
                    key=anahtar, horizontal=yatay)


def lejant() -> str:
    return " ".join(f"<span style='background:{r};color:{YAZI};padding:2px 6px;border-radius:4px;margin-right:4px'>"
                    f"{ALAN_ETIKET[a]}</span>" for a, r in RENK.items())


def vurgula(metin: str, bulgular: list[dict]) -> str:
    """Çıkarılan aralıkları renkli <mark> ile vurgular (çakışanlardan ilki kalır)."""
    parcalar, imlec = [], 0
    for b in sorted(bulgular, key=lambda x: (x["bas"], -x["son"])):
        if b["bas"] < imlec or b["bas"] >= b["son"]:
            continue
        deger = b["deger"]
        if isinstance(deger, str) and deger.startswith(("{", "[", '"')):
            try:
                deger = json.loads(deger)
            except ValueError:
                pass
        ipucu = f"{ALAN_ETIKET.get(b['alan'], b['alan'])}: {deger}" + (f" ({b['nitelik']})" if b.get("nitelik") else "")
        parcalar.append(html.escape(metin[imlec:b["bas"]]))
        parcalar.append(f"<mark title='{html.escape(str(ipucu))}' style='background:{RENK.get(b['alan'], '#e5e7eb')};"
                        f"color:{YAZI};padding:0 2px;border-radius:3px'>{html.escape(metin[b['bas']:b['son']])}"
                        f"<sup style='font-size:9px;color:#374151;font-weight:600'>{ALAN_ETIKET.get(b['alan'], '')[:3]}"
                        f"{'·T' if b.get('nitelik') == 'tercih' else ''}</sup></mark>")
        imlec = b["son"]
    parcalar.append(html.escape(metin[imlec:]))
    return ("<div style='line-height:1.75;font-size:15px;white-space:pre-wrap'>" + "".join(parcalar) + "</div>")


def meslek_metni(gruplar) -> str:
    """{aile: kaynak} ya da 'a,b' -> 'Yazılım Geliştirme (sözlük), ...'."""
    from src.normalize.meslek import grup_adi
    if not gruplar:
        return ""
    if isinstance(gruplar, str):
        return ", ".join(grup_adi(g) for g in gruplar.split(","))
    return ", ".join(f"{grup_adi(g)} ({k.split(':')[0]})" for g, k in gruplar.items())


def ozet_karti(o: dict) -> None:
    m = o.get("maas")
    if m:
        maas = "Asgari ücret" if m["min"] == "ASGARI" else (
            f"{m['min']:,.0f}" + (f" – {m['max']:,.0f}" if m["max"] != m["min"] else "") +
            f" {m['para']}" + (f" ({m['tip']})" if m.get("tip") else "")).replace(",", ".")
    else:
        maas = "—"
    satirlar = [
        ("💼 Pozisyon", o.get("pozisyon") or "—"),
        ("🧩 Ek unvanlar", ", ".join(o.get("ek_pozisyonlar") or []) or "—"),
        ("🗂 Meslek grubu", meslek_metni(o.get("meslek_gruplari")) or "—"),
        ("📍 Şehir", ", ".join(o.get("sehir") or []) or "—"),
        ("🧭 Deneyim (istenen)", f"{o['deneyim_istenen']:g} yıl" if o.get("deneyim_istenen") is not None else "—"),
        ("⭐ Deneyim (tercih)", f"{o['deneyim_tercih']:g} yıl" if o.get("deneyim_tercih") is not None else "—"),
        ("💰 Maaş", maas),
    ]
    st.markdown("<table style='width:100%;font-size:14px'>" + "".join(
        f"<tr><td style='opacity:0.75;padding:2px 6px;white-space:nowrap'>{html.escape(k)}</td>"
        f"<td style='padding:2px 6px'><b>{html.escape(str(v))}</b></td></tr>" for k, v in satirlar) + "</table>",
        unsafe_allow_html=True)
    if o.get("beceriler"):
        st.markdown(" ".join(f"<span style='background:{RENK['beceri']};color:{YAZI};padding:3px 8px;border-radius:12px;"
                             f"margin:2px;display:inline-block'>{html.escape(b)}</span>" for b in o["beceriler"]),
                    unsafe_allow_html=True)
