"""Canlı katman: kaynaklardan gelen yeni ilanları çıkarımdan geçirip kalıcı olarak saklar.

Saklama: data/interim/ilanlar_canli.jsonl (ilanlar) + results/cikarimlar_canli/<yontem>.jsonl (çıkarımlar)
+ SQLite (anında aranabilir). Değerlendirme derlemi (results/cikarimlar/) DEĞİŞMEZ; canlı ilanlar P/R/F1'e girmez.
Kalıcı olmayan kaynakların (isbul: kullanım koşulları md. 6) ilanlarına 'gecici_bitis' yazılır; günlük
denetim süresi dolanları siler.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from src.canli.kaynaklar import ayarlar, getir
from src.common.ozet import ozetle
from src.db.veritabani import (CANLI_CIKARIM, CANLI_ILANLAR, KALICI_SEMA, YONTEMLER, baglan, ilan_ekle,
                               ilan_sil, ozet_ekle)


def simdi() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _jsonla(o):
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


def ekle(kayitlar: list[dict], con: sqlite3.Connection | None = None) -> list[str]:
    """Veritabanında olmayan ilanları çıkarımdan geçirip ekler. Döner: eklenen ilan kimlikleri."""
    from src.pipeline import cikar_hepsi
    con = con or baglan()
    con.executescript(KALICI_SEMA)
    var = {r[0] for r in con.execute("SELECT id FROM ilan")}
    var_hash = {r[0] for r in con.execute("SELECT hash FROM ilan WHERE hash IS NOT NULL")}
    yeni = [k for k in kayitlar if k["id"] not in var and
            hashlib.sha256(k["metin"].encode()).hexdigest()[:16] not in var_hash]  # başka kaynakta aynı metin
    if not yeni:
        return []
    CANLI_CIKARIM.mkdir(parents=True, exist_ok=True)
    dosyalar = {y: open(CANLI_CIKARIM / f"{y}.jsonl", "a", encoding="utf-8") for y in YONTEMLER}
    try:
        with open(CANLI_ILANLAR, "a", encoding="utf-8") as fi:
            for k in yeni:
                ayar = ayarlar().get(k["kaynak_kod"], {})
                ilan = {key: k[key] for key in ("id", "kaynak", "url", "baslik", "sirket", "metin", "dil",
                                                 "site_alanlari", "kaynak_kod", "durum_url", "yayin")}
                ilan |= {"kume": "canli", "hash": hashlib.sha256(k["metin"].encode()).hexdigest()[:16],
                         "ilk_gorulme": simdi(), "kalici": ayar.get("kalici", True)}
                gecici = None if ilan["kalici"] else (
                    datetime.now(timezone.utc) + timedelta(hours=ayar.get("gecici_saat", 24))).isoformat(timespec="seconds")
                ilan["gecici_bitis"] = gecici
                if ilan["hash"] in var_hash:
                    continue
                var_hash.add(ilan["hash"])
                ilan_ekle(con, ilan)
                fi.write(json.dumps(ilan, ensure_ascii=False) + "\n")
                for y, bulgular in cikar_hepsi(k["metin"], k["dil"]).items():
                    d = {"id": k["id"], "kume": "canli", "bulgular": bulgular, "ozet": ozetle(bulgular)}
                    d = json.loads(json.dumps(d, ensure_ascii=False, default=_jsonla))
                    ozet_ekle(con, y, d)
                    dosyalar[y].write(json.dumps(d, ensure_ascii=False) + "\n")
                con.execute("INSERT OR REPLACE INTO ilan_durum VALUES (?,?,?,?,?,?,?,?,?)", (
                    k["id"], k["url"], k["kaynak_kod"], k.get("durum_url"), 1, "kaynakta yayında (getirildi)",
                    simdi(), ilan["ilk_gorulme"], gecici))
                con.commit()
    finally:
        for f in dosyalar.values():
            f.close()
    return [k["id"] for k in yeni]


def canli_ara(q: str | None = None, sehir: str | None = None, kaynaklar: list[str] | None = None,
              limit: int = 15, con: sqlite3.Connection | None = None) -> dict:
    """Arama anında: kaynaklardan güncel ilanları getir, yenileri çıkarımdan geçirip ekle."""
    kayitlar, rapor = getir(q, sehir, kaynaklar, limit)
    eklenen = ekle(kayitlar, con)
    return {"getirilen": len(kayitlar), "eklenen": len(eklenen), "kaynak_raporu": rapor, "eklenen_idler": eklenen}


def canli_sil(ilan_idler: set[str], con: sqlite3.Connection) -> None:
    """Canlı ilanları veritabanından ve canlı dosyalardan siler (süresi dolan / kapanan)."""
    if not ilan_idler:
        return
    for i in ilan_idler:
        ilan_sil(con, i)
    con.commit()
    for yol in [CANLI_ILANLAR, *(CANLI_CIKARIM / f"{y}.jsonl" for y in YONTEMLER)]:
        if yol.exists():
            satirlar = [s for s in yol.read_text(encoding="utf-8").rstrip("\n").split("\n")
                        if s.strip() and json.loads(s)["id"] not in ilan_idler]
            yol.write_text("".join(s + "\n" for s in satirlar), encoding="utf-8")


def canli_sorgular(f: dict, azami: int = 4) -> list[tuple[str, str | None]]:
    """Bileşik filtreden kaynaklara gönderilecek (anahtar sözcük, şehir) çiftleri.
    Anahtar: pozisyonlar (en çok 2), yoksa ilk beceri grubunun ögeleri; şehir: en çok 2 (uzaktan -> 'UZAKTAN').
    Kaynak API'leri tek anahtar sözcük/şehir alır; kalan koşullar (VE grupları, hariçler, deneyim, maaş) eklendikten
    sonra veritabanında süzülür."""
    anahtarlar = list(f.get("pozisyonlar") or [])[:2] or list((f.get("beceri_gruplari") or [[]])[0])[:2]
    if not anahtarlar and f.get("beceri_gruplari"):
        anahtarlar = [f["beceri_gruplari"][0][0]]
    sehirler = list(f.get("sehirler") or [])[:2] + (["UZAKTAN"] if f.get("uzaktan") is True else [])
    ciftler = [(a, s) for a in anahtarlar for s in (sehirler or [None])]
    return ciftler[:azami]


def canli_ara_filtre(f: dict, kaynaklar: list[str] | None = None, limit: int = 10,
                     con: sqlite3.Connection | None = None) -> dict:
    """Bileşik sorgu için canlı getirme: her (anahtar, şehir) çifti için kaynaklara gidilir."""
    toplam = {"getirilen": 0, "eklenen": 0, "kaynak_raporu": {}, "eklenen_idler": [], "sorgular": []}
    for q, s in canli_sorgular(f):
        r = canli_ara(q, s, kaynaklar, limit, con)
        toplam["getirilen"] += r["getirilen"]
        toplam["eklenen"] += r["eklenen"]
        toplam["eklenen_idler"] += r["eklenen_idler"]
        toplam["sorgular"].append(f"{q}" + (f" @ {s}" if s else ""))
        for k, v in r["kaynak_raporu"].items():
            toplam["kaynak_raporu"].setdefault(k, []).append(v)
    toplam["kaynak_raporu"] = {k: ", ".join(v) for k, v in toplam["kaynak_raporu"].items()}
    return toplam
