# Arayüz rehberi: genel uygulama ve iki etiketleme sayfası

## Üç sayfa, üç amaç

Proje üç ayrı uygulama olarak çalışır; farklı portlarda oldukları için aynı anda açılabilirler:

| Uygulama | Komut | Adres | Amaç |
|---|---|---|---|
| Test etiketleme | `uv run streamlit run app/etiketle.py --server.port 8503` | http://localhost:8503 | **ölçüm**: 50 test ilanının doğru cevapları |
| Eğitim etiketleme | `uv run python app/aralik_etiketle.py` | http://localhost:8505 | **eğitim**: modelin öğreneceği sözcük aralıkları |
| Genel uygulama | `uv run streamlit run app/Ana_Sayfa.py` | http://localhost:8501 | arama, inceleme, değerlendirme, demo |

### İki etiketleme sayfasının farkı

| | Test etiketleme (8503) | Eğitim etiketleme (8505) |
|---|---|---|
| Sorusu | "Bu ilanın doğru cevabı ne?" | "Bu bilgi metnin **hangi sözcüklerinde** yazıyor?" |
| Nasıl etiketlenir | forma değer yazılır (şehir: Ankara) | metinde fareyle seçilip tür verilir |
| İlanlar | 50 test ilanı | 121 ilan; testten ayrı, teste çok benzeyen 4 ilan çıkarıldı |
| Sınıflar | pozisyon, şehir, deneyim (istenen/tercih), beceri, maaş | bunlara ek olarak eğitim, bölüm, aday şartı, süresiz deneyim |
| Sistem önerisi | **gösterilmez**: etiketleyeni etkiler, skoru şişirir | **gösterilir** (kesik çizgi): işi hızlandırır, etiketleyen düzeltir |
| İlan kartı | gösterilmez; etiket yalnız metne dayanır | bilgi olarak gösterilir; buradan etiket verilmez |
| Nerede kullanılır | P/R/F1 tabloları | GLiNER ve BERTurk ince ayarı |
| Kayıt | `data/gold/test.jsonl`; sayfa kilitli açılır | `data/egitim/etiketler_<kişi>.json`; her değişiklikte kendiliğinden |
| Teknoloji | Streamlit formu | küçük Python sunucusu + HTML; Streamlit metinde fareyle seçimi desteklemez |

İkisinin ayrı olması zorunludur: model, ölçüleceği ilanları eğitimde görürse skor gerçek başarıyı göstermez.

## 1. Etiketleme sayfaları

### 1.1 Test etiketleme (http://localhost:8503)

**Ne zaman açılır:** test ilanlarına altın etiket girmek ya da girilmiş bir etiketi düzeltmek için.

**Sol kenar çubuğu**

- **İlerleme çubuğu:** etiketlenen ilan sayısı / 50.
- **İlan seçici:** ilanlar sıra numarası ve başlığıyla listelenir; ✅ etiketli, ⬜ etiketsiz. Uygulama ilk açıldığında
  ilk etiketsiz ilandan başlar.
- **Etiketleme kılavuzu:** `docs/etiketleme_kilavuzu.md` dosyasının tamamı; her alanın neyi kapsayıp neyi
  kapsamadığı (ör. şirketin kendi deneyimi deneyim değildir; yumuşak beceriler beceri değildir).

**Orta alan (ilan metni):** başlık ve ilanın açıklaması, kaydırılabilir bir kutuda. Yalnız metin gösterilir; sitenin
şehir, maaş gibi form alanları bilerek gösterilmez, çünkü altın etiket yalnız metne dayanır.

**Sağ alan (etiket formu)**

| Alan | Ne girilir |
|---|---|
| Pozisyon | ilanın asıl unvanı, gürültüsüz ("Dağıtım Şoförü") |
| Şehir | metinde **iş yeri olarak** geçen il(ler); listeden seçilir, uzaktan iş için `UZAKTAN` |
| Deneyim — istenen / tercih (yıl) | sayı; "5 yıl tercih edilir, 2 yıl yeterlidir" → istenen 2, tercih 5; ay için ondalık (6 ay = 0,5) |
| Beceriler | virgülle ayrılmış liste; formun altında sistemin bunları nasıl normalize edeceği anında gösterilir ("MS Excel" → Excel) |
| Maaş | asgari ücret kutusu ya da en az / en çok tutar, para birimi (TRY, USD, EUR), tip (net, brüt, belirsiz) |
| Not | kararsız kalınan durum; raporda belirsiz örnek olarak kullanılır |

