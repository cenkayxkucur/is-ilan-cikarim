"""Ajan yanıtında bağlantılar yalnız veritabanından gelir."""
from src.rag.ajan import _baglanti_ekle

I = {"isbul_1": {"url": "https://www.isbul.net/is-ilani/x-1", "kaynak": "isbul.net"}}


def test_uydurma_baglanti_silinir_gercegi_eklenir():
    y = _baglanti_ekle("2 ilan bulundu.\n[isbul_1] Şoför · Konya · 40.000 TRY [git](https://uydurma.example/1)\n"
                       "[https://isbul.net/isbul_1](https://isbul.net/isbul_1) — kaynak: isbul\n\nİlanlar: [isbul_1](https://a.b/1)", I)
    assert "uydurma" not in y and "a.b" not in y and y.count("https://") == 1 and y.count("isbul_1]") == 1
    assert "[isbul_1] Şoför · Konya · 40.000 TRY" in y and "[ilana git](https://www.isbul.net/is-ilani/x-1) (isbul.net)" in y


def test_bilinmeyen_kimlige_baglanti_eklenmez():
    assert _baglanti_ekle("[isbul_9] Garson", I) == "[isbul_9] Garson"
