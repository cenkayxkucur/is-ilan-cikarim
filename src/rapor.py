"""Rapor taslağını sonuç dosyalarından üretir: docs/rapor/rapor.md

    uv run python -m src.rapor
Önce: uv run python -m src.hepsi  (test etiketleri varsa test sonuçları da girer)
Yorum gerektiren yerler [YORUM: ...] ile işaretlidir; rakamlar otomatik dolar.
"""
from __future__ import annotations

import json
from collections import Counter

from src.common.metin import KOK
from src.eval.degerlendir import ALAN_AD, yukle_altin, yukle_tahmin
from src.normalize.normal import pozisyon_normalize

T = KOK / "results" / "tablolar"


def oku(ad: str) -> str:
    yol = T / ad
    return yol.read_text(encoding="utf-8") if yol.exists() else f"*({ad} henüz üretilmedi)*"


def veri_istatistik() -> str:
    ilanlar = [json.loads(x) for x in (KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").rstrip("\n").split("\n")]
    sektor = Counter(i["site_alanlari"]["sector"] or "—" for i in ilanlar)
    sehir = Counter((i["site_alanlari"]["city"] or "—").replace(" Avrupa", "").replace(" Anadolu", "") for i in ilanlar)
    uz = sorted(len(i["metin"]) for i in ilanlar)
    return (f"- Toplam **{len(ilanlar)}** ilan (test: {sum(i['kume'] == 'test' for i in ilanlar)}, "
            f"geliştirme: {sum(i['kume'] != 'test' for i in ilanlar)}), **{len(sektor)}** sektör, "
            f"**{len(sehir)}** il.\n"
            f"- Metin uzunluğu (karakter): medyan {uz[len(uz) // 2]}, en kısa {uz[0]}, en uzun {uz[-1]}.\n"
            f"- En sık sektörler: " + ", ".join(f"{k} ({v})" for k, v in sektor.most_common(6)) + ".\n"
            f"- En sık iller (site alanına göre): " + ", ".join(f"{k} ({v})" for k, v in sehir.most_common(6)) + ".\n"
            f"- Sitenin maaş alanı dolu ilan: {sum(bool(i['site_alanlari']['salary']) for i in ilanlar)}; "
            f"ancak maaş **metinde** çok daha seyrek geçer (altın etiket yalnız metne dayanır).")


def metin_vs_site() -> str:
    """Bulgu: sitenin yapılandırılmış alanları dolu ama bilgi metinde çoğu zaman yazmıyor."""
    from src.common.metin import tr_lower
    ilanlar = [json.loads(x) for x in (KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").rstrip("\n").split("\n")]
    t = [i for i in ilanlar if i["kume"] == "test"]
    sc = sum(bool(i["site_alanlari"]["city"]) for i in t)
    sm = sum(bool(i["site_alanlari"]["salary"]) for i in t)
    try:
        g = yukle_altin("test")
        gs = sum(bool(x["sehir"]) for x in g.values())
        gm = sum(bool(x["maas"]) for x in g.values())
        gd = sum(x["deneyim_istenen"] is not None or x["deneyim_tercih"] is not None for x in g.values())
    except FileNotFoundError:
        gs = gm = gd = "?"
    return (f"| Bilgi | Sitenin form alanı dolu | Metinde yazıyor (altın) |\n|---|---|---|\n"
            f"| Şehir | {sc}/{len(t)} | {gs}/{len(t)} |\n| Maaş | {sm}/{len(t)} | {gm}/{len(t)} |\n"
            f"| Sayısal deneyim | (yalnız 'Deneyimli' gibi düzey) | {gd}/{len(t)} |")


def hata_ornekleri(kume: str, yontem: str, n: int = 3) -> str:
    try:
        altin, tah = yukle_altin(kume), yukle_tahmin(yontem)
    except FileNotFoundError:
        return "*(altın etiket yok)*"
    satir = []
    for alan in ("sehir", "deneyim_istenen", "deneyim_tercih", "beceriler", "maas", "pozisyon"):
        ornek = []
        for i, g in altin.items():
            p = tah[i]
            if alan in ("sehir", "beceriler"):
                fp, fn = set(p[alan]) - set(g[alan] or []), set(g[alan] or []) - set(p[alan])
                if fp or fn:
                    ornek.append(f"`{i}` FP={sorted(fp) or '∅'} FN={sorted(fn) or '∅'}")
            elif alan == "pozisyon":
                dil = g.get("dil", "tr")
                a = pozisyon_normalize(p[alan], dil) if p[alan] else None
                b = pozisyon_normalize(g[alan], dil) if g[alan] else None
                if a != b:
                    ornek.append(f"`{i}` tahmin={a!r} altın={b!r}")
            elif p[alan] != g[alan]:
                ornek.append(f"`{i}` tahmin={p[alan]} altın={g[alan]}")
        if ornek:
            satir.append(f"- **{ALAN_AD.get(alan, alan.capitalize())}** ({len(ornek)} ilanda hata): " + "; ".join(ornek[:n]))
    return "\n".join(satir) or "- Hata yok."


def main():
    test_var = (T / "sonuclar_test.md").exists()
    k = "test" if test_var else "dev"
    hiz = json.loads((KOK / "results/hiz.json").read_text(encoding="utf-8")) if (KOK / "results/hiz.json").exists() else {}
    hiz_md = "\n".join(f"| {y} | {v} |" for y, v in hiz.items())
    rapor = f"""# Türkçe İş İlanlarından Bilgi Çıkarımı
### Kural Tabanlı Sistem ile Hazır NER Modellerinin Karşılaştırılması

> Otomatik üretilmiş taslak (`uv run python -m src.rapor`). Ana sonuçlar: **{k}** kümesi.
> `[YORUM: …]` işaretli yerleri kendi yorumunuzla doldurun.

## 1. Giriş
Serbest metin Türkçe iş ilanlarından **pozisyon, şehir, istenen/tercih edilen deneyim, beceriler ve maaş**
alanları otomatik çıkarılıp SQLite veritabanına yazılmış, Streamlit ile filtreli arama arayüzü geliştirilmiştir.
Görev, derste anlatılan bilgi çıkarımı yöntemlerinin ve "iş ilanından iş özeti" örneğinin Türkçe ve çalışan
halidir. İki yaklaşım karşılaştırılmıştır: (A) öncül şablon / şablon / devam şablonu yapısında düzenli
ifadeler ve sözlüklerden oluşan kural tabanlı sistem, (B) Hugging Face üzerindeki hazır Türkçe NER modelleri.

## 2. Veri
**Kaynak ve kullanım koşulları.** İlk planlanan kaynak kariyer.net, otomatik isteklere bot koruması
(CAPTCHA) uyguladığı için kullanılmamıştır; bot korumasını aşmak kullanım koşullarına aykırıdır.
Bunun yerine **isbul.net**'in yapay zekâ araçları için yayımladığı, kimlik doğrulaması gerektirmeyen resmi
**Agent API**'si (`/api/agent/jobs`, `llms.txt`) kullanılmıştır. Sitenin kullanım koşulları (md. 6) ticari
olmayan, kişisel ve bir defaya özgü kopyalamaya izin verir; ham veri yeniden dağıtılmamıştır. İstekler arası
1,5 sn beklenmiş, e-posta/telefon/URL maskelenmiştir (KVKK).

**Örnekleme.** 650 aktif ilandan sektör bazında tabakalı (round-robin) seçim yapılmış, 150 karakterden
kısa ve yinelenen ilanlar elenmiştir.
{veri_istatistik()}

**Etiketleme.** 50 test ilanı `docs/etiketleme_kilavuzu.md` kılavuzuna göre, sistem çıktısı görülmeden
etiketlenmiştir. İlk 11 ilan proje sahibi tarafından `app/etiketle.py` ile etiketlenmiş (ham hali
`data/gold/test_kullanici_ham.jsonl`), ardından kılavuza göre **uzlaştırılmıştır** (yumuşak beceriler, yaş,
askerlik beceri alanından çıkarıldı; sayı içermeyen "deneyimli" ifadesine değer verilmedi). Kalan 39 ilan bir
LLM asistanı (Claude) tarafından aynı kılavuzla etiketlenmiştir (`scripts/test_altin_tamamla.py`; her kayıtta
`etiketleyen` alanı vardır). Kuralların ve GLiNER ayarının test kümesine bakılmadan yapılabilmesi için ayrıca
25 ilanlık bir **geliştirme kümesi** etiketlenmiştir. Sistemler yalnız ilan metnini (başlık + açıklama) görür;
sitenin yapılandırılmış alanları altın etiket yerine kullanılmamıştır.

![Etiketleme aracı (app/etiketle.py)](ekran/01_etiketleme_araci.png)
*Şekil: Etiketleme aracı (app/etiketle.py)*

**Bulgu — bilgi formda var, metinde yok.** isbul.net'te işveren şehir ve maaşı ayrı form alanlarına girer;
serbest metne çoğu zaman yazmaz. Bu yüzden metinden çıkarım görevinde altın etiketlerin çoğu boştur:

{metin_vs_site()}

[YORUM: Gerçek bir üründe (Apify aktörleri gibi) yapılandırılmış alan varsa o kullanılır, metin çıkarımı yalnız
boşlukları doldurur. Bu projede görev metinden çıkarım olduğu için form alanları yalnız karşılaştırma içindir.]

## 3. Yöntem
### 3.1 Yaklaşım A — Kural tabanlı
- Her kural `Sablon(öncül, şablon, devam)` nesnesidir; öncül/devam, regex bakma (lookbehind/lookahead) ile
  yazılır, yalnız değer yakalanır (`src/rules/sablon.py`).
- **Şehir:** 81 il + ~300 ilçe/semt sözlüğü, Türkçe hal eki toleransı ('İstanbul'daki', 'Ankarada'),
  belirsiz adlar (Aydın, Van, Ordu, Batman…) için konum bağlamı şartı, "Konum:" öncül şablonu.
- **Deneyim:** sayı (rakam/sözcük) + yıl/sene/ay; aynı cümlede deneyim/tecrübe sözcüğü şartı; şirket
  deneyimi ("firmamız 25 yıllık…"), eğitim süresi ("4 yıllık lisans") ve süre ifadeleri için istisnalar.
- **İstenen / tercih ayrımı:** cümle yan cümleciklere (virgül, *ancak, fakat, veya*) bölünür; ifadenin
  bulunduğu yan cümlecikte *tercih edilir / tercihen / tercih sebebi / avantaj* varsa "tercih", yoksa "istenen".
  Örnek: "5 yıl tercih edilir, 2 yıl yeterlidir" → istenen 2, tercih 5.
- **Beceri:** 140 standart beceri, takma adlarla (Lightcast tarzı: "MS Excel", "ileri düzey Excel" → Excel);
  belirsiz kısa adlar için bağlam regex'i (R, C, Go), şirket tanımı istisnası ("e-ticaret firmamız").
- **Pozisyon:** öncül = belge başı, devam = satır sonu (başlık satırı) + gürültü temizliği.
- **Maaş:** tutar(-aralık) + para birimi / maaş sözcüğü; yemek/yol/prim tutarları istisna; asgari ücret.

![Canlı çıkarım: '5 yıl tercih edilir, 2 yıl yeterlidir' ve şirket deneyimi istisnası](ekran/02_canli_cikarim_tr.png)
*Şekil: Canlı çıkarım: '5 yıl tercih edilir, 2 yıl yeterlidir' ve şirket deneyimi istisnası*

### 3.2 Yaklaşım B — Hugging Face NER
- **B1** `akdeniz27/bert-base-turkish-cased-ner` (PER/LOC/ORG) + `yeniguno/bert-ner-turkish-cased`
  (MONEY/DATE). LOC → şehir, MONEY → maaş, süre içeren DATE → deneyim. Bu modellerin etiket kümesinde
  beceri/pozisyon/deneyim **yoktur**; o alanlar boş kalır (bu kendi başına bir bulgudur).
- **B2** `urchade/gliner_multi-v2.1` sıfır atışlı NER. Etiket adları ve eşik geliştirme kümesinde
  5 etiket seti × 4 eşik taranarak seçilmiştir (§5.3).
- **B2+bağlam:** B2 çıktısına A'daki yan cümlecik niteleyicisi uygulanır (NER tek başına istenen/tercih ayıramaz).
- Her iki yaklaşım **aynı normalizasyon katmanından** geçer (`src/normalize/normal.py`), böylece karşılaştırma
  çıkarım yöntemini ölçer.

### 3.3 (Ek) C — Hibrit
Şehir: kural ∪ BERT-LOC; deneyim/maaş/pozisyon: kural; beceri: kural ∪ GLiNER (sözlükte olan ya da güven ≥ 0,6).

## 4. Deney düzeni
Alan bazında mikro P/R/F1, normalize değerler üzerinde. Küme alanları (şehir, beceri) için kesişim; tek değerli
alanlar için değer eşitliği; pozisyon için katı (birebir) ve gevşek (jeton F1 ≥ 0,5) eşleşme.
%95 güven aralıkları ilan düzeyinde 1000 tekrarlı bootstrap ile; A ile diğer yöntemlerin farkı eşleştirilmiş
bootstrap ile sınanmıştır. Donanım: RTX 5070 Ti 16 GB, PyTorch 2.11 + CUDA 12.8.

## 5. Sonuçlar
### 5.1 Alan bazında karşılaştırma
{oku(f'sonuclar_{k}.md')}

{"" if test_var else "> Test etiketleri henüz yok; tablo geliştirme kümesinden (iyimser)."}

[YORUM: Hangi alanda hangi yöntem önde? Kural sistemi yapısal alanlarda (deneyim, maaş, şehir) neden güçlü?
GLiNER beceri/pozisyonda nerede iyi, nerede kötü? B1'in boş kaldığı alanlar neyi gösteriyor?]

![Değerlendirme sayfası: Türkçe test, güven aralıklı F1](ekran/03a_degerlendirme_tr.png)
*Şekil 3a: Değerlendirme sayfası, Türkçe test: alan bazında F1 (%95 bootstrap güven aralığı) ve P/R/F1 tablosu*

![Değerlendirme sayfası: eşleştirilmiş bootstrap farkları ve hız](ekran/03b_degerlendirme_tr.png)
*Şekil 3b: Aynı sayfanın devamı: kural sistemiyle farkın eşleştirilmiş bootstrap sınaması ve hız tablosu*

### 5.2 Geliştirme kümesi (referans)
{oku('sonuclar_dev.md')}

### 5.3 GLiNER etiket/eşik seçimi
{oku('gliner_ayar_dev.md')}

[YORUM: İngilizce etiket adlarının daha iyi çalışması — model İngilizce Pile-NER ile eğitildi.]

### 5.4 Hız
| Yöntem | ilan/sn |
|---|---|
{hiz_md}

## 6. Üretken şablon ↔ güvenilir şablon
{oku(f'sablon_deneyi_{k}.md')}

![Şablon deneyi](../../results/sekiller/sablon_deneyi_{k}.png)

[YORUM: Kısıt eklendikçe precision artıyor, recall düşüyor → dersteki tespit doğrulandı. En alttaki
basamağa kadar inen kaskad gürültüyü geri getiriyor; makul bir basamakta duran kaskad en iyi dengeyi veriyor.]

## 7. İngilizce genişleme (dile taşınabilirlik)
Kaynak: kullanım koşulları programatik erişime izin veren iki resmi API — **Arbeitnow Job Board API**
("free public API ... please do not abuse ... linking back") ve **Remotive Public API** (kaynak gösterme ve
ilan bağlantısı şartıyla). LinkedIn, Indeed, Upwork ve Fiverr kullanıcı sözleşmeleri otomatik toplamayı
yasakladığı için kullanılmamıştır. 613 ilandan dil filtresi (İngilizce/Almanca sözcük oranı) ve uzunluk
filtresiyle 80 ilan seçilmiş, 25'i test (`en_test`) olarak ayrılmıştır. Kural sistemi (`src/rules/kurallar_en.py`)
ve sözlük ekleri (`data/dict/sehirler_en.yaml`, `beceriler_en.yaml`) yalnız geliştirme ilanlarına bakılarak
yazılıp donduruldu, ardından test etiketlendi. GLiNER hiçbir değişiklik olmadan aynı etiketlerle çalıştırıldı;
BERTurk-NER Türkçe bir model olduğu için İngilizcede yalnız bir alt sınır olarak raporlanır.

**Ana sonuç — dondurulmuş kurallar (test etiketlerine bakılmadan önceki sürüm):**

{oku('sonuclar_en_test_ilk.md' if (T / 'sonuclar_en_test_ilk.md').exists() else 'sonuclar_en_test.md')}

> **Şeffaflık notu.** Kurallar dondurulup test çalıştırıldıktan sonra yazılan bir birim testi (yapay örnek,
> `tests/test_kurallar_en.py`) madde işaretli listelerde cümle bölücünün birden çok maddeyi birleştirdiğini
> gösterdi; bağlam satırla sınırlandı. Bu düzeltme `en_test` skorlarını **değiştirmedi**.
>
> **Deneyim (tercih) alanında Türkçe ile İngilizce neden bu kadar farklı?** Üç ayrı neden var ve biri gerçek
> bir hataydı:
> 1. *Destek çok küçük.* Türkçe testte 1, İngilizce testte 2 tercih örneği var. Tek örnekte F1 ya 0 ya 1 olur;
>    güven aralığı [0, 1]'e yayılır ve kural–GLiNER farkı anlamlı değildir (p = 0,72). Bu alanda yöntemleri
>    sıralamak istatistiksel olarak mümkün değil; makro F1'de ise bu alan tek başına ±0,14 oynatır.
> 2. *Dil yapısı farklı.* Türkçede tercih, süre ile aynı yan cümlede ve hemen sağında kurulur ("5 yıl deneyim
>    **tercih edilir**", "**tercihen** 3 yıl") — yerel bir pencere yeter. İngilizcede tercih çoğu kez
>    *söylem düzeyindedir*: bölüm başlığı ("Nice to have"), listeyi açan giriş cümlesi ("Ideally, you will have
>    the following:") ya da maddenin sonuna eklenen niteleyici ("... experience **preferred**").
> 3. *Kural sisteminde iki kapsam hatası vardı* (kullanıcı geri bildirimi üzerine incelendi): (a) yan cümle
>    bölücü sıfat listesindeki virgülü ("professional, non-academic") cümle sınırı sayıp sondaki "preferred"ı
>    süreden ayırıyordu; (b) yalnız bölüm başlıkları modellenmişti, ':' ile biten giriş satırının alttaki
>    maddeler üzerindeki kapsamı modellenmemişti. Bu yüzden kural sistemi İngilizcede hiç tercih üretmedi ("—")
>    ve deneyimi kuraldan alan Hibrit de aynı hatayı devraldı. GLiNER+bağlam'ın 0,67 alması, modelin aralığı
>    daha geniş seçip niteleyiciyi bağlam penceresine almasındandır.
>
> **Düzeltme ve etkisi.** İki genel kural eklendi: maddenin sonuna eklenen tercih niteleyicisi (zorunluluk
> sözcüğü yoksa) bütün maddeyi kapsar; ':' ile biten liste giriş satırındaki tercih sözcüğü alttaki maddeleri
> kapsar. Tüm 206 İngilizce ilanda (sabit + canlı) yalnız 3 süre değişti: 2'si testteki kaçırılan örnekler,
> 1'i test dışında aynı şirket şablonuyla yazılmış bir ilan; başka hiçbir çıktı değişmedi. Bu düzeltme test
> hatası görüldükten sonra yapıldığı için aşağıdaki tablo **iyimserdir**; ana sonuç yukarıdaki dondurulmuş
> tablodur. Makro F1'deki büyük sıçrama (0,60 → 0,79) büyük ölçüde destek 2 olan tercih alanının "—" (0)
> yerine 1,00 sayılmasından gelir — küçük destekli alanların makro ortalamayı nasıl oynattığının örneğidir.

**Düzeltme sonrası (iyimser, test hatası görüldükten sonra):**

{oku('sonuclar_en_test.md')}

> **Bulgu (üretken ↔ güvenilir, İngilizce):** Kural sisteminin deneyim kaçırmalarının çoğu "5+ years in a
> commercial sales role", "4+ years running events" gibi *experience* sözcüğü içermeyen kalıplardan geliyor.
> Türkçede güvenilirlik sağlayan "deneyim sözcüğü şartı" İngilizcede fazla kısıtlayıcı kaldı; GLiNER bu
> kalıpları yakaladı. "2 to 4 years of professional, non-academic writing experience preferred" gibi virgüllü
> cümlelerde ise yan cümlecik bölücü "preferred" niteleyicisini sayıdan ayırıyordu (yukarıda düzeltildi).

**İngilizceye özgü kural değişiklikleri:** çekim eki yerine şirket merkezi sorunu ("Berlin-based company",
"offices in London, Zurich and Singapore" → ≥3 şehirlik sayım = şirketin ayak izi, işin yeri değil);
bölüm başlığından istenen/tercih ayrımı ("Nice to have" altındaki süre = tercih); "K" kısaltmalı yıllık ve
saatlik maaş; "hybrid / up to 2 days remote" olumsuzluğu.

![Değerlendirme sayfası: İngilizce test](ekran/04_degerlendirme_en.png)
*Şekil: Değerlendirme sayfası, İngilizce test — dondurulmuş kurallarla (tercih düzeltmesinden önce) alınmıştır*

![Canlı çıkarım: İngilizce ilan ('Nice to have' başlığı, şirket ofis listesi)](ekran/05_canli_cikarim_en.png)
*Şekil: Canlı çıkarım: İngilizce ilan ('Nice to have' başlığı, şirket ofis listesi)*

**Kural sistemi (en_test) hataları:**
{hata_ornekleri('en_test', 'kural')}

**GLiNER+bağlam (en_test) hataları:**
{hata_ornekleri('en_test', 'ner_gliner_baglam')}

[YORUM: Kural sistemini yeni dile taşımak yeni sözlük + yeni bağlam kuralları gerektirdi (yaklaşık yarım gün);
GLiNER çok dilli olduğu için sıfır değişiklikle çalıştı. Beceri alanında açık uçlu İngilizce teknoloji adları
sözlük kapsamını aşıyor; burada NER'in göreli avantajı Türkçeden daha belirgin mi?]

## 7b. Meslek grubu genişletmesi (pozisyon → aile)
Kullanıcı "backend developer" aradığında fullstack, Java/C# geliştirici, yazılım/bilgisayar mühendisi
ilanlarını da görmek ister. Bu, çıkarım değil **anlamsal normalizasyon** problemidir: ilişki metinde yazmaz.
İki katman kuruldu (`src/normalize/meslek.py`, `data/dict/meslekler.yaml`, ISCO-08 örnek alınarak 30 aile,
Türkçe + İngilizce ~470 terim): (1) **sözlük** — katlanmış metinde (küçük harf, ş→s, ı→i) sözcük sınırıyla terim
arama, Türkçe ek toleransı ("şoförü"), bir unvan birden çok aileye girebilir ("bilgisayar mühendisi" → yazılım
+ BT altyapı + siber güvenlik); (2) **gömme benzerliği** (yedek) — `intfloat/multilingual-e5-small` ile unvan ve
sözlük terimleri vektörleştirilir, en yakın terimin ailesi kosinüs ≥ eşik ise atanır (eşik geliştirme kümesinde
seçildi). Ana pozisyon ve P/R/F1 değişmez; aile bilgisi yalnız aramada ve ajanda kullanılır. Hibritte GLiNER'in
metinde bulduğu diğer unvanlar "ek unvan" olarak aileye katkı verir.

{oku('meslek_deneyi.md')}

> Not: Aile altın etiketleri Claude tarafından altın pozisyonlara atanmıştır; sözlük 280 ilanın pozisyon listesi
> görülerek derlendiğinden (teste özgü çok sözcüklü terimler çıkarıldı) sözlük satırı iyimserdir.

[YORUM: Sözlük, açıklanabilir ve yüksek kesinlikli; gömme yedeği kapsama sağlıyor ama küçük modelde yanlış
aile atamaları ("KDV İade Elemanı" → lojistik) kesinliği düşürüyor — üretken ↔ güvenilir ikileminin anlamsal
düzeydeki karşılığı. Hibritte GLiNER ek unvanları İngilizcede kapsamayı artırıp kesinliği düşürüyor.]

## 8. Hata analizi
**Kural sistemi ({k}):**
{hata_ornekleri(k, 'kural')}

**GLiNER+bağlam ({k}):**
{hata_ornekleri(k, 'ner_gliner_baglam')}

![İlan detayı: kural ve GLiNER yan yana; 'uzaktan çalışma bulunmamaktadır' olumsuzluk hatası](ekran/06_ilan_detayi_hata.png)
*Şekil: İlan detayı: kural ve GLiNER yan yana; 'uzaktan çalışma bulunmamaktadır' olumsuzluk hatası*

**Canlı bir ilandan iki tipik hata (isbul 102156, "Şoför", Denizli/Merkezefendi):**
- *Deneyim kaçırıldı:* "kamyonla **en az iki yıl** yük taşımış adaylar" — süre var ama "deneyim/tecrübe"
  sözcüğü yok. Türkçede kesinliği sağlayan "deneyim sözcüğü şartı" burada duyarlılığı düşürüyor (İngilizcedeki
  "5+ years in a sales role" bulgusunun Türkçe karşılığı); aynı şirketin "en az iki yıl deneyim" yazdığı
  ilanı (102136) doğru çıkarıldı.
- *İş yeri ile anılan yer karışıyor:* "Zaman zaman çevre illere ve **İzmir** limanına sevkiyat" → metinden İzmir
  de çıkıyor; oysa ilan kartında iş yeri Denizli/Merkezefendi. Bu tür "anılan yer" hataları §9.4'teki kart
  katmanıyla uygulamada giderildi (değerlendirme metin üzerinden kalır).

[YORUM: Hataları kategorilere ayırın: sözlükte yok / ek-çekim / bağlam (istenen-tercih) / şirket deneyimi /
merkez-ofis karışması / NER aralık kayması / etiket dışı alan.]

## 9. Sistem: SQLite ve Streamlit
- Veritabanı: `data/db/ilanlar.sqlite` — `ilan`, `cikarim` (her bulgu, ofsetleriyle), `ozet` (yöntem başına iş
  özeti), `ozet_sehir`, `ozet_beceri`, `ozet_meslek`, `site_bilgi` (kaynağın ilan kartı) ve `ozet_yer`
  (kart + metin birleşik iş yeri, §9.4), FTS5 tam metin indeksi.
- Arayüz (`uv run streamlit run app/Ana_Sayfa.py`): doğal dil sorgu kutusu ("İstanbul'da en az 2 yıl Python
  isteyen ilanlar" → sorgu, projenin kendi kural çıkarıcısıyla filtreye çevrilir), yöntem seçimi, ilan detayında
  A/B yan yana renkli vurgulama, canlı çıkarım, değerlendirme ve şablon deneyi sayfaları.
![Bileşik Türkçe sorgu: yorum, canlı getirme, sonuç kartları](ekran/07_arama_bilesik_tr.png)
*Şekil: Bileşik Türkçe sorgu: yorum, canlı getirme, sonuç kartları*

![Bileşik İngilizce sorgu](ekran/08_arama_bilesik_en.png)
*Şekil: Bileşik İngilizce sorgu*



### 9.1 Bileşik sorgu ayrıştırma (Türkçe + İngilizce)
Arama kutusundaki cümle, projenin kendi sözlükleri ve şablonlarıyla yapılandırılmış filtreye çevrilir
(`src/sorgu.py`). Ayrıştırıcı önce deneyim/maaş/ilan dili ifadelerini bulup maskeler, sonra şehir, beceri,
pozisyon ve uzaktan çalışma varlıklarını konumlarıyla tanır. Ardından iki dilbilgisel adım uygular:
**olumsuzluk kapsamı** ("İstanbul hariç", "SAP gerektirmeyen", "not remote", "excluding sales"; "Antalya ve
Muğla dışında" gibi ortak olumsuzluk listedeki bütün ögelere yayılır) ve **eşgüdüm (koordinasyon) çözümleme**:
beceriler "ve/and/&" ile VE, "veya/ya da/or" ile VEYA bağlanır; virgüllü listede son bağlaç listenin tamamını
belirler ("A, B veya C" = hepsi VEYA), karışık yapılarda VEYA daha sıkı bağlar ("A ve B veya C" = A VE (B VEYA C)),
son "veya"dan sonraki virgüller listeyi kapatır. Şehir ve pozisyonlar her zaman VEYA'dır. Deneyim alt/üst
sınır ve aralık ("2 ile 5 yıl arası", "no more than 7 years", "deneyimsiz/entry level"), para birimli maaş
alt sınırı ve "maaşı belirtilen" koşulu da çözülür.

**Değerlendirme protokolü.** Üç ayrı sorgu seti yazıldı: (1) geliştirme seti — ayrıştırıcı bununla geliştirildi;
(2) ilk düzeltmeden sonra yazılıp bir kez çalıştırılan sınama seti; (3) ikinci düzeltmeden sonra yazılıp bir kez
çalıştırılan son sınama seti (bağımsız ölçüm). Her setin ilk çalıştırma sonucu aşağıdadır; bulunan hatalar genel
kurallarla düzeltildikten sonra üç set de tam doğru yorumlanmaktadır (birim testi olarak `tests/test_sorgu.py`).

*Sınama seti 2 — ilk çalıştırma:*

{oku('sorgu_testi_2_ilk.md')}

*Son sınama seti 3 — ilk ve tek bağımsız çalıştırma:*

{oku('sorgu_testi_3_ilk.md')}

**Veritabanı filtreleri.** Ayrıştırıcının çıktısı SQL'e çevrilir (`ara_filtre`); doğruluğu, aynı anlam
kurallarının Python'daki bağımsız bir uygulamasıyla sonuç kümeleri karşılaştırılarak sınandı:
{oku('filtre_testi.md').splitlines()[0]}

**Canlı getirme (bileşik sorgu).** Kaynak API'leri tek anahtar sözcük ve şehir aldığından bileşik sorgudan
en çok 4 (anahtar, şehir) çifti üretilir; kalan koşullar eklenen ilanlar üzerinde veritabanında uygulanır.

{oku('canli_testi.md')}

**Ajan (bileşik sorular).** İlk denemede model Türkçe bileşik sorularda yapılandırılmış aracı kendi doldurmaya
çalıştı ve "İstanbul hariç" koşulunu yanlış aktarıp İstanbul ilanı listeledi:

{oku('ajan_bilesik_testi_ilk.md')}

Arama yolu tek araca (`sorgu_ile_ara`: kullanıcının cümlesi değiştirilmeden ayrıştırıcıya verilir) indirildikten
sonra:

{oku('ajan_bilesik_testi.md')}

![Meslek grubu genişletmesi: 'backend developer' araması](ekran/09_benzer_pozisyon.png)
*Şekil 9a: 'backend developer' araması, "Benzer pozisyonları da göster" AÇIK: meslek ailesi (Yazılım Geliştirme) üzerinden fullstack/yazılım mühendisi ilanları da gelir*

![Aynı arama, genişletme kapalı](ekran/09b_benzer_kapali.png)
*Şekil 9b: Aynı arama, genişletme KAPALI: yalnız pozisyon adında "backend developer" geçen ilanlar (7 ilan)*

[YORUM: Bileşik sorgu çözümleme klasik bir NLP problemidir (olumsuzluk kapsamı, eşgüdüm belirsizliği). Kural
tabanlı ayrıştırıcı açıklanabilir ve hızlıdır; LLM ajanı ise koşulları kendi doldurduğunda hata yaptı — en iyi
sonuç, dil modelinin yalnız aracı seçtiği, dilbilgisel çözümlemenin kurallarla yapıldığı iş bölümünden geldi.]

### 9.2 (Ek) Agentic RAG asistanı
`src/rag/ajan.py` + arayüzde "Ajan (Agentic RAG)" sayfası. Yerel **Qwen3-4B-Instruct-2507** modeli
(Apache-2.0, bf16 ≈ 8 GB VRAM) üç araç arasından seçim yaparak soruyu çözer: `ilan_ara` (çıkarılmış alanlar +
FTS5), `ilan_detay`, `istatistik`. Getirme adımı vektör benzerliği yerine **bu projenin bilgi çıkarımı
çıktısı** üzerinden yapılır; yani IE sistemi RAG'in getirici bileşenidir. Yanıttaki her ilan kimliği araç
sonuçlarıyla karşılaştırılır; araçlardan gelmeyen kimlik "uydurma" olarak işaretlenir.

{oku('ajan_deneme.md')}

![Ajan sayfası: araç çağrısı izi ve doğrulanan kaynaklar](ekran/10_ajan.png)
*Şekil: Ajan sayfası: araç çağrısı izi ve doğrulanan kaynaklar*

[YORUM: Ajan, yapılandırılmış filtre gerektiren sorularda (şehir + beceri + deneyim) düz anahtar sözcük
aramasından üstün; hataları çoğunlukla altta yatan çıkarım hatalarından (yanlış/eksik beceri) gelir.]

### 9.3 (Ek) Canlı katman ve aktiflik denetimi
Arama yapıldığında seçili kaynakların resmi API/RSS/kariyer panosu uçlarından güncel ilanlar çekilir
(`src/canli/`), aynı çıkarım hattından tek geçişte beş yöntemle işlenip veritabanına eklenir; her ilanda şirket,
kaynak ve ilanın **tam bağlantısı** gösterilir (kaynakların atıf şartı). Günlük denetim (`src/canli/denetle.py`)
her ilanın kaynağında hâlâ yayında olup olmadığını kontrol eder (isbul: `is_open`; kariyer panoları: pano API'si;
diğerleri: HTTP 404/410). Kapanan ilanlar aramada gizlenir; canlı katmandakiler silinir. isbul.net'ten canlı
gelen ilanlar kullanım koşulları gereği 24 saat sonra silinir. Değerlendirme derlemi sabit kalır.
Kullanım şartı nedeniyle dışarıda bırakılanlar: LinkedIn, Indeed, Upwork, Fiverr, kariyer.net, We Work Remotely.

![İlan detayında aktiflik durumu ve ilanın tam bağlantısı](ekran/11_aktiflik_ve_link.png)
*Şekil: İlan detayında aktiflik durumu ve ilanın tam bağlantısı*

### 9.4 (Ek) Kaynağın ilan kartı alanları ile birleştirme
Kaynakların çoğu ilanın yanında yapılandırılmış bir "kart" da verir (isbul: şehir, ilçe, maaş aralığı, çalışma
şekli; Arbeitnow/ATS/Jooble: `location`; Remotive/Himalayas/Jobicy/RemoteOK: uzaktan bayrağı ve sayısal maaş).
Bu alanlar başından beri `site_alanlari` içinde saklanıyordu ama yalnız karşılaştırma için tutuluyordu. Proje
konusu *metinden* bilgi çıkarımı olduğundan kart alanları **değerlendirmede ve yöntem girdisinde kullanılmaz**;
ancak uygulama katmanında (arama, sonuç kartları, ajan) kullanıcı için değerlidir. `src/normalize/site.py` tüm
kaynakların kartını ortak biçime çevirir; birleştirme kuralı açıktır ve test edilmiştir (`tests/test_site.py`):
iş yeri = kart şehri (varsa) yoksa metinden çıkarılan; uzaktan = kartın açık bayrağı (varsa) yoksa metin;
maaş = metinden çıkarılan (varsa) yoksa kartınki. Sonuç kartında kaynak her zaman belirtilir ("Konya / Ereğli
(ilan kartı)", "metinde ayrıca anılan: İzmir", "40.000–45.000 TRY aylık (ilan kartı)").

Kart şehri bir *gümüş etiket* olarak kullanılınca metin çıkarımının sınırı ölçülebilir hale geldi
(`scripts/kart_karsilastirma.py`):

{oku('kart_karsilastirma.md')}

[YORUM: Türkçe ilanların yarıdan fazlasında iş yeri metinde hiç geçmiyor — yalnız kartta. Bu, metin tabanlı
şehir çıkarımının duyarlılığına üst sınır koyar ve şehir alanındaki "kaçırmaların" bir kısmının yöntem hatası
değil bilginin metinde olmamasından kaynaklandığını gösterir. İngilizcede metinden karttakine ek şehir
çıkma oranı (%25–33) "offices in London, Zurich…" gibi şirket ayak izi anmalarından gelir.]

## 10. Sınırlılıklar ve gelecek çalışmalar
- Test kümesi küçük (50 ilan); güven aralıkları geniştir. Maaş metinde seyrek geçtiği için desteği düşüktür.
- Veri tek kaynaktan (isbul.net, ağırlıkla mavi yaka / hizmet); yazılım ilanları azdır.
- Test etiketlerinin çoğu (Türkçe 39/50, İngilizce 25/25) bir LLM asistanı tarafından konmuştur; ikinci bir
  insan etiketleyiciyle uyum (Cohen's kappa) ölçülmemiştir. Kural sistemini yazan ile etiketleyen aynı
  asistan olduğundan, kılavuz yorumunun kurallara yakın olması riski vardır.
- Kart alanları gümüş etikettir: işveren şirket merkezini ya da birden çok şubeden birini girmiş olabilir.
- Gelecek: kural çıktılarıyla gümüş etiket üretip BERTurk ince ayarı; yerel LLM ile üst sınır karşılaştırması.

## 11. Sonuç
[YORUM: 3-4 cümle.]

## Kaynaklar
- Califf & Mooney (RAPIER) — öncül/şablon/devam yapısı; ders notları.
- akdeniz27/bert-base-turkish-cased-ner; yeniguno/bert-ner-turkish-cased; Zaratiana vd. (2023) GLiNER, arXiv:2311.08526.
- Leveraging LLMs for Turkish Skill Extraction (2026), arXiv:2601.22885.
- isbul.net Agent API ve llms.txt; Lightcast Skills Taxonomy (takma ad normalizasyonu fikri).
"""
    out = KOK / "docs" / "rapor"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rapor.md").write_text(rapor, encoding="utf-8")
    print(f"Yazıldı: {out / 'rapor.md'}  (ana küme: {k})")


if __name__ == "__main__":
    main()
