# Kurulum, çalıştırma ve ayarlar

## 1. Gereksinimler

| | En az | Önerilen |
|---|---|---|
| İşletim sistemi | Windows 10/11 ya da Linux (Linux denenmedi) | Windows 11 (proje burada geliştirildi) |
| Disk | ~10 GB (paketler + NER modelleri) | ~18 GB (Ajan modeliyle) |
| Ekran kartı | gerekmez; NER CPU'da yavaş çalışır | NVIDIA. İnce ayar için ~7 GB, Ajan için ~9 GB boş GPU belleği |
| Araçlar | [Git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/getting-started/installation/) | |

uv yoksa (PowerShell):
```powershell
winget install --id=astral-sh.uv -e
```
Kurduktan sonra terminali kapatıp yeniden açın.

## 2. Kurulum

```powershell
git clone https://github.com/cenkayxkucur/is-ilan-cikarim.git
```
```powershell
cd is-ilan-cikarim
```
```powershell
uv sync
```
```powershell
uv run python scripts/kurulum.py
```

`uv sync` Python 3.12'yi ve bütün paketleri (CUDA 12.8 destekli PyTorch dahil) kurar. `kurulum.py` klasörleri, `.env` dosyasını ve
boş veritabanını oluşturur, GPU'yu ve anahtarları denetler. Tekrar çalıştırmak var olan veriyi silmez.

Modeller ilk kullanımda iner. Önceden indirmek için:

| Komut | İndirilen |
|---|---|
| `uv run python scripts/kurulum.py --modeller` | BERTurk-NER (2 model), GLiNER, multilingual-e5-small: ~3,5 GB |
| `uv run python scripts/kurulum.py --modeller --ajan` | ayrıca Qwen3-4B-Instruct: ~8 GB |

Kurulumu denemek için: `uv run pytest -q` (GPU ve internet gerekmez).

## 3. Çalıştırma

Her uygulama ayrı bir terminalde çalışır; kapatmak için **Ctrl + C**.

| Uygulama | Komut | Adres |
|---|---|---|
| Genel uygulama | `uv run streamlit run app/Ana_Sayfa.py` | http://localhost:8501 |
| Test etiketleme | `uv run streamlit run app/etiketle.py --server.port 8503` | http://localhost:8503 |
| Eğitim etiketleme | `uv run python app/aralik_etiketle.py` | http://localhost:8505 |

