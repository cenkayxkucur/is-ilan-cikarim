"""Çıkarılan kayıtları SQLite veritabanına yazar ve filtreli arama sorgularını sağlar.

    uv run python -m src.db.veritabani          # data/db/ilanlar.sqlite oluşturur
"""
from __future__ import annotations

import json
import sqlite3

from src.common.metin import KOK

DB = KOK / "data" / "db" / "ilanlar.sqlite"
YONTEMLER = ["kural", "ner_bert", "ner_gliner", "ner_gliner_baglam", "hibrit"]

SEMA = """
DROP TABLE IF EXISTS ilan; DROP TABLE IF EXISTS cikarim; DROP TABLE IF EXISTS ozet;
DROP TABLE IF EXISTS ozet_sehir; DROP TABLE IF EXISTS ozet_beceri; DROP TABLE IF EXISTS ilan_fts;
DROP TABLE IF EXISTS ozet_meslek; DROP TABLE IF EXISTS site_bilgi; DROP TABLE IF EXISTS ozet_yer;
CREATE TABLE ilan (
  id TEXT PRIMARY KEY, kaynak TEXT, url TEXT, baslik TEXT, sirket TEXT, metin TEXT NOT NULL,
  site_alanlari TEXT, kume TEXT, hash TEXT UNIQUE, dil TEXT DEFAULT 'tr');
CREATE TABLE cikarim (
  id INTEGER PRIMARY KEY, ilan_id TEXT REFERENCES ilan(id), yontem TEXT, alan TEXT,
  deger TEXT, nitelik TEXT, ham TEXT, bas INT, son INT, kaynak TEXT, guven REAL);
CREATE TABLE ozet (
  ilan_id TEXT, yontem TEXT, pozisyon TEXT, deneyim_istenen REAL, deneyim_tercih REAL,
  maas_min REAL, maas_max REAL, maas_asgari INT, maas_para TEXT, maas_tip TEXT, ek_pozisyonlar TEXT,
  PRIMARY KEY (ilan_id, yontem));
CREATE TABLE ozet_meslek (ilan_id TEXT, yontem TEXT, meslek TEXT, kaynak TEXT);
CREATE INDEX ix_meslek ON ozet_meslek(meslek, yontem);
CREATE TABLE ozet_sehir  (ilan_id TEXT, yontem TEXT, sehir TEXT);
CREATE TABLE ozet_beceri (ilan_id TEXT, yontem TEXT, beceri TEXT);
CREATE INDEX ix_sehir  ON ozet_sehir(sehir, yontem);
CREATE INDEX ix_beceri ON ozet_beceri(beceri, yontem);
CREATE INDEX ix_cik    ON cikarim(ilan_id, yontem);
-- Kaynağın kart alanları (src/normalize/site.py) ve birleşik iş yeri: kartta şehir varsa o, yoksa metin.
CREATE TABLE site_bilgi (ilan_id TEXT PRIMARY KEY, sehirler TEXT, ilce TEXT, uzaktan INT, maas_min REAL,
  maas_max REAL, maas_para TEXT, maas_tip TEXT, calisma TEXT, egitim TEXT, tecrube TEXT, sektor TEXT, kontenjan INT, bitis TEXT, pozisyon TEXT);
CREATE TABLE ozet_yer (ilan_id TEXT, yontem TEXT, sehir TEXT, kaynak TEXT);
CREATE INDEX ix_yer ON ozet_yer(sehir, yontem);
CREATE VIRTUAL TABLE ilan_fts USING fts5(id UNINDEXED, baslik, metin, tokenize='unicode61');
"""


# Kalıcı tablolar: kur() bunları SİLMEZ (aktiflik geçmişi ve meta bilgiler yeniden kurulumda korunur).
KALICI_SEMA = """
CREATE TABLE IF NOT EXISTS ilan_durum (
  id TEXT PRIMARY KEY, url TEXT, kaynak_kod TEXT, durum_url TEXT, aktif INT, aciklama TEXT,
  son_kontrol TEXT, ilk_gorulme TEXT, gecici_bitis TEXT);
CREATE TABLE IF NOT EXISTS meta (anahtar TEXT PRIMARY KEY, deger TEXT);
"""
CANLI_ILANLAR = KOK / "data" / "interim" / "ilanlar_canli.jsonl"
CANLI_CIKARIM = KOK / "results" / "cikarimlar_canli"


