**Tam doğru yorumlanan sorgu: 10/12**

| Alan | Doğru / ilgili sorgu |
|---|---|
| sehirler | 7/7 |
| haric_sehirler | 2/2 |
| uzaktan | 3/3 |
| beceri_gruplari | 8/9 |
| pozisyonlar | 10/12 |
| deneyim_min | 4/4 |
| deneyim_max | 4/4 |
| maas_min | 2/2 |
| maas_para | 2/2 |

**Hatalı sorgular:**
- `izmir ya da manisa'da forklift ehliyeti olan depo sorumlusu`
  - yorum: yer: İzmir VEYA Manisa · pozisyon: forklift VEYA depo sorumlusu
  - beceri_gruplari: beklenen=[['Forklift']] bulunan=None
  - pozisyonlar: beklenen=['depo sorumlusu'] bulunan=['forklift', 'depo sorumlusu']
- `Kotlin veya Swift ile mobil geliştirici, en fazla 3 yıl deneyim, İstanbul`
  - yorum: yer: İstanbul · pozisyon: geliştirici · beceri: (Kotlin VEYA Swift) · deneyim: en fazla 3 yıl isteyen
  - pozisyonlar: beklenen=['mobil geliştirici'] bulunan=['geliştirici']