**İlk kullanım:** veritabanı boştur. Ana Sayfa'da örneğin `Ankara'da muhasebe ilanları` yazın. "Aramada canlı kaynaklardan da getir"
açık olduğu için ilanlar kaynaklardan çekilir, işlenir ve kaydedilir. Canlı Çıkarım sayfası ilan toplamadan da çalışır. İki etiketleme
sayfası, ilan metinleri depoda olmadığı için önce 4. bölümdeki toplama adımlarını ister.

Komut satırından:

| İş | Komut |
|---|---|
| Ajana soru sormak | `uv run python -m src.rag.ajan "Ankara'daki ilanlarda en çok hangi beceriler isteniyor?"` |
| Günlük aktiflik denetimi | `uv run python -m src.canli.denetle` (24 saat dolmadıysa atlar; `--zorla` hemen çalıştırır) |

Genel uygulama açıldığında günlük denetim gerekiyorsa arka planda kendiliğinden başlar. Uygulama kapalıyken de çalışması istenirse
`scripts/gunluk_denetim.ps1` Windows Görev Zamanlayıcı'ya eklenebilir; komut dosyanın başındadır.

## 4. Kendi derleminizi oluşturmak

İlan metinleri kaynakların koşulları nedeniyle depoda yoktur. Kendi derleminizi toplamak için sırayla:

| Adım | Komut |
|---|---|
| 1. Türkçe ilan toplama (isbul.net Agent API, istekler arası 1,5 sn) | `uv run python -m src.collect.isbul --hedef 200` |
| 2. Temizlik, maskeleme, küme ayırma | `uv run python -m src.preprocess.hazirla` |
| 3. (İsteğe bağlı) İngilizce ilanlar | `uv run python -m src.collect.ingilizce` |
| 4. Beş yöntemle çıkarım | `uv run python -m src.pipeline` |
| 5. Veritabanını kurma | `uv run python -m src.db.veritabani` |

**Etiketleme ve ölçüm.** Etiketler depoda yoktur; kendi ilanlarınızı [etiketleme kılavuzuna](etiketleme_kilavuzu.md) göre siz
etiketlersiniz:

| Adım | Komut |
|---|---|
| Geliştirme kümesi (25 ilan): model ayarı için | `uv run streamlit run app/etiketle.py --server.port 8503 -- dev` |
| Test kümesi (50 ilan): yalnız ölçüm için | `uv run streamlit run app/etiketle.py --server.port 8503` |
| P/R/F1 | `uv run python -m src.eval.degerlendir --kume test` (ya da `--kume dev`) |

> **Raporumuzdaki skorlar birebir yeniden üretilemez.** İlanlar yayından kalktıkça toplanan derlem değişir ve etiketler paylaşılmaz.
> Ölçtüğümüz sonuçlar `results/tablolar` altındadır; kendi ölçümünüz bu dosyaların üzerine yazar.

**İnce ayar (GLiNER / BERTurk):** önce geliştirme kümesini etiketleyin; tur ve eşik onunla seçilir.

| Adım | Komut |
|---|---|
| Etiketlenecek ilanları hazırlama | `uv run python scripts/egitim_hazirla.py` |
| Etiketleme | `uv run python app/aralik_etiketle.py` |
| Eğitim | `uv run python scripts/ince_ayar.py gliner` ve `uv run python scripts/ince_ayar.py berturk` |

Etiketleyen adları `app/aralik_etiketle.py` içindeki `KISILER` sözlüğündedir. Eğitilen modeller `modeller/` klasörüne yazılır; depoya
girmez. Eğitim için NVIDIA GPU gerekir.

## 5. Ayarlar

### `.env` (gizli, depoya girmez)

| Değişken | Açıklama |
|---|---|
| `JOOBLE_KEY` | [jooble.org/api/about](https://jooble.org/api/about) üzerinden ücretsiz. Boşsa Jooble atlanır |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | [developer.adzuna.com](https://developer.adzuna.com). Boşsa Adzuna atlanır; Türkiye'yi kapsamaz |
| `HF_HOME` | Modellerin ineceği klasör. Boşsa Hugging Face varsayılanı. Disk doluysa başka sürücü verin |
| `MESLEK_ESIK` | Meslek grubu benzerlik eşiği (varsayılan 0,87) |

Değerleri tırnaksız ve boşluksuz, ondalığı noktayla yazın: `MESLEK_ESIK=0.87`

### Canlı kaynaklar: `data/canli/kaynaklar.yaml`

| Alan | Etkisi |
|---|---|
| `etkin` | `false` yapılırsa kaynak hiç kullanılmaz |
| `en_az_aralik_dk` | aynı sorgu bu süre içinde siteye gitmez, önbellekten gelir. Kaynakları yormamak için düşürmeyin |
| `gunluk_sinir` | günlük istek sınırı (Jooble: 90) |
| `kalici`, `gecici_saat` | isbul.net ilanları koşulları gereği 24 saat sonra silinir |
| `ats.sirketler`, `rss.akislar` | izlenen şirket kariyer panoları ve RSS akışları |

### Sözlükler: `data/dict/*.yaml`

Şehir, ilçe, beceri ve meslek sözlükleri kod değiştirmeden düzenlenir. Örneğin yeni bir beceri `beceriler.yaml` dosyasına takma adlarıyla
eklenir. Değişiklik yalnız yeni işlenen ilanlara yansır; eskiler için 4. bölümün 4. ve 5. adımları yeniden çalıştırılır.

### Model ayarları (kodda)

| Ayar | Yer | Değer |
|---|---|---|
| GLiNER etiketleri ve eşiği | `src/ner/modeller.py` | 8 İngilizce etiket, 0,3 |
| Deneyim ve şehir şablon basamağı | `src/rules/kurallar.py` | L2 ve S3 |
| İnce ayar: tur, öğrenme hızı, yığın | `scripts/ince_ayar.py`, `AYAR` | modele göre |
| Ajan modeli ve en çok adım | `src/rag/ajan.py` | Qwen3-4B-Instruct-2507, 5 |

## 6. Sorun giderme

| Belirti | Çözüm |
|---|---|
| `Port 8501 is already in use` | Eski terminalde Ctrl + C ya da komutun sonuna `--server.port 8511` |
| Arama sonucu boş | Canlı getirme anahtarının açık olduğuna bakın; koşulları azaltın. Mavi kutu kaynak başına gelen ilanı gösterir |
| İlk arama çok uzun sürüyor | Modeller iniyordur. `uv run python scripts/kurulum.py --modeller` ile önceden indirin |
| `CUDA out of memory` ya da ajan çok yavaş | GPU kullanan diğer uygulamaları kapatın; aynı anda tek uygulama açık olsun |
| GPU görünmüyor | NVIDIA sürücüsünü güncelleyin (CUDA 12.8 desteği gerekir). GPU'suz da çalışır, NER yavaşlar |
| `no such column` ya da `no such table` | Güncellemeden sonra şema değişmiştir: `uv run python -m src.db.veritabani` |
| Kod değişikliği görünmüyor | Streamlit'i Ctrl + C ile kapatıp yeniden başlatın |
| macOS | PyTorch'un cu128 dizininde macOS paketi yoktur; `pyproject.toml` içindeki `[tool.uv.sources]` bölümünü silip `uv lock` çalıştırın (denenmedi) |
