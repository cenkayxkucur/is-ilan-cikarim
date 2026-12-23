| Girdi / yöntem | TR test (50) P / R / **F1** | EN test (25) P / R / **F1** |
|---|---|---|
| Altın pozisyon → sözlük | 0.87 / 0.89 / **0.88** | 0.79 / 0.79 / **0.79** |
| Altın pozisyon → benzerlik (eşik 0.87) | 0.71 / 0.65 / **0.68** | 0.83 / 0.69 / **0.76** |
| Altın pozisyon → sözlük + benzerlik yedeği | 0.82 / 0.91 / **0.86** | 0.77 / 0.79 / **0.78** |
| Uçtan uca: A · Kural pozisyonu | 0.83 / 0.89 / **0.86** | 0.76 / 0.76 / **0.76** |
| Uçtan uca: C · Hibrit (kural + GLiNER ek unvanlar) | 0.81 / 0.89 / **0.85** | 0.61 / 0.86 / **0.71** |

Eşik geliştirme kümesinde seçildi: 0.87 (yalnız benzerlik F1 = 0.82). Benzerlik yedeğinin devreye girdiği test unvanları: `Stajyer` → perakende (kasiyer @ 0.88; altın: ∅); `Makine ve Elektrik Personeli` → uretim (Üretim ve Makine Operatörlüğü @ 0.90; altın: ['usta']); `Telefon Anketörü` → musteri (çağrı merkezi @ 0.90; altın: ['musteri']); `Türkiye Kurumsal ve Bağışçı İlişkileri Sorumlusu` → hukuk (Hukuk, Sözleşme ve Kamu Politikası @ 0.88; altın: ['pazarlama']); `KDV İade Elemanı` → lojistik (dağıtım eleman @ 0.90; altın: ['muhasebe_finans']); `Pyrotechnics Engineer` → usta (technician @ 0.89; altın: ['muhendislik']).