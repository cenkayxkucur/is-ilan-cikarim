"""Derste anlatılan öncül şablon / şablon / devam şablonu yapısı (RAPIER tarzı).

Her kural üç düzenli ifadenin birleşimidir:
    öncül şablon (pre-filler)  : değerden ÖNCE gelmesi gereken bağlam (yakalanmaz)
    şablon       (filler)      : çıkarılacak değer (yakalanır)
    devam şablonu (post-filler): değerden SONRA gelmesi gereken bağlam (yakalanmaz)

Öncül/devam, regex'te genişlik sınırı olmayan bakma (lookbehind/lookahead) ile yazılır;
böylece eşleşen aralık yalnızca değerin kendisidir ve ofsetler NER ile karşılaştırılabilir.
'uzunluk' alanı şablona eklenen kısıt sayısıdır (üretken ↔ güvenilir deneyi, plan §11).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import regex as re


@dataclass
class Sablon:
    ad: str
    alan: str
    dolgu: str
    oncul: str = ""
    devam: str = ""
    uzunluk: int = 1
    bayrak: int = re.IGNORECASE
    aciklama: str = ""
    _derli: re.Pattern | None = field(default=None, repr=False)

    def derle(self) -> re.Pattern:
        if self._derli is None:
            oncul = f"(?<={self.oncul})" if self.oncul else ""
            devam = f"(?={self.devam})" if self.devam else ""
            self._derli = re.compile(f"{oncul}(?P<deger>{self.dolgu}){devam}",
                                     self.bayrak | re.UNICODE)
        return self._derli

    def bul(self, metin: str):
        for m in self.derle().finditer(metin):
            yield m.start("deger"), m.end("deger"), m.group("deger")
