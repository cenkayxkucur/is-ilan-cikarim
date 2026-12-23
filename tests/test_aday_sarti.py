"""Aday şartı ifadeleri: öneri aralığı ve alt tür."""
import pytest

from src.normalize.aday_sarti import sart_araliklari, sart_turu


@pytest.mark.parametrize("metin,beklenen", [
    ("Askerlik hizmetini tamamlamış, SEYAHAT ENGELİ OLMAYAN", [("Askerlik hizmetini tamamlamış", "Askerlik"), ("SEYAHAT ENGELİ OLMAYAN", "Seyahat")]),
    ("Vardiyalı çalışma düzenine uyum sağlayabilecek", [("Vardiyalı çalışma düzenine uyum sağlayabilecek", "Vardiya / esnek saat")]),
    ("Adli sicil kaydı temiz, sigara kullanmayan", [("Adli sicil kaydı temiz", "Sağlık / sabıka"), ("sigara kullanmayan", "Sigara")]),
    ("Engelli personel alınacaktır", [("Engelli personel", "Engelli kontenjanı")]),
    ("Servis ve yol ücreti var. Yemek servisi, seyahat sektörü, esnek çalışma saatleri", []),
])
def test_sart(metin, beklenen):
    assert [(metin[b:s], sart_turu(metin[b:s])) for b, s in sart_araliklari(metin)] == beklenen


def test_cinsiyet_ve_yas():
    f = lambda m: [(m[b:s], sart_turu(m[b:s])) for b, s in sart_araliklari(m)]  # noqa: E731
    assert f("Bayan çalışma arkadaşı, 25-35 yaş arası") == [("Bayan", "Cinsiyet"), ("25-35 yaş arası", "Yaş")]
    assert f("Bay / Bayan personel, erkek adaylar için") == []


def test_suresiz_deneyim():
    from src.normalize.aday_sarti import tecrube_araliklari, tecrube_normalize
    f = lambda m: [m[b:s] for b, s in tecrube_araliklari(m)]  # noqa: E731
    assert f("Aranan Nitelikler Aktif saha satışında deneyimli") == ["Aktif saha satışında deneyimli"]
    assert f("en az 3 yıl deneyimli") == [] and tecrube_normalize("Deneyim şartı aranmamaktadır") == "deneyim şart değil"
