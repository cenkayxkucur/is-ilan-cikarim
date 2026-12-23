from src.normalize.meslek import katla, sozluk_eslestir


def test_katlama():
    assert katla("Şoförü İK") == "soforu ik"


def test_turkce_ingilizce_ayni_aile():
    for u in ["Backend Developer", "Arka uç geliştirici", "Fullstack Dev", "C# Geliştirici",
              "Senior Java Developer", "Yazılım Mühendisi"]:
        assert "yazilim" in sozluk_eslestir(u), u


def test_genis_unvan_birden_cok_aile():
    assert {"yazilim", "bt_altyapi", "siber"} <= set(sozluk_eslestir("Bilgisayar Mühendisi"))


def test_mavi_yaka_ve_tam_sozcuk():
    assert set(sozluk_eslestir("Tır Şoförü")) == {"sofor"}
    assert sozluk_eslestir("javascript") == {}  # "=java" tam sözcük: javascript yakalanmaz
    assert "yazilim" not in sozluk_eslestir("Javanese translator")
