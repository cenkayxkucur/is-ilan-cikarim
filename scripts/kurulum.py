"""İlk kurulum: klasörler, .env, boş veritabanı ve ortam denetimi. Tekrar çalıştırmak güvenlidir; var olanı silmez.

    uv run python scripts/kurulum.py            # hazırla ve denetle
    uv run python scripts/kurulum.py --modeller # ayrıca NER ve gömme modellerini önceden indir (~3,5 GB)
    uv run python scripts/kurulum.py --modeller --ajan   # Agentic RAG modelini de indir (~8 GB daha)
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modeller", action="store_true", help="NER ve gömme modellerini indir")
    ap.add_argument("--ajan", action="store_true", help="Qwen3-4B modelini de indir")
    a = ap.parse_args()
    for d in ("data/raw", "data/interim", "data/db", "data/egitim", "results/cikarimlar", "results/cikarimlar_canli"):
        (KOK / d).mkdir(parents=True, exist_ok=True)
    if not (KOK / ".env").exists():
        shutil.copy(KOK / ".env.example", KOK / ".env")
        print("[+] .env oluşturuldu (anahtarlar isteğe bağlı)")
    import src.common.ortam  # noqa: F401
    from src.db.veritabani import DB, baglan, kur
    if not DB.exists() or DB.stat().st_size == 0:
        kur()
    n = baglan().execute("SELECT COUNT(*) FROM ilan").fetchone()[0]
    import torch
    print(f"Python {sys.version.split()[0]} · PyTorch {torch.__version__}")
    if torch.cuda.is_available():
        g = torch.cuda.get_device_properties(0)
        gb = g.total_memory / 1e9
        print(f"[+] GPU: {g.name}, {gb:.0f} GB" + ("" if gb >= 11 else " — Ajan sayfası için ~9 GB boş bellek gerekir"))
    else:
        print("[!] CUDA'lı GPU yok: her sayfa CPU'da çalışır, NER yavaşlar; Ajan sayfası pratik değildir")
    print("Model klasörü:", os.environ.get("HF_HOME", "varsayılan (~/.cache/huggingface)"))
    print("Jooble:", "anahtar var" if os.environ.get("JOOBLE_KEY") else "anahtar yok, atlanır",
          "· Adzuna:", "anahtar var" if os.environ.get("ADZUNA_APP_KEY") else "anahtar yok, atlanır")
    print(f"Veritabanı: {n} ilan" + ("" if n else " — Ana Sayfa'da arama yapınca canlı kaynaklardan dolar"))
    if a.modeller or a.ajan:
        if a.modeller:      # yükleyicinin kendisiyle: yalnız gereken dosyalar iner ve modelin açıldığı da denenmiş olur
            from src.ner import modeller as m
            from src.normalize import meslek
            for ad, yukle in ((m.B1_LOC, lambda: m._hf(m.B1_LOC)), (m.B1_MONEY, lambda: m._hf(m.B1_MONEY)),
                              (m.B2_GLINER, m._gliner), (meslek.GOMME_MODELI, meslek._gomucu)):
                print("hazırlanıyor:", ad, flush=True)
                yukle()
        if a.ajan:
            from huggingface_hub import snapshot_download
            from src.rag.ajan import MODEL
            print("hazırlanıyor:", MODEL, flush=True)
            snapshot_download(MODEL, allow_patterns=["*.json", "*.txt", "*.safetensors"])
    print("\nHazır. Başlatmak için: uv run streamlit run app/Ana_Sayfa.py")


if __name__ == "__main__":
    main()