def ilan_ekle(con: sqlite3.Connection, i: dict) -> None:
    con.execute("INSERT OR REPLACE INTO ilan VALUES (?,?,?,?,?,?,?,?,?,?)", (
        i["id"], i["kaynak"], i["url"], i["baslik"], i["sirket"], i["metin"],
        json.dumps(i.get("site_alanlari") or {}, ensure_ascii=False), i["kume"], i.get("hash"), i.get("dil", "tr")))
    con.execute("INSERT INTO ilan_fts VALUES (?,?,?)", (i["id"], i["baslik"], i["metin"]))
    from src.normalize.site import site_bilgisi
    sb = site_bilgisi(i.get("site_alanlari"), i.get("dil", "tr"))
    m = sb["maas"] or {}
    con.execute("INSERT OR REPLACE INTO site_bilgi VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        i["id"], json.dumps(sb["sehirler"], ensure_ascii=False), sb["ilce"],
        None if sb["uzaktan"] is None else int(sb["uzaktan"]), m.get("min"), m.get("max"), m.get("para"),
        m.get("tip"), sb["calisma"], sb["egitim"], sb["tecrube"], sb["sektor"], sb["kontenjan"], sb["bitis"], sb["pozisyon"]))


def yer_birlestir(metin_sehirleri: list[str], kart_sehirleri: list[str], kart_uzaktan: bool | None) -> list[tuple]:
    """İşin yeri = kart şehirleri (varsa) yoksa metinden çıkarılanlar; UZAKTAN: kart bayrağı varsa o, yoksa metin.
    Döner: [(sehir, kaynak)] — kaynak 'kart' | 'metin'."""
    yer = [(s, "kart") for s in kart_sehirleri] or [(s, "metin") for s in metin_sehirleri if s != "UZAKTAN"]
    if kart_uzaktan is True:
        yer.append(("UZAKTAN", "kart"))
    elif kart_uzaktan is None and "UZAKTAN" in metin_sehirleri:
        yer.append(("UZAKTAN", "metin"))
    return yer


def ozet_ekle(con: sqlite3.Connection, y: str, d: dict) -> None:
    """d = {id, bulgular, ozet} (results/cikarimlar*/<yontem>.jsonl satırı)."""
    o, m = d["ozet"], d["ozet"].get("maas") or {}
    asgari = m.get("min") == "ASGARI"
    con.execute("INSERT OR REPLACE INTO ozet VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
        d["id"], y, o["pozisyon"], o["deneyim_istenen"], o["deneyim_tercih"],
        None if asgari else m.get("min"), None if asgari else m.get("max"), int(asgari),
        m.get("para"), m.get("tip"), json.dumps(o.get("ek_pozisyonlar") or [], ensure_ascii=False)))
    con.executemany("INSERT INTO ozet_meslek VALUES (?,?,?,?)",
                    [(d["id"], y, g, k) for g, k in (o.get("meslek_gruplari") or {}).items()])
    con.executemany("INSERT INTO ozet_sehir VALUES (?,?,?)", [(d["id"], y, s) for s in o["sehir"]])
    sb = con.execute("SELECT sehirler, uzaktan FROM site_bilgi WHERE ilan_id=?", (d["id"],)).fetchone()
    kart, kart_uz = (json.loads(sb[0] or "[]"), None if sb[1] is None else bool(sb[1])) if sb else ([], None)
    con.execute("DELETE FROM ozet_yer WHERE ilan_id=? AND yontem=?", (d["id"], y))
    con.executemany("INSERT INTO ozet_yer VALUES (?,?,?,?)",
                    [(d["id"], y, s, k) for s, k in yer_birlestir(o["sehir"], kart, kart_uz)])
    con.executemany("INSERT INTO ozet_beceri VALUES (?,?,?)", [(d["id"], y, b) for b in o["beceriler"]])
    con.executemany("INSERT INTO cikarim (ilan_id,yontem,alan,deger,nitelik,ham,bas,son,kaynak,guven) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)", [
                        (d["id"], y, b["alan"], json.dumps(b["deger"], ensure_ascii=False),
                         b.get("nitelik"), b["ham"], b["bas"], b["son"], b["kaynak"], b.get("guven"))
                        for b in d["bulgular"]])


