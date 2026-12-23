"""Günlük aktiflik denetimi: veritabanındaki her ilanın kaynağında hâlâ yayında olup olmadığını kontrol eder.

  * isbul.net: Agent API ilan detayındaki is_open alanı (sitenin önerdiği yöntem).
  * ATS panoları: pano API'sindeki ilan ucu (kapanınca 404).
  * Diğerleri: ilanın tam bağlantısının HTTP durumu (404/410 = kapandı) + sayfada "ilan kapandı" ifadesi.
Sonuç `ilan_durum` tablosuna yazılır (aktif, açıklama, son_kontrol). Arama kapalı ilanları varsayılan olarak
gizler. Canlı katmandaki kapanan ilanlar ve süresi dolan geçici ilanlar (isbul) silinir; değerlendirme
derlemindeki ilanlar silinmez, yalnız 'pasif' işaretlenir (P/R/F1 yeniden üretilebilir kalsın diye).

    uv run python -m src.canli.denetle            # 24 saat dolmadıysa atlar
    uv run python -m src.canli.denetle --zorla    # hemen denetle
"""
from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timedelta, timezone

from src.canli.depo import canli_sil, simdi
from src.canli.kaynaklar import durum
from src.db.veritabani import KALICI_SEMA, baglan

ARALIK = timedelta(hours=24)
_kilit = threading.Lock()


def son_denetim(con) -> datetime | None:
    con.executescript(KALICI_SEMA)
    r = con.execute("SELECT deger FROM meta WHERE anahtar='son_denetim'").fetchone()
    return datetime.fromisoformat(r[0]) if r else None


def zamani_geldi(con) -> bool:
    """24 saat dolduysa ve son 2 saatte başka bir süreç denetime başlamadıysa True (süreçler arası çakışma önlemi)."""
    s = son_denetim(con)
    b = con.execute("SELECT deger FROM meta WHERE anahtar='denetim_basladi'").fetchone()
    if b and datetime.now(timezone.utc) - datetime.fromisoformat(b[0]) < timedelta(hours=2) and \
            (s is None or datetime.fromisoformat(b[0]) > s):
        return False
    return s is None or datetime.now(timezone.utc) - s >= ARALIK


def denetle(zorla: bool = False, ilerleme=None) -> dict:
    """Döner: {denetlenen, aktif, pasif, bilinmiyor, silinen}. Aynı anda tek denetim çalışır."""
    if not _kilit.acquire(blocking=False):
        return {"durum": "zaten çalışıyor"}
    try:
        con = baglan()
        if not zorla and not zamani_geldi(con):
            return {"durum": "atlandı (24 saat dolmadı ya da başka bir denetim sürüyor)", "son": str(son_denetim(con))}
        con.execute("INSERT OR REPLACE INTO meta VALUES ('denetim_basladi', ?)", (simdi(),))
        con.commit()
        ilanlar = con.execute("""SELECT i.id, i.url, i.kume, i.site_alanlari, d.durum_url, d.kaynak_kod,
                                        d.gecici_bitis, d.ilk_gorulme
                                 FROM ilan i LEFT JOIN ilan_durum d ON d.id = i.id""").fetchall()
        sayac = {"denetlenen": 0, "aktif": 0, "pasif": 0, "bilinmiyor": 0, "silinen": 0}
        silinecek = set()
        simdi_dt = datetime.now(timezone.utc)
        for n, r in enumerate(ilanlar, 1):
            if r["gecici_bitis"] and datetime.fromisoformat(r["gecici_bitis"]) < simdi_dt:
                silinecek.add(r["id"])      # kalıcı olmayan kaynağın süresi dolan ilanı
                continue
            kayit = {"id": r["id"], "url": r["url"], "durum_url": r["durum_url"],
                     "kaynak_kod": r["kaynak_kod"] or r["id"].split("_", 1)[0],
                     "site_alanlari": json.loads(r["site_alanlari"] or "{}")}
            try:
                aktif, aciklama = durum(kayit)
            except Exception as e:  # noqa: BLE001
                aktif, aciklama = None, f"hata: {type(e).__name__}"
            sayac["denetlenen"] += 1
            sayac["aktif" if aktif else "pasif" if aktif is False else "bilinmiyor"] += 1
            if aktif is False and r["kume"] == "canli":
                silinecek.add(r["id"])      # canlı katmanda kapanan ilan kaldırılır (ör. Himalayas şartı)
                continue
            onceki = con.execute("SELECT aktif FROM ilan_durum WHERE id=?", (r["id"],)).fetchone()
            deger = (onceki[0] if onceki else None) if aktif is None else int(aktif)  # bilinmiyorsa eskisi kalır
            con.execute("""INSERT INTO ilan_durum (id, url, kaynak_kod, durum_url, aktif, aciklama, son_kontrol,
                                                   ilk_gorulme, gecici_bitis)
                           VALUES (?,?,?,?,?,?,?,?,?)
                           ON CONFLICT(id) DO UPDATE SET aktif=excluded.aktif, aciklama=excluded.aciklama,
                                                         son_kontrol=excluded.son_kontrol""",
                        (r["id"], r["url"], kayit["kaynak_kod"], r["durum_url"], deger, aciklama, simdi(),
                         r["ilk_gorulme"] or simdi(), r["gecici_bitis"]))
            if n % 20 == 0:
                con.commit()
                if ilerleme:
                    ilerleme(n, len(ilanlar))
        sayac["silinen"] = len(silinecek)
        canli_sil(silinecek, con)
        con.execute("INSERT OR REPLACE INTO meta VALUES ('son_denetim', ?)", (simdi(),))
        con.execute("INSERT OR REPLACE INTO meta VALUES ('son_denetim_ozet', ?)", (json.dumps(sayac),))
        con.commit()
        return sayac
    finally:
        _kilit.release()


def arka_planda_baslat() -> bool:
    """Arayüz açılışında: 24 saat dolduysa denetimi arka plan iş parçacığında başlatır."""
    if not zamani_geldi(baglan()) or _kilit.locked():
        return False
    threading.Thread(target=denetle, daemon=True, name="gunluk-denetim").start()
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--zorla", action="store_true")
    a = ap.parse_args()
    print(denetle(a.zorla, ilerleme=lambda n, t: print(f"  {n}/{t}", flush=True)))