**"Kaydet ve sonraki"** etiketi dosyaya yazar ve bir sonraki ilana geçer. Form (`st.form`) kullanıldığı için her
tuş vuruşunda sayfa yeniden çalışmaz; yalnız kaydedince yazılır.

> Test etiketleri değerlendirmeden önce dondurulmuştur. Bu yüzden sayfa **kilitli** açılır ve Kaydet düğmesi çalışmaz; bilinçli bir
> düzeltme için kenar çubuğundaki "Düzenlemeye izin ver" anahtarı açılır.

### 1.2 Eğitim etiketleme (http://localhost:8505)

**Ne zaman açılır:** GLiNER ve BERTurk'ü kendi verimizle eğitmek için metindeki ifadeleri işaretlerken.

- **Üst çubuk:** etiketleyen seçimi (kişi başına ayrı kayıt), ilerleme ve ilan listesi (✓ tamam, … taslak, ○ yeni).
- **İlan kartı:** API'nin verdiği şirket, şehir, ilçe, maaş, çalışma şekli, pozisyon, sektör, tecrübe, eğitim, kişi sayısı ve
  tarihler. Asıl ilan sitede açılabilir ya da her ilanda yan pencerede otomatik açılır.
- **İlan metni:** fareyle seçilen ifade sözcük sınırına oturtulur, sondaki ek ayıklanır ("Planı'na" → "Planı"); tür fareyle ya da
  tuşla verilir. Etikete tıklanınca türü değişir ya da silinir.
- **Düğmeler:** Tamam ve sonraki (Enter), Atla, Geri al (Ctrl+Z), Tüm etiketleri sil, Önerilere dön, Yeni sınıf önerileri.

| Tuş | Sınıf | Örnek |
|---|---|---|
| 1 | Pozisyon | "Depo Sevkiyat Elemanı" |
| 2 | Şehir | "Silivri", "uzaktan çalışma" |
| 3 / 4 | Deneyim (istenen / tercih) | "3 yıl", "tercihen 5 yıl"daki süre |
| 5 | Beceri | "Excel", "B sınıfı ehliyet", "genel muhasebe" |
| 6 | Maaş | "35.000 - 40.000 TL" |
| 7 | Eğitim | "lise mezunu", "ön lisans" |
| 8 | Aday şartı | "askerlik hizmetini tamamlamış", "seyahat engeli olmayan", "bayan", "25-35 yaş arası" |
| 9 | Deneyim (süresiz) | "saha satışında deneyimli", "deneyim şartı aranmaz" |
| 0 | Bölüm | "İşletme", "İktisat" |

7, 8, 9 ve 0 numaralı sınıfların test kümesinde karşılığı yoktur; bu yüzden P/R/F1 tablosunda yer almazlar.

## 2. Genel uygulama (http://localhost:8501)

Sol kenar çubuğunun üstündeki menüden sayfalar arasında geçilir: Ana Sayfa, İlan Detayı, Canlı Çıkarım,
Değerlendirme, Şablon Deneyi, Ajan (Agentic RAG). Uygulama açıldığında son aktiflik denetiminin üzerinden 24 saat
geçmişse günlük denetim arka planda kendiliğinden başlar.

### 2.1 Ana Sayfa: arama

**Ne zaman:** ilan aramak, bileşik sorgunun nasıl yorumlandığını göstermek, güncel ilan getirmek için.

**Sorgu kutusu ("Ne arıyorsunuz?").** Türkçe ya da İngilizce bir cümle yazılır, örneğin "C sınıfı ehliyet ve SRC
isteyen, İstanbul hariç şoför ilanları". Cümle, projenin kural tabanlı sorgu ayrıştırıcısıyla filtrelere çevrilir
ve **Sorgunun yorumu** satırında gösterilir: yer, hariç yer, pozisyon, beceri grupları (VE / VEYA), deneyim aralığı,
maaş alt sınırı, ilan dili, eğitim seviyesi ("lise mezunu") ve çalışma şekli ("yarı zamanlı"). Cümleden hiçbir koşul çıkmazsa tam metin aramasına (FTS5) düşülür. Kutunun altında
örnek sorgular yazar.