def ilan_sil(con: sqlite3.Connection, ilan_id: str) -> None:
    for t in ("ozet", "ozet_meslek", "ozet_sehir", "ozet_beceri", "cikarim", "site_bilgi", "ozet_yer"):
        con.execute(f"DELETE FROM {t} WHERE ilan_id=?", (ilan_id,))
    con.execute("DELETE FROM ilan_fts WHERE id=?", (ilan_id,))
    con.execute("DELETE FROM ilan WHERE id=?", (ilan_id,))
    con.execute("DELETE FROM ilan_durum WHERE id=?", (ilan_id,))


def _satirlar(yol):
    return [json.loads(x) for x in yol.read_text(encoding="utf-8").rstrip("\n").split("\n") if x.strip()] if yol.exists() else []


def kur() -> None:
    """Sabit derlem (değerlendirme: 200 TR + 80 EN) + canlı katman (data/interim/ilanlar_canli.jsonl)."""
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=60)
    con.executescript(SEMA + KALICI_SEMA)
    from src.pipeline import tum_ilanlar
    ilanlar = tum_ilanlar() + _satirlar(CANLI_ILANLAR)
    for i in ilanlar:
        ilan_ekle(con, i)
    for y in YONTEMLER:
        for kok in (KOK / "results" / "cikarimlar", CANLI_CIKARIM):
            for d in _satirlar(kok / f"{y}.jsonl"):
                ozet_ekle(con, y, d)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM ilan").fetchone()[0]
    nc = con.execute("SELECT COUNT(*) FROM ilan WHERE kume='canli'").fetchone()[0]
    k = con.execute("SELECT COUNT(*) FROM cikarim").fetchone()[0]
    con.close()
    print(f"{DB}: {n} ilan ({nc} canlı), {k} çıkarım kaydı")


