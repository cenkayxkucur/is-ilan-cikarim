from src.common.ozet import ozetle
from src.rules.kurallar_en import cikar

ILAN = ("Senior Backend Engineer (m/f/d)\n\nJoin our team in Berlin.\nRequirements\n"
        "- 5+ years of experience with Python and PostgreSQL\n- Fluent English\n"
        "Nice to have\n- 2 years of experience with Kubernetes\n"
        "We were founded 15 years ago and have offices in London, Paris and Madrid.\n"
        "Compensation: €70K – €85K")


def test_ingilizce_ozet():
    o = ozetle(cikar(ILAN))
    assert o["pozisyon"] == "senior backend engineer"
    assert o["sehir"] == ["Berlin"]                     # London/Paris/Madrid sayımı = şirket ayak izi
    assert o["deneyim_istenen"] == 5 and o["deneyim_tercih"] == 2   # 'Nice to have' başlığı
    assert {"Python", "PostgreSQL", "Kubernetes", "İngilizce"} <= set(o["beceriler"])
    assert o["maas"]["min"] == 70000 and o["maas"]["max"] == 85000 and o["maas"]["para"] == "EUR"


def test_uzaktan_olumsuzluk_ve_saatlik_maas():
    o = ozetle(cikar("Support Agent\n\nThis role isn't for you if you want a remote job.\n"
                     "Pay: $14-$20 per hour"))
    assert "UZAKTAN" not in o["sehir"]
    assert o["maas"]["min"] == 14 and o["maas"]["tip"] == "saatlik"
