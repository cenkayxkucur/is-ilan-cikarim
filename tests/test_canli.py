from src.canli.kaynaklar import _eslesir, dil_bul


def test_dil_bul():
    assert dil_bul("Muhasebe Elemanı\n\nFirmamız için en az 2 yıl deneyimli ve Logo bilgisi olan muhasebe "
                   "elemanı aranmaktadır. Maaş ve yol ücreti verilecektir, çalışma saatleri hafta içi.") == "tr"
    en = ("Backend Engineer\n\nYou will work with our team and build services. We've got a great culture and "
          "you're the person for the job if you have experience with Python. The role is remote and you will "
          "report to the CTO. Our benefits are great for your growth and the team will support you.")
    assert dil_bul(en) == "en"


def test_yerel_suzgec():
    k = {"baslik": "Senior Python Developer", "aciklama": "Django, PostgreSQL",
         "site_alanlari": {"location": "Berlin, Germany"}}
    assert _eslesir(k, "python", "Berlin")
    assert not _eslesir(k, "java", None)
    assert not _eslesir(k, "python", "London")


def test_kota_sayaci(tmp_path, monkeypatch):
    import src.canli.kaynaklar as k
    monkeypatch.setattr(k, "ONBELLEK", tmp_path)
    assert k._kota("jooble") == 0
    k._kota("jooble", artir=True)
    k._kota("jooble", artir=True)
    assert k._kota("jooble") == 2


def test_env_yukleyici(tmp_path, monkeypatch):
    import os

    import src.common.ortam as o
    (tmp_path / ".env").write_text("# yorum\nTEST_ANAHTARI_X=abc\nBOS_ANAHTAR=\n", encoding="utf-8")
    monkeypatch.setattr(o, "ENV", tmp_path / ".env")
    monkeypatch.delenv("TEST_ANAHTARI_X", raising=False)
    o.env_yukle()
    assert os.environ["TEST_ANAHTARI_X"] == "abc" and "BOS_ANAHTAR" not in os.environ