def baglan() -> sqlite3.Connection:
    # timeout + WAL: arayüz (canlı ekleme) ile günlük denetim aynı anda yazabilsin
    con = sqlite3.connect(DB, check_same_thread=False, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    return con


def _kart_kosulu(kart: dict | None, kosul: list, prm: list) -> None:
    """İlan kartı filtreleri (egitim, calisma, sektor, tecrube): alan içi VEYA, alanlar arası VE; bilgisi olmayan ilan gelmez."""
    for kol, degerler in (kart or {}).items():
        assert kol in ("egitim", "calisma", "sektor", "tecrube")
        if degerler:
            kosul.append(f"sb.{kol} IN ({','.join('?' * len(degerler))})")
            prm += degerler


def ara(con: sqlite3.Connection, yontem: str, sehirler: list[str] | None = None,
        beceriler: list[str] | None = None, beceri_hepsi: bool = True,
        deneyim: float | None = None, deneyim_modu: str = "en_az_isteyen",
        maas_min: float | None = None, metin: str | None = None, pozisyon: str | None = None,
        dil: str | None = None, benzer_pozisyon: bool = False,
        meslekler: list[str] | None = None, pasif_goster: bool = False,
        kart: dict[str, list[str]] | None = None) -> list[sqlite3.Row]:
    """Filtreli arama.

    deneyim_modu:
      'en_az_isteyen' : ilanın istediği deneyim >= X  ("en az 2 yıl isteyen ilanlar")
      'bana_uygun'    : ilanın istediği deneyim <= X veya belirtilmemiş ("2 yıllık deneyimime uygun")
    """
    kosul, prm = ["o.yontem = ?"], [yontem]
    if sehirler:
        kosul.append(f"EXISTS (SELECT 1 FROM ozet_yer s WHERE s.ilan_id=o.ilan_id AND s.yontem=o.yontem "
                     f"AND s.sehir IN ({','.join('?' * len(sehirler))}))")
        prm += sehirler
    if beceriler:
        if beceri_hepsi:
            for b in beceriler:
                kosul.append("EXISTS (SELECT 1 FROM ozet_beceri b WHERE b.ilan_id=o.ilan_id AND b.yontem=o.yontem AND b.beceri=?)")
                prm.append(b)
        else:
            kosul.append(f"EXISTS (SELECT 1 FROM ozet_beceri b WHERE b.ilan_id=o.ilan_id AND b.yontem=o.yontem "
                         f"AND b.beceri IN ({','.join('?' * len(beceriler))}))")
            prm += beceriler
    if deneyim is not None:
        if deneyim_modu == "en_az_isteyen":
            kosul.append("o.deneyim_istenen >= ?")
        else:
            kosul.append("(o.deneyim_istenen IS NULL OR o.deneyim_istenen <= ?)")
        prm.append(deneyim)
    if maas_min:
        kosul.append("COALESCE(o.maas_max, sb.maas_max) >= ?")
        prm.append(maas_min)
    if pozisyon:
        aileler = []
        if benzer_pozisyon:  # "backend dev" -> {yazilim} -> o ailedeki tüm ilanlar
            from src.normalize.meslek import meslek_gruplari
            aileler = list(meslek_gruplari(pozisyon))
        if aileler:
            kosul.append(f"(o.pozisyon LIKE ? OR EXISTS (SELECT 1 FROM ozet_meslek m WHERE m.ilan_id=o.ilan_id "
                         f"AND m.yontem=o.yontem AND m.meslek IN ({','.join('?' * len(aileler))})))")
            prm += [f"%{pozisyon.lower()}%", *aileler]
        else:
            kosul.append("o.pozisyon LIKE ?")
            prm.append(f"%{pozisyon.lower()}%")
    if meslekler:
        kosul.append(f"EXISTS (SELECT 1 FROM ozet_meslek m WHERE m.ilan_id=o.ilan_id AND m.yontem=o.yontem "
                     f"AND m.meslek IN ({','.join('?' * len(meslekler))}))")
        prm += meslekler
    if metin:
        kosul.append("o.ilan_id IN (SELECT id FROM ilan_fts WHERE ilan_fts MATCH ?)")
        prm.append(metin)
    if dil:
        kosul.append("i.dil = ?")
        prm.append(dil)
    _kart_kosulu(kart, kosul, prm)
    if not pasif_goster:  # günlük denetimde kapanmış bulunan ilanlar gizlenir
        kosul.append("COALESCE(d.aktif, 1) = 1")
    sql = f"""SELECT i.id, i.baslik, i.sirket, i.url, i.kaynak, i.dil, i.kume, d.aktif, d.son_kontrol,
              d.aciklama AS durum_aciklama, o.*,
              (SELECT group_concat(sehir, ', ') FROM ozet_sehir s WHERE s.ilan_id=o.ilan_id AND s.yontem=o.yontem) AS sehirler,
              (SELECT group_concat(beceri, ', ') FROM ozet_beceri b WHERE b.ilan_id=o.ilan_id AND b.yontem=o.yontem) AS beceri_list,
              (SELECT group_concat(meslek, ',') FROM ozet_meslek m WHERE m.ilan_id=o.ilan_id AND m.yontem=o.yontem) AS meslek_list,
              (SELECT group_concat(sehir || ':' || kaynak, ', ') FROM ozet_yer y WHERE y.ilan_id=o.ilan_id AND y.yontem=o.yontem) AS yer_list,
              sb.ilce AS kart_ilce, sb.uzaktan AS kart_uzaktan, sb.maas_min AS kart_maas_min, sb.maas_max AS kart_maas_max,
              sb.maas_para AS kart_maas_para, sb.maas_tip AS kart_maas_tip, sb.calisma AS kart_calisma,
              sb.egitim AS kart_egitim, sb.tecrube AS kart_tecrube, sb.sektor AS kart_sektor, sb.kontenjan AS kart_kontenjan, sb.pozisyon AS kart_pozisyon
              FROM ozet o JOIN ilan i ON i.id = o.ilan_id LEFT JOIN ilan_durum d ON d.id = i.id
              LEFT JOIN site_bilgi sb ON sb.ilan_id = i.id WHERE {' AND '.join(kosul)}
              ORDER BY (i.kume = 'canli') DESC, o.deneyim_istenen DESC NULLS LAST, i.id"""
    return con.execute(sql, prm).fetchall()


if __name__ == "__main__":
    kur()


# ====================================================================== bileşik sorgu filtresi
_SECIM = """SELECT i.id, i.baslik, i.sirket, i.url, i.kaynak, i.dil, i.kume, d.aktif, d.son_kontrol,
              d.aciklama AS durum_aciklama, o.*,
              (SELECT group_concat(sehir, ', ') FROM ozet_sehir s WHERE s.ilan_id=o.ilan_id AND s.yontem=o.yontem) AS sehirler,
              (SELECT group_concat(beceri, ', ') FROM ozet_beceri b WHERE b.ilan_id=o.ilan_id AND b.yontem=o.yontem) AS beceri_list,
              (SELECT group_concat(meslek, ',') FROM ozet_meslek m WHERE m.ilan_id=o.ilan_id AND m.yontem=o.yontem) AS meslek_list,
              (SELECT group_concat(sehir || ':' || kaynak, ', ') FROM ozet_yer y WHERE y.ilan_id=o.ilan_id AND y.yontem=o.yontem) AS yer_list,
              sb.ilce AS kart_ilce, sb.uzaktan AS kart_uzaktan, sb.maas_min AS kart_maas_min, sb.maas_max AS kart_maas_max,
              sb.maas_para AS kart_maas_para, sb.maas_tip AS kart_maas_tip, sb.calisma AS kart_calisma,
              sb.egitim AS kart_egitim, sb.tecrube AS kart_tecrube, sb.sektor AS kart_sektor, sb.kontenjan AS kart_kontenjan, sb.pozisyon AS kart_pozisyon
              FROM ozet o JOIN ilan i ON i.id = o.ilan_id LEFT JOIN ilan_durum d ON d.id = i.id
              LEFT JOIN site_bilgi sb ON sb.ilan_id = i.id"""


def _ilk(seq):
    return ",".join("?" * len(seq))


def ara_filtre(con: sqlite3.Connection, yontem: str, f: dict, benzer_pozisyon: bool = True,
               pasif_goster: bool = False, dil: str | None = None,
               kart: dict[str, list[str]] | None = None) -> list[sqlite3.Row]:
    """src.sorgu.sorgu_coz çıktısını SQL'e çevirir.

    beceri_gruplari: her grup için EXISTS (grup içi VEYA, gruplar arası VE); sehirler/pozisyonlar VEYA;
    haric_*: NOT EXISTS; uzaktan=True: şehir listesine UZAKTAN eklenir, False: UZAKTAN ilanlar dışlanır;
    deneyim_min: istenen >= min; deneyim_max: istenen <= max ya da belirtilmemiş;
    maas_min (+maas_para): ilanın maaş üst değeri >= min (para birimi verildiyse aynı birim).
    """
    from src.normalize.meslek import katla, meslek_gruplari
    con.create_function("katla", 1, lambda x: katla(x) if x else x, deterministic=True)
    kosul, prm = ["o.yontem = ?"], [yontem]

    def var(tablo, kol, degerler, olumsuz=False):
        kosul.append(f"{'NOT ' if olumsuz else ''}EXISTS (SELECT 1 FROM {tablo} t WHERE t.ilan_id=o.ilan_id "
                     f"AND t.yontem=o.yontem AND t.{kol} IN ({_ilk(degerler)}))")
        prm.extend(degerler)

    yerler = list(f.get("sehirler") or []) + (["UZAKTAN"] if f.get("uzaktan") is True else [])
    if yerler:  # iş yeri: kart şehri (varsa) yoksa metinden çıkarılan — bkz. yer_birlestir
        var("ozet_yer", "sehir", yerler)
    if f.get("uzaktan") is False:
        var("ozet_yer", "sehir", ["UZAKTAN"], olumsuz=True)
    if f.get("haric_sehirler"):
        var("ozet_yer", "sehir", f["haric_sehirler"], olumsuz=True)
    for grup in f.get("beceri_gruplari") or []:
        var("ozet_beceri", "beceri", grup)
    if f.get("haric_beceriler"):
        var("ozet_beceri", "beceri", f["haric_beceriler"], olumsuz=True)

    def poz_kosulu(pozlar):
        parcalar, p = [], []
        for poz in pozlar:
            parcalar.append("katla(o.pozisyon) LIKE ? OR COALESCE(katla(sb.pozisyon), '') LIKE ?")   # başlık ya da kart
            p += [f"%{katla(poz)}%"] * 2
            aileler = list(meslek_gruplari(poz)) if benzer_pozisyon else []
            if aileler:
                parcalar.append(f"EXISTS (SELECT 1 FROM ozet_meslek m WHERE m.ilan_id=o.ilan_id AND "
                                f"m.yontem=o.yontem AND m.meslek IN ({_ilk(aileler)}))")
                p += aileler
        return "(" + " OR ".join(parcalar) + ")", p

    if f.get("pozisyonlar"):
        k, p = poz_kosulu(f["pozisyonlar"])
        kosul.append(k)
        prm += p
    if f.get("haric_pozisyonlar"):
        k, p = poz_kosulu(f["haric_pozisyonlar"])
        kosul.append(f"NOT COALESCE({k}, 0)")
        prm += p
    if f.get("deneyim_min") is not None:
        kosul.append("o.deneyim_istenen >= ?")
        prm.append(f["deneyim_min"])
    if f.get("deneyim_max") is not None:
        kosul.append("(o.deneyim_istenen IS NULL OR o.deneyim_istenen <= ?)")
        prm.append(f["deneyim_max"])
        if f["deneyim_max"] == 0:   # "deneyimsiz": kartında 'Deneyimli' yazan ilan gelmez
            kosul.append("COALESCE(sb.tecrube, '') != 'Deneyimli'")
    # Maaş: metinden çıkarılan varsa o, yoksa kart alanı (o.maas_max NULL iken sb.*)
    if f.get("maas_min"):
        kosul.append("COALESCE(o.maas_max, sb.maas_max) >= ?")
        prm.append(f["maas_min"])
        if f.get("maas_para"):
            kosul.append("(CASE WHEN o.maas_max IS NOT NULL THEN o.maas_para ELSE sb.maas_para END) = ?")
            prm.append(f["maas_para"])
    if f.get("maas_var"):
        kosul.append("(o.maas_max IS NOT NULL OR o.maas_asgari = 1 OR sb.maas_max IS NOT NULL)")
    d = f.get("ilan_dili") or dil
    if d:
        kosul.append("i.dil = ?")
        prm.append(d)
    _kart_kosulu({k: f.get(k) for k in ("egitim", "calisma")}, kosul, prm)   # cümleden
    _kart_kosulu(kart, kosul, prm)                                          # kenar çubuğundan
    if f.get("haric_calisma"):
        kosul.append(f"COALESCE(sb.calisma, '') NOT IN ({_ilk(f['haric_calisma'])})")
        prm += f["haric_calisma"]
    if not pasif_goster:
        kosul.append("COALESCE(d.aktif, 1) = 1")
    sql = f"{_SECIM} WHERE {' AND '.join(kosul)} ORDER BY (i.kume = 'canli') DESC, o.deneyim_istenen DESC NULLS LAST, i.id"
    return con.execute(sql, prm).fetchall()
