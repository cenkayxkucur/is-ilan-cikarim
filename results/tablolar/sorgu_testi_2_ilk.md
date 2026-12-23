**Tam doğru yorumlanan sorgu: 15/20**

| Alan | Doğru / ilgili sorgu |
|---|---|
| sehirler | 9/11 |
| haric_sehirler | 0/2 |
| uzaktan | 3/3 |
| beceri_gruplari | 12/14 |
| haric_beceriler | 1/1 |
| pozisyonlar | 19/20 |
| deneyim_min | 5/5 |
| deneyim_max | 3/3 |
| maas_min | 3/3 |
| maas_para | 3/3 |
| ilan_dili | 1/1 |

**Hatalı sorgular:**
- `Java ve Spring ile Kafka ya da RabbitMQ, Docker ve Kubernetes bilen backend developer`
  - yorum: pozisyon: backend developer · beceri: Java VE Spring VE (Kafka VEYA RabbitMQ VEYA Docker) VE Kubernetes
  - beceri_gruplari: beklenen=[['Java'], ['Spring'], ['Kafka', 'RabbitMQ'], ['Docker'], ['Kubernetes']] bulunan=[['Java'], ['Spring'], ['Kafka', 'RabbitMQ', 'Docker'], ['Kubernetes']]
- `Antalya ve Muğla dışında garson ilanları`
  - yorum: yer: Antalya · hariç yer: Muğla · pozisyon: garson
  - sehirler: beklenen=None bulunan=['Antalya']
  - haric_sehirler: beklenen=['Antalya', 'Muğla'] bulunan=['Muğla']
- `D sınıfı ehliyet, SRC ve psikoteknik belgesi olan otobüs şoförü`
  - yorum: pozisyon: şoförü · beceri: D Sınıfı Ehliyet VE SRC Belgesi VE Psikoteknik
  - pozisyonlar: beklenen=['otobüs şoförü'] bulunan=['şoförü']
- `machine learning engineer with PyTorch or TensorFlow, 4+ years, Paris, London or Zurich`
  - yorum: yer: Paris VEYA London VEYA Zurich · pozisyon: machine learning engineer · beceri: Makine Öğrenmesi VE (PyTorch VEYA TensorFlow) · deneyim: en az 4 yıl
  - beceri_gruplari: beklenen=[['PyTorch', 'TensorFlow']] bulunan=[['Makine Öğrenmesi'], ['PyTorch', 'TensorFlow']]
- `customer success manager jobs without German, not in Berlin`
  - yorum: yer: Berlin · pozisyon: customer success manager · hariç beceri: Almanca
  - sehirler: beklenen=None bulunan=['Berlin']
  - haric_sehirler: beklenen=['Berlin'] bulunan=None