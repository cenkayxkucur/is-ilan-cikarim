"""Test altın kümesini tamamlar (50 ilan).

Süreç (raporda 'Etiketleme' başlığında anlatılır):
  * İlk 11 ilan kullanıcı (proje sahibi) tarafından app/etiketle.py ile etiketlendi.
    Ham hali data/gold/test_kullanici_ham.jsonl dosyasında DEĞİŞTİRİLMEDEN saklanır.
  * Bu 11 ilan kılavuza göre UZLAŞTIRILDI (adjudication): yumuşak beceriler, yaş,
    askerlik, görev cümleleri beceri alanından çıkarıldı; sayısız 'deneyimli' ifadesi
    deneyim değeri almaz (kılavuz). Pozisyon ve şehir kararları kullanıcıdan aynen alındı.
  * Kalan 39 ilan Claude (LLM asistan) tarafından aynı kılavuza göre, sistem
    çıktılarına bakmadan, yalnız ilan metni okunarak etiketlendi.
Not: kural sistemi geliştirme kümesine bakılarak yazıldı; test ilanları kural
geliştirme sırasında görülmedi.
"""
import json
import shutil
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
GOLD = KOK / "data" / "gold"


def m(mn, mx=None, para="TRY", tip=None):
    return {"min": float(mn), "max": float(mx if mx is not None else mn), "para": para, "tip": tip}


ASGARI = {"min": None, "max": None, "para": "TRY", "tip": None, "asgari": True}

# (id, pozisyon, sehir, istenen, tercih, beceriler_ham, maas, not)
KULLANICI_UZLASI = [
    ("isbul_101100", "Stajyer", [], None, None, "", None,
     "uzlaşı: yumuşak beceriler çıkarıldı"),
    ("isbul_102126", "Dağıtım Şoförü", [], 2.0, None, "B sınıfı ehliyet", None,
     "uzlaşı: yumuşak beceriler çıkarıldı"),
    ("isbul_102229", "Makine ve Elektrik Personeli", [], None, None,
     "elektrik tesisatı, gemi adamı cüzdanı", None,
     "uzlaşı: 'deneyimli veya yetiştirilmek üzere' sayı içermez -> deneyim boş; görev cümleleri beceri değil"),
    ("isbul_100919", "Eksantrik Pres Operatörü", [], 5.0, None,
     "eksantrik pres, kalıp sökme, kalıp bağlama, sac sürme", None,
     "uzlaşı: beceriler kısa adlara indirildi"),
    ("isbul_101131", "Mağaza Personeli ve Temizlik Elemanı", [], None, None,
     "bilgisayar, satış, pazarlama", None,
     "uzlaşı: cümle halindeki beceriler parçalandı; cinsiyet beceri değil"),
    ("isbul_100962", "Mobilya Boya Ustası", [], None, None, "", None,
     "uzlaşı: pozisyon adı beceri değil"),
    ("isbul_102405", "Telefon Anketörü", ["UZAKTAN"], None, None, "", None,
     "kullanıcı notu: anket başı ücret, tutar yok"),
    ("isbul_100797", "Fotoğrafçıya", [], None, None, "", None,
     "uzlaşı: 'eğitime açık' yumuşak; 3 aylık eğitim deneyim değil"),
    ("isbul_102473", "Matbaa Kesim Ustası", [], None, None,
     "B sınıfı ehliyet, kazanlı kesim makinesi", None,
     "uzlaşı: yaş ve askerlik beceri değil"),
    ("isbul_100986", "Overlok ve Düz Makine Ustası", ["İstanbul"], None, None,
     "overlok makinesi, düz dikiş makinesi", None,
     "uzlaşı: yumuşak beceriler çıkarıldı; Dudullu -> İstanbul"),
    ("isbul_101080", "İmalat Ustası Mühendis", [], None, None, "", None,
     "uzlaşı: 'optimo endüstri' firma adı; 'yönetim' genel beceri"),
]

