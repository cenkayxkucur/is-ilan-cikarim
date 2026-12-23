"""Tüm sonuçları tek komutla yeniden üretir.

    uv run python -m src.hepsi
Adımlar: çıkarım (5 yöntem) -> SQLite -> değerlendirme (dev, test*) -> şablon deneyi (dev, test*)
(* test altın etiketleri data/gold/test.jsonl'de varsa)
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
    kumeler = ["dev"] + (["test"] if (KOK / "data/gold/test.jsonl").exists() else [])
    for k in kumeler:
        calistir("src.eval.degerlendir", "--kume", k)
        calistir("src.eval.sablon_deneyi", "--kume", k)
    if (KOK / "data/gold/en_test.jsonl").exists():   # İngilizce genişleme (şablon deneyi Türkçeye özgü)
        calistir("src.eval.degerlendir", "--kume", "en_test")
    calistir("src.rapor")
    if "test" not in kumeler:
        print("\n[!] data/gold/test.jsonl yok: test değerlendirmesi atlandı (app/etiketle.py ile etiketleyin).")
