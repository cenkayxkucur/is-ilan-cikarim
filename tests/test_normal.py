"""Ortak normalizasyon katmanı birim testleri (uydurma cümleler; test kümesinden değil)."""
from src.normalize.normal import (UZAKTAN, beceri_kumesi, deneyim_degeri, maas_degeri, nitelik,
                                  pozisyon_normalize, sehir_normalize)


def test_sehir():
    assert sehir_normalize("İstanbul'daki") == "İstanbul"
    assert sehir_normalize("ankarada") == "Ankara"
    assert sehir_normalize("Kadıköy") == "İstanbul"
    assert sehir_normalize("İstanbul Avrupa") == "İstanbul"
    assert sehir_normalize("Gebze'de") == "Kocaeli"
    assert sehir_normalize("remote") == UZAKTAN
    assert sehir_normalize("Türkiye") is None


def test_beceri():
    b = beceri_kumesi("MS Excel ve Word'e hakim, Python'a ilgili, C# ve .NET Core, "
                      "B sınıfı ehliyet, İngilizce")
    assert {"Excel", "Word", "Python", "C#", ".NET", "B Sınıfı Ehliyet", "İngilizce"} <= b
    assert "Java" not in beceri_kumesi("JavaScript ve TypeScript")
    assert "JavaScript" in beceri_kumesi("JavaScript ve TypeScript")


def test_deneyim():
    assert deneyim_degeri("en az 2 yıl") == 2
    assert deneyim_degeri("2-5 yıl") == 2
    assert deneyim_degeri("6 ay") == 0.5
    assert deneyim_degeri("iki sene") == 2
    assert deneyim_degeri("3+ yıl") == 3


def test_nitelik():
    t = "Deneyim: 5 yıl tercih edilir, 2 yıl yeterlidir."
    i5, i2 = t.index("5 yıl"), t.index("2 yıl")
    assert nitelik(t, i5, i5 + 5) == "tercih"
    assert nitelik(t, i2, i2 + 5) == "istenen"
    t2 = "Tercihen 3 yıl deneyimli adaylar."
    assert nitelik(t2, t2.index("3"), t2.index("3") + 5) == "tercih"


def test_maas():
    assert maas_degeri("45.000 - 55.000 TL net") == {"min": 45000, "max": 55000,
                                                     "para": "TRY", "tip": "net"}
    assert maas_degeri("asgari ücret")["min"] == "ASGARI"
    assert maas_degeri("30 bin TL")["min"] == 30000


def test_pozisyon():
    assert pozisyon_normalize("Meta Reklam Uzmanı Aranıyor") == "meta reklam uzmanı"
    assert pozisyon_normalize("Acil Garson (Bay/Bayan) Alınacaktır") == "garson"