CLAUDE = [
    ("isbul_101022", "Satış Temsilcisi", [], None, None, "", None,
     "'12 YILDIR' şirketin süresi"),
    ("isbul_101892", "Yönetici Asistanı", [], None, None, "", None, ""),
    ("isbul_101153", "Mağaza Satış Personeli", [], None, None, "", None,
     "MAAŞ+PRİM tutarsız"),
    ("isbul_100877", "E-Ticaret", [], None, None,
     "e-ticaret, trendyol, çiçeksepeti, baybox", None, ""),
    ("isbul_100790", "Özel Sekreter", [], None, None, "MS Office", m(60000, tip="net"),
     "'uzaktan destek vererek' açık uzaktan çalışma ifadesi değil -> şehir boş (belirsiz)"),
    ("isbul_100757", "Depo Elemanı", [], None, None, "stok takibi", None, ""),
    ("isbul_100710", "Türkiye Kurumsal ve Bağışçı İlişkileri Sorumlusu", [], None, None,
     "Türkçe, Outlook, Microsoft Teams, Word, Excel, PowerPoint, OneDrive, resmi yazışma", None,
     "'Türkiye'deki' il değil"),
    ("isbul_100627", "Maden Mühendisi", ["Ankara"], None, None,
     "daimi nezaretçilik sertifikası, açık ocak işletmeciliği, patlatma, maden mevzuatı, "
     "iş sağlığı ve güvenliği, üretim planlaması, MS Office, B sınıfı ehliyet, AutoCAD", None, ""),
    ("isbul_101168", "Üretim Personeli", [], None, None, "", None,
     "'Bingöl Caddesi' cadde adı, il değil (tuzak örnek)"),
    ("isbul_102538", "Danışma Gözetim Personeli", ["İstanbul"], None, None, "", m(38000),
     "Hadımköy -> İstanbul"),
    ("isbul_102261", "Saha Satış Temsilcisi", [], None, None, "", m(60000),
     "'aylık 60 bin TL bulan maaş ortalaması' (belirsiz); 'şehir dışından gelecek' il değil"),
    ("isbul_100676", "Çağrı Merkezi Tahsilat Uzmanı", [], 0.5, None,
     "THOS, YTS, İZCİ, OPTİMA, İCRAMATİK, icra takibi", None,
     "'uzaktan çalışma bulunmamaktadır' -> UZAKTAN DEĞİL (olumsuzluk tuzağı)"),
    ("isbul_101182", "Mobilya İmalat Ustası", [], None, None, "", None,
     "'Organize Sanayi' il değil"),
    ("isbul_102394", "Saha Satış Personeli", [], None, None, "", None, "sabit maaş tutarsız"),
    ("isbul_102149", "KDV İade Elemanı", ["İstanbul"], 1.0, None,
     "KDV iadesi, muhasebe, vergi mevzuatı, internet vergi dairesi, MS Office, Excel", None,
     "'1-2 yıl deneyimli veya ... geliştirmek isteyen' (belirsiz, alt sınır alındı); '2 yıl tecilli' deneyim değil"),
    ("isbul_101941", "Yönetici Asistanı", [], None, None,
     "Excel, MS Office, satın alma, ön muhasebe", None, ""),
    ("isbul_101081", "Raf Montaj Elemanı", ["Konya"], None, None,
     "SRC 4, C sınıfı ehliyet, psikoteknik, dijital takograf kartı", m(35000, 40000),
     "belgeye göre değişen iki maaş -> aralık"),
    ("isbul_100861", "Bireysel Satış Temsilcisi", [], None, None,
     "IP kamera, alarm sistemleri", None, "ürün bilgisi görev tanımında"),
    ("isbul_102424", "Yaşlı Bakım Personeli", ["İstanbul"], None, 1.0,
     "yaşlı bakımı sertifikası", None, "'Tercihen en az 1 yıl' -> tercih"),
    ("isbul_102488", "Garson ve Komi", [], None, None, "", m(2000, 3000, para=None),
     "para birimi 'USD-EURO-TL' belirsiz"),
    ("isbul_101220", "Muhasebe Elemanı", ["Tekirdağ"], 1.0, None,
     "Mikro, Logo, cari hesap takibi, çek senet takibi", m(44500, tip="net"), "'en az bir yıl'"),
    ("isbul_101096", "A Sınıfı İş Güvenliği Uzmanı", ["İstanbul"], None, None,
     "A sınıfı iş güvenliği uzmanlığı belgesi, iş sağlığı ve güvenliği, MS Office", None, ""),
    ("isbul_100975", "Yönetmen Asistanı", ["Adana"], None, None, "", None, "yaş beceri değil"),
    ("isbul_100772", "Pazarlama Sorumlusu", [], None, None, "satış, pazarlama", None, ""),
    ("isbul_100898", "CNC Freze Operatörü", ["Ankara"], None, None,
     "CNC freze, teknik resim, takım sıfırlama", None, "'Ankara merkezli' + Ankara ilçeleri"),
    ("isbul_102146", "Tanker Şoförü", ["Mersin"], 3.0, None,
     "CE sınıfı ehliyet, SRC 5, ADR, psikoteknik, takograf", m(42000, tip="net"),
     "'en az üç yıl' (sözcükle sayı)"),
    ("isbul_102087", "Satış Danışmanı", [], None, None, "", None, ""),
    ("isbul_100670", "Ön Muhasebe ve Depo Takip Elemanı", ["İstanbul"], None, None,
     "ön muhasebe, stok takibi, cari hesap takibi, fatura takibi", None, "Sultangazi -> İstanbul"),
    ("isbul_100603", "Çırak", ["Konya"], None, None, "", None, "'Konya'da ikamet eden'"),
    ("isbul_101000", None, [], None, None, "", None,
     "başlık firma adı; pozisyon metinde açık değil ('şoförlüğü iyi')"),
    ("isbul_101209", "AI Video Üretim Operatörü ve Ofis Koordinatörü", [], None, None,
     "MS Office", None, "'Deneyim şartı aranmamaktadır' -> boş"),
    ("isbul_100697", "Bölge Müdürü", ["Ankara"], 5.0, None,
     "Nebim V3, MS Office, B sınıfı ehliyet", None, ""),
    ("isbul_100782", "Atık Yağ Toplama Şoförü", ["Antalya"], None, None,
     "B sınıfı ehliyet, D sınıfı ehliyet, E sınıfı ehliyet, SRC 5, psikoteknik", None,
     "'İstanbul merkezli' firma -> iş yeri Antalya; '20 yılı aşkın' şirket"),
    ("isbul_100647", "Jeoloji ve Jeofizik Mühendisi", [], None, None,
     "zemin etüdü, sondaj", None, ""),
    ("isbul_102401", "Sosyal Medya Uzmanı", [], None, None,
     "sosyal medya yönetimi, satış, pazarlama", None, "başlık firma adı; tecrübe tercih ama sayı yok"),
    ("isbul_101089", "Satış Danışmanı", [], None, None, "", None, ""),
    ("isbul_100916", "Kuyumcu Satış Danışmanı", ["İstanbul"], None, None, "", None, "Avcılar -> İstanbul"),
    ("isbul_101215", "Call Center", [], None, None, "", None, ""),
    ("isbul_102138", "Yapay Zekâ Uzmanı", [], None, None,
     "yapay zeka, ChatGPT, Claude, Gemini, Midjourney, prompt engineering, API entegrasyonu, "
     "AI agents, Python, n8n, Make", None, "metin site tarafından kesilmiş"),
]


