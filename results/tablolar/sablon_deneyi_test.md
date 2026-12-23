### Üretken ↔ güvenilir şablon deneyi (test kümesi)


**Deneyim**

| Basamak | Kısıt | Eşleşme (200 ilan) | Kapsanan ilan | P | R | F1 |
|---|---|---|---|---|---|---|
| L1 | sayı + yıl/sene/ay (kısıt yok) | 50 | %22 | 0.62 | 1.00 | **0.76** |
| L2 | aynı cümlede SONRA deneyim/tecrübe sözcüğü | 32 | %16 | 0.88 | 0.88 | **0.88** |
| L3 | hemen sonraki 0-3 sözcük içinde deneyim/tecrübe | 29 | %14 | 1.00 | 0.88 | **0.93** |
| L4 | L3 + öncül niceleyici (en az / minimum) | 25 | %12 | 1.00 | 0.75 | **0.86** |
| **KASKAD L4→L1** | güvenilirden üretkene geri düşme | — | — | 0.67 | 1.00 | **0.80** |
| **KASKAD L4→L2** | güvenilirden üretkene geri düşme | — | — | 0.88 | 0.88 | **0.88** |

**Sehir**

| Basamak | Kısıt | Eşleşme (200 ilan) | Kapsanan ilan | P | R | F1 |
|---|---|---|---|---|---|---|
| S1 | sözlük adı, büyük/küçük harf duyarsız, her ek | 215 | %46 | 0.76 | 0.94 | **0.84** |
| S2 | büyük harfle yazılmış ad + yalnız geçerli hal ekleri | 214 | %44 | 0.76 | 0.94 | **0.84** |
| S3 | S2 + belirsiz adlarda bağlam şartı + kişi/adres istisnası + 'Konum:' öncül şablonu | 236 | %44 | 0.80 | 0.94 | **0.86** |
| S4 | S3 + her adda konum bağlamı (bulunma eki ya da ofis/şube/bölge...) | 187 | %39 | 0.76 | 0.76 | **0.76** |
| **KASKAD S4→S1** | güvenilirden üretkene geri düşme | — | — | 0.70 | 0.94 | **0.80** |
| **KASKAD S4→S2** | güvenilirden üretkene geri düşme | — | — | 0.76 | 0.94 | **0.84** |