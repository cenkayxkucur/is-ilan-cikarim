"""Kural sistemi birim testleri (uydurma cümleler ve proje önerisindeki örnekler)."""
from src.rules.kurallar import DENEYIM_MERDIVEN, deneyim_bul, ozet, sehir_bul


def test_oneri_ornegi():
    o = ozet("Yazılımcı\n\nİstanbul'daki ekibimize en az 2 yıl Python deneyimli yazılımcı arıyoruz.")
    assert o["sehir"] == ["İstanbul"]
    assert o["deneyim_istenen"] == 2
    assert "Python" in o["beceriler"]
    assert o["pozisyon"] == "yazılımcı"


def test_istenen_tercih():
    o = ozet("Uzman\n\nAlanında deneyim: 5 yıl tercih edilir, 2 yıl yeterlidir.")
    assert o["deneyim_istenen"] == 2 and o["deneyim_tercih"] == 5


def test_sirket_deneyimi_istisna():
    t = "Firmamız sektörde 25 yıllık tecrübesiyle hizmet vermektedir."
    assert deneyim_bul(t) == []
    # kısa şablon (L1) istisnasız çalıştırılınca yakalar: üretken ama güvenilmez
    assert deneyim_bul(t, DENEYIM_MERDIVEN["L1"], istisna=False)


def test_egitim_suresi_istisna():
    assert deneyim_bul("4 yıllık lisans eğitimi almış, deneyimli adaylar") == []


def test_sehir_baglam():
    assert {b["deger"] for b in sehir_bul("Konum: [ostim osb / yenimahalle]")} == {"Ankara"}
    assert sehir_bul("Ahmet Aydın Bey ile görüşünüz") == []
    assert {b["deger"] for b in sehir_bul("Van'daki şubemiz için")} == {"Van"}
    assert {b["deger"] for b in sehir_bul("Gebze OSB'deki fabrikamız")} == {"Kocaeli"}


def test_maas():
    o = ozet("Garson\n\nNet maaş 35.000 TL, yemek kartı 5.000 TL.")
    assert o["maas"]["min"] == 35000
