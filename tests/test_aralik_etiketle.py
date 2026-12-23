"""Aralık etiketleme sayfasının kayıt denetimi ve BIO/aralık dönüşümü."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from aralik_etiketle import dogrula  # noqa: E402

M = {"x": "Garson aranıyor. Ankara'da 2 yıl deneyim."}


def kayit(*ar, durum="tamam"):
    return {"id": "x", "durum": durum, "araliklar": [dict(zip(("bas", "son", "tur"), a)) for a in ar]}


def test_gecerli_kayit_siralanir_ve_ham_metin_eklenir():
    t = dogrula(kayit((17, 23, "sehir"), (0, 6, "pozisyon")), M)
    assert [(a["ham"], a["tur"], a["kaynak"]) for a in t] == [("Garson", "pozisyon", "elle"), ("Ankara", "sehir", "elle")]


@pytest.mark.parametrize("k", [kayit((0, 6, "pozisyon"), (3, 9, "sehir")), kayit((0, 999, "sehir")),
                               kayit((0, 6, "bilinmeyen")), kayit(durum="baska"), {"id": "yok", "durum": "tamam"}])
def test_gecersiz_kayit_reddedilir(k):
    with pytest.raises(ValueError):
        dogrula(k, M)
