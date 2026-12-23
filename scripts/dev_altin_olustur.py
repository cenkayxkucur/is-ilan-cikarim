"""Geliştirme (dev) kümesi altın etiketleri — GELİŞTİRİCİ tarafından, etiketleme kılavuzuna göre.

Bu küme yalnızca kural iyileştirme ve GLiNER etiket/eşik seçimi için kullanılır.
Test kümesi (50 ilan) ayrı ve bağımsız olarak etiketlenir (app/etiketle.py).
Çıktı: data/gold/dev.jsonl
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.normalize.normal import beceri_kumesi  # noqa: E402

T = "TRY"
DEV = [
    # id, pozisyon, sehir, den_ist, den_ter, beceriler_ham, maas
    ("isbul_100982", "Ön Muhasebe Personeli", [], None, None, "ön muhasebe, Netsis, Panorama, ofis programları, Excel", None),
    ("isbul_100835", "Türkçe Öğretmeni", [], None, None, "", None),
    ("isbul_101870", "Asistan", [], None, None, "", None),
    ("isbul_102136", "Kamyon Şoförü", [], 2, None, "C sınıfı ehliyet, SRC, psikoteknik", None),
    ("isbul_102113", "Elektrik-Elektronik Mühendisi", ["İzmir"], 1, None,
     "B sınıfı ehliyet, Microsoft Office, elektrik tesisatı, topraklama ölçümü, periyodik kontrol", None),
    ("isbul_102423", "Sosyal Hizmet Uzmanı", ["İstanbul"], None, 2, "vaka yönetimi", None),
    ("isbul_101212", "CNC Tezgah Operatörü", ["Ankara"], None, None, "CNC, teknik resim, ustalık belgesi", None),
    ("isbul_102244", "Lojistik Eleman", [], None, None, "gemi adamı belgesi", None),
    ("isbul_102543", "İhracat ve Yurtiçi Satış Uzmanı", ["İstanbul"], 3, None,
     "İngilizce, MS Office, Excel, dış ticaret", None),
    ("isbul_102233", "Genel İşçi", [], None, None, "", None),
    ("isbul_100694", "Muhasebe Elemanı", [], None, None,
     "genel muhasebe, e-fatura, bordrolama, SGK işlemleri, puantaj, beyanname hazırlama", None),
    ("isbul_100686", "Yönetici Asistanı", [], None, None, "", None),
    ("isbul_102561", "Meta Reklam Uzmanı", [], None, None, "Meta Ads Manager, A/B testi, dönüşüm takibi", None),
    ("isbul_102100", "Sigorta Acentesi Teknik Personeli", ["İstanbul"], None, None, "Segem sertifikası", None),
    ("isbul_101107", "TikTok'ta Satış Yapacak Eleman", [], None, None, "", None),
    ("isbul_100677", "Ön Muhasebe Personeli", ["Ankara"], None, None,
     "bilgisayar kullanımı, Excel, ofis programları, veri girişi", None),
    ("isbul_100620", "Pompacı", [], None, None, "", None),
    ("isbul_101171", "Ofis Görevlisi", [], None, None, "", None),
    ("isbul_100626", "Dağıtım Elemanı Şoför", [], None, None, "", None),
    ("isbul_102396", "Masöz", ["Aydın"], None, None, "masöz belgesi",
     {"min": 60000.0, "max": 140000.0, "para": T, "tip": None}),
    ("isbul_100915", "Kasiyer", [], None, None, "", None),
    ("isbul_102196", "Sevkiyat Şoförü", ["Kocaeli"], None, None,
     "B sınıfı ehliyet, C sınıfı ehliyet, SRC, psikoteknik", None),
    ("isbul_102453", "Muhasebe Elemanı", [], 2, None, "Luca, Outlook, MS Office, e-fatura, cari hesap takibi", None),
    ("isbul_100796", "Çay Kahve ve Temizlik Elemanı", ["İstanbul"], None, None, "", None),
    ("isbul_100932", "Çağrı Merkezi", ["Hatay"], None, None, "MS Office, CRM, bilgisayar kullanımı", None),
]

yol = KOK / "data" / "gold" / "dev.jsonl"
yol.parent.mkdir(parents=True, exist_ok=True)
with yol.open("w", encoding="utf-8") as f:
    for i, poz, seh, di, dt, bh, maas in DEV:
        parcalar = [p.strip() for p in bh.split(",") if p.strip()]
        f.write(json.dumps({
            "id": i, "pozisyon": poz, "sehir": seh, "deneyim_istenen": di, "deneyim_tercih": dt,
            "beceriler_ham": bh, "beceriler": sorted({b for p in parcalar for b in beceri_kumesi(p)}),
            "maas": maas, "not": "geliştirici etiketi"}, ensure_ascii=False) + "\n")
print(f"{len(DEV)} dev etiketi yazıldı -> {yol}")
