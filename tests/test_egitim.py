"""Eğitim seviyesi ifadeleri: aralık ve normalizasyon."""
import pytest

from src.normalize.egitim import egitim_araliklari, egitim_normalize


@pytest.mark.parametrize("metin,beklenen", [
    ("En az lise mezunu", [("lise mezunu", "Lise")]),
    ("EN AZ LİSE MEZUNU", [("LİSE MEZUNU", "Lise")]),
    ("Lisans, 2 yıllık ön lisans muhasebe", [("Lisans", "Lisans"), ("2 yıllık ön lisans", "Ön Lisans")]),
    ("Üniversitelerin İşletme bölümlerinden", [("Üniversitelerin", "Lisans")]),
    ("En az 4 yıllık fakülte (lisans) mezunu", [("4 yıllık fakülte (lisans) mezunu", "Lisans")]),
    ("Lisans Yönetimi ve lisanslama akışları", []),
])
def test_egitim(metin, beklenen):
    assert [(metin[b:s], egitim_normalize(metin[b:s])) for b, s in egitim_araliklari(metin)] == beklenen


@pytest.mark.parametrize("metin,beklenen", [
    ("Üniversitelerin İşletme, Dış Ticaret veya ilgili bölümlerinden mezun", ["İşletme", "Dış Ticaret"]),
    ("Hukuk Fakültesi mezunu", ["Hukuk"]),
    ("Şirketimizin depo ve sevkiyat bölümünde çalışacak", []),
])
def test_bolum(metin, beklenen):
    from src.normalize.egitim import bolum_araliklari
    assert [metin[b:s] for b, s in bolum_araliklari(metin)] == beklenen
