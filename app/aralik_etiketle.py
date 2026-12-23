"""İnce ayar için aralık (span) etiketleme sayfası: metinde seç -> tür ver. Yalnız standart kütüphane.

    uv run python app/aralik_etiketle.py            -> http://localhost:8505

Streamlit metin seçimini (fareyle aralık) desteklemediği için ayrı, küçük bir yerel sunucudur. Yalnız 127.0.0.1'i dinler.
Girdi : data/egitim/ilanlar.json (scripts/egitim_hazirla.py)
Kayıt : data/egitim/etiketler_<kişi>.json — her değişiklikte diske yazılır; {ilan_id: {durum, araliklar, sure_sn, zaman}}
"""
import argparse
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "data" / "egitim"
SAYFA = Path(__file__).with_name("aralik_etiketle.html")
KISILER = {"cenkay": "Cenkay Kucur", "umut": "Umut Konmuş"}
TURLER = {"pozisyon", "sehir", "deneyim_istenen", "deneyim_tercih", "beceri", "maas", "egitim", "sart", "tecrube", "bolum"}
kilit = threading.Lock()


def ilanlar():
    return json.loads((VERI / "ilanlar.json").read_text(encoding="utf-8"))


def yol(kisi):
    return VERI / f"etiketler_{kisi}.json"


def etiketler(kisi):
    y = yol(kisi)
    return json.loads(y.read_text(encoding="utf-8")) if y.exists() else {}


def dogrula(k, metinler):
    """Kaydı denetler; hatalıysa ValueError."""
    if k.get("id") not in metinler or k.get("durum") not in ("taslak", "tamam", "atla"):
        raise ValueError("ilan ya da durum geçersiz")
    metin, onceki, temiz = metinler[k["id"]], 0, []
    for a in sorted(k.get("araliklar", []), key=lambda a: a["bas"]):
        b, s = int(a["bas"]), int(a["son"])
        if a["tur"] not in TURLER or not (onceki <= b < s <= len(metin)):
            raise ValueError("aralık geçersiz ya da çakışıyor")
        temiz.append({"bas": b, "son": s, "tur": a["tur"], "ham": metin[b:s],
                      "kaynak": "oneri" if a.get("kaynak") == "oneri" else "elle"})
        onceki = s
    return temiz


class Sunucu(BaseHTTPRequestHandler):
    def _yaz(self, kod, govde, tur="application/json; charset=utf-8"):
        b = govde if isinstance(govde, bytes) else json.dumps(govde, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _yerel(self):
        """Başka bir sitenin tarayıcı üzerinden bu sunucuya istek atmasını engeller."""
        p = self.server.server_port
        izin = {f"localhost:{p}", f"127.0.0.1:{p}"}
        o = self.headers.get("Origin")
        return self.headers.get("Host") in izin and (o is None or o.split("//")[-1] in izin)

    def do_GET(self):
        if not self._yerel():
            return self._yaz(403, {"hata": "yalnız yerel"})
        if self.path == "/":
            return self._yaz(200, SAYFA.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/veri":
            return self._yaz(200, {"ilanlar": ilanlar(), "kisiler": KISILER})
        m = re.fullmatch(r"/etiket/(\w+)", self.path)
        if m and m.group(1) in KISILER:
            return self._yaz(200, etiketler(m.group(1)))
        return self._yaz(404, {"hata": "yok"})

    def do_POST(self):
        m = re.fullmatch(r"/etiket/(\w+)", self.path)
        if not self._yerel() or not m or m.group(1) not in KISILER \
                or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._yaz(403, {"hata": "izin yok"})
        try:
            k = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1_000_000)))
            temiz = dogrula(k, {i["id"]: i["metin"] for i in ilanlar()})
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            return self._yaz(400, {"hata": str(e)})
        with kilit:
            d = etiketler(m.group(1))
            d[k["id"]] = {"durum": k["durum"], "araliklar": temiz, "sure_sn": round(float(k.get("sure_sn") or 0), 1),
                          "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")}
            gecici = yol(m.group(1)).with_suffix(".tmp")
            gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(gecici, yol(m.group(1)))
        return self._yaz(200, {"tamam": sum(x["durum"] == "tamam" for x in d.values())})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8505)
    a = ap.parse_args()
    if not (VERI / "ilanlar.json").exists():
        raise SystemExit("data/egitim/ilanlar.json yok. İlan metinleri depoda bulunmaz; önce ilan toplayın (docs/KURULUM.md, 4. bölüm), "
                         "sonra: uv run python scripts/egitim_hazirla.py")
    print(f"Etiketleme sayfası: http://localhost:{a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), Sunucu).serve_forever()
