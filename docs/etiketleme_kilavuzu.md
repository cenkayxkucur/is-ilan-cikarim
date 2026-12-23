# Etiketleme Kılavuzu (Altın Standart)

**Temel kural:** Yalnızca **ilan metninde yazanı** etiketleyin (başlık + açıklama). Sitenin ayrı alanlarındaki bilgi (ör. il seçimi, maaş kutusu) metinde geçmiyorsa etiketlenmez. Sistemler yalnızca metni görür.

**Bağımsızlık:** Etiketleme sırasında sistem çıktılarına bakılmaz. Araç bu yüzden sistem çıktısı göstermez.

## Alanlar

| Alan | Ne yazılır | Örnek |
|---|---|---|
| **Pozisyon** | İlanın aradığı unvan. "Aranıyor, alınacaktır, acil, bay/bayan, (parantez içleri)" yazılmaz. Kıdem korunur. | "Acil Garson (Bay/Bayan) Alınacaktır" → `garson` |
| **Şehir** | İşin yapılacağı il(ler). İlçe/semt geçiyorsa ilini seçin (Kadıköy → İstanbul). "İstanbul merkezli firmamızın Ankara ofisi" → yalnız **Ankara**. Uzaktan çalışma açıkça yazıyorsa `UZAKTAN`. Metinde yer yoksa boş. | "Gebze'deki fabrikamız" → Kocaeli |
| **Deneyim (istenen)** | Adaydan istenen **asgari** yıl. "2-5 yıl" → 2. "6 ay" → 0.5. "Deneyimli" (sayı yok) → boş. Birden çok istenen süre varsa **en yükseği**. | "en az 2 yıl deneyimli" → 2 |
| **Deneyim (tercih)** | "Tercih edilir / tercihen / tercih sebebi / avantaj" ile nitelenen süre. | "5 yıl tercih edilir, 2 yıl yeterlidir" → istenen 2, tercih 5 |
| **Beceriler** | Virgülle ayırın. **Dahil:** yazılım/program/araç, teknik yöntem veya meslek bilgisi (ör. ön muhasebe, bordro, teknik resim, CNC), yabancı dil, ehliyet/belge/sertifika (B sınıfı ehliyet, SRC, MYK). **Hariç:** kişilik ve genel yumuşak beceriler (güler yüzlü, iletişimi güçlü, takım çalışmasına yatkın), eğitim düzeyi, askerlik. | "MS Office, Excel, B sınıfı ehliyet, İngilizce" |
| **Maaş** | Metinde yazan sayısal tutar(lar). Tek değer → min = max. "Asgari ücret" → kutuyu işaretleyin. "Maaş görüşmede belirlenir" → boş. Prim, yemek, yol tutarları **maaş değildir**. | "35.000 - 40.000 TL net" → 35000 / 40000, TRY, net |

## Notlar
- Şirketin kendi deneyimi ("firmamız 25 yıllık tecrübesiyle") deneyim **değildir**.
- Eğitim süresi ("4 yıllık lisans") deneyim **değildir**.
- Kararsız kalınan durumlar "Not" alanına yazılır; raporda belirsiz örnekler olarak kullanılır.

## İngilizce ilanlar (genişleme)
Aynı alanlar ve aynı ilkeler geçerlidir; İngilizceye özgü kararlar:
- **Pozisyon:** başlıktaki unvan; `(m/f/d)`, `Freelance/Full-time`, ` - London` gibi şehir ve firma ekleri yazılmaz.
- **Şehir:** işin yapılacağı şehir(ler). "In office in London, Antwerp or New York" → üçü. Şirket merkezi (*headquartered in*, *founded in*, *offices in X, Y, Z*) iş yeri **değildir**. Semt → şehir (King's Cross → London). Yalnız ülke adı varsa boş. Tamamen/opsiyonel uzaktan açıkça yazıyorsa `UZAKTAN`; "hybrid" ya da "remote discussed at interview" `UZAKTAN` değildir.
- **Deneyim:** "5+ years" → 5; "2 to 4 years" → 2. *preferred, ideally, nice to have, a plus* ile nitelenen ya da "Nice to have" başlığı altındaki süre → **tercih**. "Residency for 3 years", "within the last three years", "founded 20 years ago" deneyim değildir.
- **Beceriler:** araç, dil, programlama dili, yöntem, sertifika (CPA, PMP). "Communication skills" gibi yumuşak beceriler hariç.
- **Maaş:** tutar(lar) ve para birimi; dönem (yıllık/saatlik) karşılaştırmada dikkate alınmaz. Hisse, bonus, bütçe, "raised $60M" maaş değildir.