**Kenar çubuğu ayarları**

| Ayar | Etkisi |
|---|---|
| Çıkarım yöntemi | aramanın hangi yöntemin çıkardığı alanlar üzerinde yapılacağı: A · Kural, B2+ · GLiNER+bağlam, B2 · GLiNER, B1 · BERTurk-NER, C · Hibrit. Aynı sorgu yöntem değiştirilince farklı sonuç verebilir; yöntem farkını arama düzeyinde göstermenin yolu budur |
| İlan dili | Tümü / Türkçe / İngilizce |
| Benzer pozisyonları da göster | açıkken pozisyon araması meslek ailesine genişler ("backend developer" → fullstack, Java geliştirici, yazılım mühendisi); kapalıyken yalnız unvan eşleşmesi |
| İlan kartı filtreleri | eğitim seviyesi, çalışma şekli, tecrübe, sektör. Sorgu cümlesiyle birlikte de çalışır; seçim yapılınca o bilgiyi vermeyen ilanlar gelmez |
| Elle filtre | şehir, beceri (ve "Becerilerin hepsi (VE)" anahtarı), deneyim filtresi ve kaydırıcısı (0–15 yıl), deneyim anlamı ("en az X yıl isteyen" / "X yıllık deneyime uygun"), en düşük maaş, pozisyon, meslek grubu. **Sorgu kutusu doluyken bu alanlar kapalıdır**; koşullar cümleden çözülür. Elle filtre için sorgu kutusu boşaltılır |
| Aramada canlı kaynaklardan da getir | açıkken sorgu değiştiğinde seçili kaynakların API'lerinden güncel ilan çekilir, beş yöntemle işlenir ve veritabanına eklenir; getirme raporu mavi kutuda gösterilir (kaynak başına ilan sayısı) |
| Kaynaklar | canlı getirmede kullanılacak kaynaklar (isbul.net, Arbeitnow, Remotive, RemoteOK, Jobicy, Himalayas, şirket kariyer panoları, RSS, Jooble) |
| Kapanmış (pasif) ilanları da göster | günlük denetimde kaynağında kapanmış bulunan ilanlar normalde gizlenir; açılınca kırmızı rozetle gösterilir |
| Son aktiflik denetimi | en son denetimin zamanı (bilgi) |

**Sonuç kartları.** Her ilanda: dil bayrağı, canlı rozeti (🟢), başlık; şirket, kaynak ve aktiflik durumu (✅ yayında /
⛔ kapanmış / ⏳ denetlenmedi); ilanın **tam bağlantısı**; iş yeri (ilan kartından ya da metinden, kaynağıyla birlikte),
istenen ve tercih edilen deneyim, maaş, çalışma şekli, eğitim, sektör, pozisyon, meslek grubu ve beceriler. **Detay →** düğmesi
ilanı İlan Detayı sayfasında açar. İlk 60 sonuç gösterilir.

### 2.2 İlan Detayı

**Ne zaman:** bir ilanda iki yöntemi yan yana karşılaştırmak, hata analizi yapmak, altın etiketle karşılaştırmak için.

- **İlan seçici:** bütün ilanlar; test ilanları "TEST", canlı ilanlar "🟢 canlı" etiketli. Ana Sayfa'daki Detay
  düğmesi buraya ilgili ilanla gelir.
- **Başlık bölgesi:** şirket, kaynak, küme, aktiflik durumu ve son kontrol zamanı, ilanın tam bağlantısı.
- **İlan kartı satırı:** kaynağın yapılandırılmış alanları (şehir / ilçe, uzaktan, maaş, çalışma şekli, eğitim, tecrübe, sektör, kişi sayısı, yayın bitişi). Bu alanlar
  değerlendirmede kullanılmaz; yalnız bilgi ve arama içindir.
- **Vurgu renkleri:** pozisyon (mavi), şehir (yeşil), deneyim (sarı), beceri (mor), maaş (pembe), ek unvan (turkuaz);
  `·T` işareti tercih edilen deneyimdir. Vurgunun üzerine gelince çıkarılan normalize değer görünür.
- **İki sütun:** her sütunda **Yöntem** seçimi (varsayılan solda Kural, sağda GLiNER+bağlam), yöntemin **İş Özeti**
  tablosu (pozisyon, ek unvanlar, meslek grubu, şehir, deneyim istenen/tercih, maaş, beceri etiketleri) ve renkli
  vurgulanmış ilan metni.
