"""Bulgulardan ilan başına tek 'İş Özeti' kaydı üretir (tüm yöntemler için ortak).

Bulgu: {"alan", "deger", "nitelik"?, "ham", "bas", "son", "kaynak"}
Özet : {"pozisyon": str|None, "sehir": [..], "deneyim_istenen": float|None,
        "deneyim_tercih": float|None, "beceriler": [..], "maas": dict|None}

Birleştirme kuralları (etiketleme kılavuzuyla aynı):
- Birden çok istenen deneyim varsa EN YÜKSEĞİ (ilanın en katı şartı) alınır; tercih için de.
- Maaş: ilk geçen maaş ifadesi. Pozisyon: en önce bulunan; 'pozisyon_ek' bulguları (hibritte GLiNER'in
  metinde bulduğu diğer unvanlar) 'ek_pozisyonlar' listesine gider ve değerlendirmeye girmez.
- meslek_gruplari: {aile: kaynak}, pozisyon + ek unvanlardan (sözlük, yoksa gömme benzerliği).
"""
from __future__ import annotations

ALANLAR = ["pozisyon", "sehir", "deneyim_istenen", "deneyim_tercih", "beceriler", "maas"]


def ozetle(bulgular: list[dict], meslek: bool = True) -> dict:
    """meslek=True: pozisyon + ek unvanlardan meslek grupları da hesaplanır (src.normalize.meslek).
    Bu alanlar arama içindir; P/R/F1 değerlendirmesi yalnız ana alanlara bakar."""
    oz = {"pozisyon": None, "sehir": set(), "deneyim_istenen": None, "deneyim_tercih": None,
          "beceriler": set(), "maas": None, "ek_pozisyonlar": []}
    for b in sorted(bulgular, key=lambda x: x.get("bas", 0)):
        a, d = b["alan"], b["deger"]
        if d in (None, "", set()):
            continue
        if a == "pozisyon" and oz["pozisyon"] is None:
            oz["pozisyon"] = d
        elif a == "pozisyon_ek" and d not in oz["ek_pozisyonlar"]:
            oz["ek_pozisyonlar"].append(d)
        elif a == "sehir":
            oz["sehir"].add(d)
        elif a == "beceri":
            oz["beceriler"].add(d)
        elif a == "deneyim":
            k = "deneyim_tercih" if b.get("nitelik") == "tercih" else "deneyim_istenen"
            oz[k] = d if oz[k] is None else max(oz[k], d)
        elif a == "maas" and oz["maas"] is None:
            oz["maas"] = d
    oz["sehir"] = sorted(oz["sehir"])
    from src.normalize.normal import beceri_sadelestir
    oz["beceriler"] = sorted(beceri_sadelestir(oz["beceriler"]))
    oz["ek_pozisyonlar"] = [e for e in oz["ek_pozisyonlar"] if e != oz["pozisyon"]]
    if meslek:
        from src.normalize.meslek import meslek_gruplari
        oz["meslek_gruplari"] = meslek_gruplari(oz["pozisyon"], *oz["ek_pozisyonlar"])
    return oz
