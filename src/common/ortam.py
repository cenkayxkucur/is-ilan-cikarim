"""Proje kökündeki .env dosyasını ortam değişkenlerine yükler (ek bağımlılık olmadan).

Biçim: her satırda ANAHTAR=değer; '#' ile başlayan satırlar yorumdur. Sistemde zaten tanımlı bir değişken
.env tarafından EZİLMEZ. .env git'e girmez (.gitignore).
"""
from __future__ import annotations

import os

from src.common.metin import KOK

ENV = KOK / ".env"


def env_yukle() -> None:
    if not ENV.exists():
        return
    for satir in ENV.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, deger = satir.split("=", 1)
        deger = deger.strip().strip('"').strip("'")
        if deger:
            os.environ.setdefault(anahtar.strip(), deger)


env_yukle()
