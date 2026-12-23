"""Tüm sonuçları tek komutla yeniden üretir.

    uv run python -m src.hepsi
Adımlar: çıkarım (5 yöntem) -> SQLite -> değerlendirme (dev*, test*) -> şablon deneyi (dev*, test*)
(* altın etiketi data/gold/<küme>.jsonl'de olan kümeler; etiketler depoda paylaşılmaz)
"""
import subprocess
import sys

from src.common.metin import KOK


def calistir(*arg):
    print(f"\n>>> {' '.join(arg)}", flush=True)
    subprocess.run([sys.executable, "-m", *arg], cwd=KOK, check=True)


if __name__ == "__main__":
    calistir("src.pipeline")
    calistir("src.db.veritabani")
    kumeler = [k for k in ("dev", "test") if (KOK / f"data/gold/{k}.jsonl").exists()]
    for k in kumeler:
        calistir("src.eval.degerlendir", "--kume", k)
        calistir("src.eval.sablon_deneyi", "--kume", k)
    if (KOK / "data/gold/en_test.jsonl").exists():   # İngilizce genişleme (şablon deneyi Türkçeye özgü)
        calistir("src.eval.degerlendir", "--kume", "en_test")
    if "test" in kumeler:
        calistir("src.rapor")
    for k in {"dev", "test"} - set(kumeler):
        print(f"\n[!] data/gold/{k}.jsonl yok: bu kümenin değerlendirmesi atlandı (docs/KURULUM.md, 4. bölüm).")
