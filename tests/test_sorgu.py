from src.sorgu import sorgu_coz


def test_oneri_sorgusu():
    f = sorgu_coz("İstanbul'da en az 2 yıl Python isteyen ilanlar")
    assert f["sehirler"] == ["İstanbul"] and f["deneyim"] == 2
    assert f["deneyim_modu"] == "en_az_isteyen" and f["beceriler"] == ["Python"]


def test_pozisyon_ve_uygunluk():
    f = sorgu_coz("Ankara'da Excel bilen muhasebe ilanları")
    assert f["pozisyon"] == "muhasebe" and f["beceriler"] == ["Excel"]
    f = sorgu_coz("1 yıllık deneyimime uygun İzmir ilanları")
    assert f["deneyim_modu"] == "bana_uygun" and f["sehirler"] == ["İzmir"]
    assert sorgu_coz("40.000 TL üzeri maaşlı ilanlar")["maas_min"] == 40000


import pytest  # noqa: E402
import yaml  # noqa: E402

from src.common.metin import KOK  # noqa: E402

_SETLER = [t for ad in ("sorgu_testi", "sorgu_testi_2", "sorgu_testi_3")
           for t in yaml.safe_load((KOK / f"data/gold/{ad}.yaml").read_text(encoding="utf-8"))["sorgular"]]


@pytest.mark.parametrize("t", _SETLER, ids=[t["q"][:40] for t in _SETLER])
def test_bilesik_sorgular(t):
    import sys
    sys.path.insert(0, str(KOK / "scripts"))
    from sorgu_testi import ALANLAR, norm
    f = sorgu_coz(t["q"])
    for a in ALANLAR:
        assert norm(a, f.get(a)) == norm(a, t["beklenen"].get(a)), a


def test_kart_alanlari_sorguda():
    """Eğitim ve çalışma şekli (ilan kartından süzülür); pozisyonla karışmaz."""
    f = sorgu_coz("lise veya ön lisans mezunu, yarı zamanlı garson ilanları")
    assert f["egitim"] == ["Lise", "Ön Lisans"] and f["calisma"] == ["Yarı Zamanlı"] and f["pozisyonlar"] == ["garson"]
    assert sorgu_coz("en az lisans mezunu muhasebe uzmanı")["egitim"][0] == "Lisans"
    assert sorgu_coz("lise mezunuyum, Ankara'da iş")["egitim"] == ["İlköğretim", "Lise"]
    assert sorgu_coz("part time olmayan barista")["haric_calisma"] == ["Yarı Zamanlı"]
    assert "egitim" not in sorgu_coz("yeni mezun muhasebeci") and "calisma" not in sorgu_coz("stajyer muhasebeci ilanları")
