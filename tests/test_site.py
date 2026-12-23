"""Kaynak kartı alanlarının normalizasyonu, iş yeri birleştirme kuralı ve İngilizce tercih kapsamı."""
from src.db.veritabani import yer_birlestir
from src.normalize.site import site_bilgisi
from src.rules.kurallar_en import deneyim_bul


def test_isbul_karti():
    b = site_bilgisi({"city": "İstanbul Avrupa", "district": "Bayrampaşa", "salary": "40000 - 45000",
                      "work_type": "Tam Zamanlı"})
    assert b["sehirler"] == ["İstanbul"] and b["ilce"] == "Bayrampaşa"
    assert b["maas"]["min"] == 40000 and b["maas"]["max"] == 45000 and b["maas"]["para"] == "TRY"
    assert b["uzaktan"] is None


def test_location_dizgesi_ve_uzaktan():
    assert site_bilgisi({"location": "London, UK", "remote": False}, "en")["sehirler"] == ["London"]
    b = site_bilgisi({"location": "Worldwide", "remote": True}, "en")
    assert b["sehirler"] == [] and b["uzaktan"] is True
    assert site_bilgisi({"location": "Ankara, Keçiören"})["sehirler"] == ["Ankara"]


def test_akla_yatmayan_maas_atilir():
    assert site_bilgisi({"salary": "$35,3k- $52k"}, "en")["maas"] is None


def test_yer_birlestir_kart_oncelikli():
    # metindeki "İzmir limanına sevkiyat" iş yeri değildir; kartta Denizli var
    assert yer_birlestir(["Denizli", "İzmir"], ["Denizli"], None) == [("Denizli", "kart")]
    # kartta şehir yoksa metin; metindeki UZAKTAN, kart bayrağı yoksa korunur
    assert yer_birlestir(["Berlin", "UZAKTAN"], [], None) == [("Berlin", "metin"), ("UZAKTAN", "metin")]
    # kart açıkça uzaktan değil diyorsa metindeki "remote" anması iş yerine eklenmez
    assert yer_birlestir(["UZAKTAN"], ["Munich"], False) == [("Munich", "kart")]


def test_en_sona_eklenen_tercih_tum_maddeyi_kapsar():
    m = "Writer\n\nQualifications\n- 2 to 4 years of professional, non-academic writing experience preferred\n"
    assert [d["nitelik"] for d in deneyim_bul(m)] == ["tercih"]
    m2 = "Dev\n\nRequirements\n- 5+ years of experience required, Kubernetes knowledge preferred\n"
    assert [d["nitelik"] for d in deneyim_bul(m2)] == ["istenen"]


def test_en_liste_giris_satiri():
    m = ("Manager\n\nWhat we would love to see\nIdeally, in this role you will have the following:\n"
         "- 5+ years of B2G experience\n")
    assert [d["nitelik"] for d in deneyim_bul(m)] == ["tercih"]


def test_egitim_ve_diger_kart_alanlari():
    b = site_bilgisi({"education_level": "Lise", "sector": "Gıda", "vacancy_count": 3, "expires_at": "2027-01-03T07:55:20Z"})
    assert (b["egitim"], b["sektor"], b["kontenjan"], b["bitis"]) == ("Lise", "Gıda", 3, "2027-01-03")


def test_maas_donemi():
    m = site_bilgisi({"salary_min": 5000, "salary_max": 6000, "currency": "EUR", "salary_period": "monthly"}, "en")["maas"]
    assert m["tip"] == "aylik" and m["para"] == "EUR"
    assert site_bilgisi({"salary_min": 170000, "salary_max": 235000, "currency": "USD"}, "en")["maas"]["tip"] == "yillik"


def test_calisma_sekli_ortak_ad():
    from src.normalize.site import calisma_normalize as c
    assert [c(x) for x in ("Part Time", ["Full Time"], "full_time", "freelance", ["Contract"], "Staj", "Diğer Çalışma Şekilleri", None)] == \
        ["Yarı Zamanlı", "Tam Zamanlı", "Tam Zamanlı", "Freelance", "Sözleşmeli", "Staj", None, None]
