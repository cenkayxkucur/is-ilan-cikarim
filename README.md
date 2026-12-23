# Türkçe İş İlanlarından Bilgi Çıkarımı

Serbest metin iş ilanlarından **pozisyon, şehir, istenen / tercih edilen deneyim, beceri ve maaş** bilgisini çıkarır, SQLite'a yazar
ve doğal dil sorgusuyla aranabilir hale getirir. İki yaklaşım karşılaştırılır: **(A)** öncül / şablon / devam yapısında kural
tabanlı sistem, **(B)** Hugging Face NER modelleri (BERTurk-NER ve GLiNER). **(C)** hibrit ikisini alan bazında birleştirir.

BLM5212 Doğal Dil İşlemeye Giriş dönem projesi · Cenkay Kucur, Umut Konmuş · 🎬 [Tanıtım videosu](https://youtu.be/1MSK_aVaLY4)

![Bileşik sorguyla arama](docs/rapor/ekran/07_arama_bilesik_tr.png)

## Hızlı başlangıç

Gereksinim: Windows ya da Linux, [Git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/). Python 3.12'yi uv kendisi kurar.

```powershell
git clone https://github.com/cenkayxkucur/is-ilan-cikarim.git
cd is-ilan-cikarim
uv sync
uv run python scripts/kurulum.py
uv run streamlit run app/Ana_Sayfa.py
```

Tarayıcıda http://localhost:8501 açılır. Veritabanı ilk kurulumda **boştur**; Ana Sayfa'da bir arama yapınca ilanlar canlı
kaynaklardan gelir. İlk aramada modeller indiği için (~3,5 GB) bekleme uzundur. API anahtarı gerekmez.

➡️ Ayrıntılı kurulum, ayarlar ve sorun giderme: **[docs/KURULUM.md](docs/KURULUM.md)** · Sayfaların kullanımı:
**[docs/ARAYUZ_REHBERI.md](docs/ARAYUZ_REHBERI.md)**

## Neler var?

| Sayfa | Komut | Adres |
|---|---|---|
| Genel uygulama: arama, ilan detayı, canlı çıkarım, değerlendirme, şablon deneyi, ajan | `uv run streamlit run app/Ana_Sayfa.py` | http://localhost:8501 |
| Test etiketleme (ölçüm için, kilitli açılır) | `uv run streamlit run app/etiketle.py --server.port 8503` | http://localhost:8503 |
| Eğitim etiketleme (metinde aralık seçerek) | `uv run python app/aralik_etiketle.py` | http://localhost:8505 |

- **Sorgu ayrıştırıcı:** "C sınıfı ehliyet ve SRC isteyen, İstanbul hariç şoför ilanları" gibi Türkçe ve İngilizce bileşik cümleler
  (ve / veya, hariç, aralık, maaş, eğitim, çalışma şekli) kural tabanlı olarak filtreye çevrilir.
- **Canlı ilanlar:** isbul.net, Arbeitnow, Remotive, RemoteOK, Jobicy, Himalayas, şirket kariyer panoları ve isteğe bağlı Jooble,
  Adzuna. Her ilanda kaynak ve tam bağlantı gösterilir; günlük denetim kapanan ilanları gizler.
- **Agentic RAG:** yerel Qwen3-4B, projenin çıkardığı veriler üzerinde araç çağırarak yanıt verir (~9 GB boş GPU belleği ister).
- **İnce ayar:** öğrencilerin etiketlediği aralıklarla GLiNER ve BERTurk eğitimi (`scripts/ince_ayar.py`).

## Sonuçlar (Türkçe test, 50 ilan, F1)

| Alan | A · Kural | B1 · BERTurk-NER | B4 · BERTurk ince ayarlı | B2+ · GLiNER+bağlam | B3 · GLiNER ince ayarlı | C · Hibrit |
|---|---|---|---|---|---|---|
| Şehir | 0,86 | 0,71 | 0,86 | **0,91** | **0,91** | 0,84 |
| Deneyim (istenen) | **0,86** | 0,00 | — | 0,71 | 0,44 | **0,86** |
| Beceri | 0,52 | — | 0,36 | 0,41 | 0,44 | **0,59** |
| Pozisyon (gevşek) | **0,89** | — | 0,85 | 0,76 | 0,86 | **0,89** |
| Maaş | **0,71** | **0,71** | — | **0,71** | 0,50 | **0,71** |
| **Makro F1** | 0,81 | 0,24 | 0,35 | 0,58 | 0,53 | **0,82** |
| **Mikro F1** | 0,70 | 0,16 | 0,58 | 0,58 | 0,62 | **0,73** |

İnce ayarlı modeller, iki öğrencinin etiketlediği 51 ilanla eğitildi. Bütün etiketleri birlikte sayan mikro F1'de ikisi de taban modelini
geçti; pozisyonda belirgin yükseldiler. Az örneği olan deneyim ve maaşta geriledikleri için, alanlara eşit ağırlık veren makro F1'de
GLiNER taban modelinin altında kaldı.

Test kümesi küçüktür; makro F1 yalnız 1 örneği olan "tercih edilen deneyim" alanını da içerir. Güven aralıkları, İngilizce sonuçlar
ve bütün tablolar: [results/tablolar](results/tablolar). Test etiketlerinin 11'i öğrenci, 39'u yapay zekâ asistanı tarafından konmuştur.

**Etiketler depoda yoktur.** P/R/F1 ölçmek ve ince ayar yapmak için kendi topladığınız ilanları iki etiketleme sayfasında sizin
etiketlemeniz gerekir: [docs/KURULUM.md, 4. bölüm](docs/KURULUM.md#4-kendi-derleminizi-oluşturmak).

## Klasörler

```
app/             Streamlit sayfaları ve iki etiketleme uygulaması
src/rules        A: kural sistemi (Sablon: öncül / şablon / devam), Türkçe ve İngilizce
src/ner          B: BERTurk-NER, GLiNER ve ince ayarlı modeller
src/normalize    ortak normalizasyon, meslek grupları, ilan kartı, eğitim ve aday şartı
src/sorgu.py     doğal dil sorgusu -> filtre
src/canli        canlı kaynaklar, ilan ekleme, günlük aktiflik denetimi
src/rag          Agentic RAG
src/eval         P/R/F1, bootstrap güven aralığı, şablon deneyi
src/db           SQLite şeması ve arama
data/dict        şehir, beceri ve meslek sözlükleri (YAML)
data/gold        sorgu test setleri; kendi altın etiketleriniz   data/egitim   kendi ince ayar etiketleriniz (depoda yok)
data/canli       canlı kaynak ayarları                      results/      tablolar ve grafikler
scripts/         kurulum, deneyler, testler                 docs/         kurulum, arayüz ve etiketleme kılavuzları
```

## Veri ve kullanım koşulları

**İlan metinleri bu depoda yoktur.** Kaynakların koşulları yeniden dağıtıma izin vermediği için yalnız sözlükler, sorgu test setleri ve
toplama kodu paylaşılır. İlanlar sitelerin izin verdiği resmi API, RSS ve kariyer panosu uçlarından alınır; LinkedIn, Indeed, Upwork, Fiverr ve
kariyer.net kullanılmaz. Toplanan metinlerde e-posta, telefon ve web adresleri maskelenir. Kaynakların şartları
[data/canli/kaynaklar.yaml](data/canli/kaynaklar.yaml) dosyasındadır; kullanmadan önce okuyun. Proje akademik ve ticari olmayan amaçlıdır.

Kodun büyük kısmı bir yapay zekâ asistanıyla (Claude Code) yazılmıştır.