def kayit(t, kaynak):
    id_, poz, sehir, ist, ter, bec, maas, not_ = t
    return {"id": id_, "pozisyon": poz, "sehir": sehir, "deneyim_istenen": ist,
            "deneyim_tercih": ter, "beceriler_ham": bec,
            "beceriler": [b.strip() for b in bec.split(",") if b.strip()],
            "maas": maas, "not": f"{kaynak}; {not_}".rstrip("; "), "etiketleyen": kaynak}


def main():
    ham = GOLD / "test_kullanici_ham.jsonl"
    if not ham.exists():
        shutil.copy(GOLD / "test.jsonl", ham)
    kullanici_id = {json.loads(l)["id"] for l in ham.read_text(encoding="utf-8").rstrip("\n").split("\n") if l}
    assert kullanici_id == {t[0] for t in KULLANICI_UZLASI}, "kullanıcı etiket kümesi değişmiş"

    ilanlar = [json.loads(l) for l in (KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").rstrip("\n").split("\n")]
    test_id = [d["id"] for d in ilanlar if d["kume"] == "test"]
    kayitlar = {t[0]: kayit(t, "kullanıcı+uzlaşı") for t in KULLANICI_UZLASI}
    kayitlar |= {t[0]: kayit(t, "claude") for t in CLAUDE}
    assert set(kayitlar) == set(test_id), set(test_id) ^ set(kayitlar)
    with open(GOLD / "test.jsonl", "w", encoding="utf-8") as f:
        for i in test_id:
            f.write(json.dumps(kayitlar[i], ensure_ascii=False) + "\n")
    print(f"{len(kayitlar)} test etiketi yazıldı ({len(KULLANICI_UZLASI)} kullanıcı+uzlaşı, {len(CLAUDE)} claude)")


if __name__ == "__main__":
    main()