- **Altın etiket (elle)** açılır bölümü: test ve geliştirme ilanlarında doğru cevap; yöntem çıktısıyla karşılaştırmak için.
- **Sitenin ham yapılandırılmış alanları** açılır bölümü: kaynaktan gelen ham veri.

### 2.3 Canlı Çıkarım

**Ne zaman:** veritabanında olmayan yeni bir ilanı anında işlemek ve yöntemlerin farkını tek ilanda göstermek için
(demo için en uygun sayfa).

- **Dil:** Türkçe / İngilizce. Dil değişince kutuya o dilin örnek ilanı gelir (Türkçe örnek "5 yıl tercih edilir, 2 yıl
  yeterlidir" ve şirket deneyimi istisnasını, İngilizce örnek "Nice to have" başlığını ve şirket ofis listesini içerir).
- **İlan metni:** ilk satır başlık sayılır; istenen herhangi bir ilan yapıştırılabilir.
- **Çıkar:** üç yöntem aynı metinde çalışır: A · Kural, B2+ · GLiNER+bağlam, B1 · BERTurk-NER. Her sütunda iş özeti ve
  renkli vurgulu metin. İlk basışta NER modelleri yüklenir (~20 sn), sonra önbellekte kalır.
- Bu sayfa veritabanına hiçbir şey yazmaz.

### 2.4 Değerlendirme

**Ne zaman:** sonuçları göstermek için.

- **Küme:** Türkçe test (50), Türkçe geliştirme (25; skorların iyimser olduğu uyarısıyla), İngilizce test (25).
- **Grafik:** beş yöntemin alan bazında F1 değeri ve %95 bootstrap güven aralığı; üzerine gelince değerler görünür.
- **P / R / F1 tablosu:** "—" yöntemin o alanda hiç çıktı üretmediğini gösterir; son satır makro F1.
- **Kural tabanlı sistemle fark:** eşleştirilmiş bootstrap ile her alanda F1 farkı ve p değeri; ✓ anlamlı.
- **Hız:** yöntem başına saniyede işlenen ilan.
- Not: İngilizce test sayfası tercih düzeltmesinden sonraki (iyimser) sonuçları gösterir; raporun ana sonucu
  dondurulmuş sürümdür.

### 2.5 Şablon Deneyi

**Ne zaman:** "üretken şablon ile güvenilir şablon birbiriyle çelişir" tespitini göstermek için.

- **Küme:** test / dev.
- Deneyim ve şehir için ayrı grafik: basamaklar (L1–L4, S1–S4) boyunca precision, recall, F1 çizgileri ve şablonun
  eşleştiği ilan oranı (gri çubuklar); noktalı yatay çizgiler kaskadların F1'i.
- Tablo: her basamağın kısıtı, eşleşme sayısı, kapsama, P/R/F1.
- **Yanlış pozitif örnekleri göster:** seçilen basamağın yanlış yakaladığı metin parçaları (ör. L1'de "20 yıllık
  firmamız"); kısıt eklemenin neyi elediğini somut gösterir.

### 2.6 Ajan (Agentic RAG)

**Ne zaman:** doğal dilde soru sorup asistanın veritabanı üzerinde araç kullanarak yanıt vermesini göstermek için.
Yerel model ~8 GB ekran belleği ister; ilk soruda yüklenir (~30 sn).

- **Örnek soru düğmeleri** ya da alttaki **soru kutusu**.
- **Ajan çalışıyor** kutusu: modelin çağırdığı her araç ve argümanı (ör. `sorgu_ile_ara`); "araç sonucu" açılır
  bölümünde aracın döndürdüğü ham veri. Araçlar: sorgu ile arama, ilan detayı, istatistik, güncel ilan getirme.
- **Yanıt:** ilan kimliği, başlık, şirket, yer, deneyim, maaş, beceriler ve bağlantı.
- **Doğrulanan kaynaklar:** yanıttaki her ilan kimliği araç sonuçlarında var mı diye denetlenir; araçlardan gelmeyen
  kimlik varsa sarı uyarıyla "uydurma" olarak gösterilir.
- Model araç çağırmadan yanıt verirse ilk yanıt kabul edilmez, araç kullanması istenir; yine kullanmazsa yanıt uyarıyla gösterilir.
- Sohbet geçmişinin son dört mesajı modele bağlam olarak verilir; takip sorusu sorulabilir.

## 3. Ne yapmak istiyorum → hangi sayfa

| Yapılacak iş | Uygulama / sayfa |
|---|---|
| Test ilanının altın etiketini görmek ya da düzeltmek | Test etiketleme (8503) |
| Modeli eğitmek için metinde ifade işaretlemek | Eğitim etiketleme (8505) |
| Eğitim, çalışma şekli ya da sektöre göre süzmek | Ana Sayfa → İlan kartı filtreleri |
| "İstanbul'da en az 2 yıl Python" gibi bir cümleyle ilan aramak | Ana Sayfa → sorgu kutusu |
| Şehir, beceri, maaş gibi alanları tek tek seçerek aramak | Ana Sayfa → sorgu kutusu boş, Elle filtre |
| Güncel ilanları kaynaklardan getirmek | Ana Sayfa → "canlı kaynaklardan da getir" açık |
| Aramanın yönteme göre nasıl değiştiğini görmek | Ana Sayfa → Çıkarım yöntemi |
| Benzer meslekleri de görmek ya da görmemek | Ana Sayfa → Benzer pozisyonları da göster |
| Bir ilanda kural ile NER'i yan yana görmek | İlan Detayı |
| Sistemin hatasını altın etiketle karşılaştırmak | İlan Detayı → Altın etiket |
| Yeni bir ilanı yapıştırıp anında çıkarım yapmak | Canlı Çıkarım |
| P/R/F1 ve güven aralıklarını göstermek | Değerlendirme |
| Üretken ↔ güvenilir şablon deneyini göstermek | Şablon Deneyi |
| Doğal dilde soru sormak | Ajan (Agentic RAG) |
| Kapanmış ilanları görmek | Ana Sayfa → Kapanmış ilanları da göster |

## 4. Kullanılan teknolojiler ve nedenleri

| Teknoloji | Nerede | Neden |
|---|---|---|
| Streamlit | genel uygulama, test etiketleme | arayüzün tamamı Python'da yazılır; çok sayfalı yapı (`pages/` klasörü), oturum durumu ve model önbelleği (`st.cache_resource`) hazır gelir; NLP kodu ile arayüz aynı dilde kalır |
| Python `http.server` + HTML/JavaScript | eğitim etiketleme | metinde fareyle aralık seçimi; ek paket gerekmez, yalnız bu bilgisayardan erişilir |
| SQLite + FTS5 | veritabanı | sunucusuz, tek dosya; tam metin arama indeksi yerleşik; WAL kipi canlı ekleme ile günlük denetimin aynı anda yazmasına izin verir |
| `regex` paketi | kural sistemi, sorgu ayrıştırıcı | Türkçe harf sınıfları (`\p{L}`) ve değişken uzunluklu geriye bakma; öncül/devam şablonları bununla yazılır |
| YAML sözlükler | şehir, beceri, meslek | kod değiştirmeden düzenlenebilir, okunur |
| transformers + BERTurk-NER | B1 | önerideki hazır Türkçe NER modeli |
| GLiNER | B2, B2+ | etiketleri çalışma anında verilen sıfır atışlı NER; beceri, pozisyon, deneyim gibi Türkçe NER modellerinde olmayan etiketler için |
| multilingual-e5-small | meslek grubu | sözlüğün tanımadığı unvanlar için çok dilli anlam benzerliği; küçük ve hızlı |
| Qwen3-4B-Instruct (yerel) | Ajan | araç çağırma destekli, 16 GB ekran kartına sığan, açık lisanslı model; veri dışarı gönderilmez |
| requests + resmi API'ler / RSS / ATS | canlı katman | kullanım koşullarının izin verdiği yollarla güncel ilan; önbellek ve kibar bekleme |
| Plotly, pandas | Değerlendirme, Şablon Deneyi | güven aralıklı etkileşimli grafikler ve tablolar |
| HTML `<mark>` vurgulama | İlan Detayı, Canlı Çıkarım | çıkarılan aralığı metindeki konumuyla göstermek; koyu ve açık temada okunur renkler |
| uv, PyTorch (CUDA 12.8) | kurulum | tekrarlanabilir ortam; RTX 5070 Ti desteği |
