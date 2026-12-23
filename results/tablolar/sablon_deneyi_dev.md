### Üretken ↔ güvenilir şablon deneyi (dev kümesi)


**Deneyim**

| Basamak | Kısıt | Eşleşme (200 ilan) | Kapsanan ilan | P | R | F1 |
|---|---|---|---|---|---|---|
| L1 | sayı + yıl/sene/ay (kısıt yok) | 50 | %22 | 0.62 | 1.00 | **0.77** |
| L2 | aynı cümlede SONRA deneyim/tecrübe sözcüğü | 32 | %16 | 0.83 | 1.00 | **0.91** |
| L3 | hemen sonraki 0-3 sözcük içinde deneyim/tecrübe | 29 | %14 | 1.00 | 1.00 | **1.00** |
| L4 | L3 + öncül niceleyici (en az / minimum) | 25 | %12 | 1.00 | 0.80 | **0.89** |
| **KASKAD L4→L1** | güvenilirden üretkene geri düşme | — | — | 0.71 | 1.00 | **0.83** |
| **KASKAD L4→L2** | güvenilirden üretkene geri düşme | — | — | 1.00 | 1.00 | **1.00** |

**Sehir**

| Basamak | Kısıt | Eşleşme (200 ilan) | Kapsanan ilan | P | R | F1 |
|---|---|---|---|---|---|---|
| S1 | sözlük adı, büyük/küçük harf duyarsız, her ek | 215 | %46 | 0.83 | 1.00 | **0.91** |
| S2 | büyük harfle yazılmış ad + yalnız geçerli hal ekleri | 214 | %44 | 1.00 | 0.90 | **0.95** |
| S3 | S2 + belirsiz adlarda bağlam şartı + kişi/adres istisnası + 'Konum:' öncül şablonu | 236 | %44 | 1.00 | 1.00 | **1.00** |
| S4 | S3 + her adda konum bağlamı (bulunma eki ya da ofis/şube/bölge...) | 187 | %39 | 1.00 | 1.00 | **1.00** |
| **KASKAD S4→S1** | güvenilirden üretkene geri düşme | — | — | 0.91 | 1.00 | **0.95** |
| **KASKAD S4→S2** | güvenilirden üretkene geri düşme | — | — | 1.00 | 1.00 | **1.00** |