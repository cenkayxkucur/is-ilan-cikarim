"""Adaydan istenen özel şartlar (askerlik, seyahat, ulaşım, vardiya, sağlık/sabıka, sigara, engelli kontenjanı,
cinsiyet, yaş) ve süre bildirmeyen deneyim koşulu ("saha satışında deneyimli", "deneyim şartı aranmaz").

Aralık bulma yalnız etiketleme önerisidir; sart_turu ise modelin ya da etiketleyenin işaretlediği ifadeyi alt türe çevirir.
Yan haklar (servis, yemek, yol ücreti) kapsam dışıdır; cinsiyet ve yaş çıkarılır ama arama filtresi yapılmaz; "Ankara'da ikamet eden" şehir etiketindedir."""
from __future__ import annotations

import regex as re

from src.common.metin import tr_lower

_S, _OL = r"(?:\s+[\p{L}/]+)", r"\s+(?:olma\p{L}*|bulunma\p{L}*|yok)"
_ARALIK = re.compile("(?<!\\p{L})(?:" + "|".join([
    rf"asker\p{{L}}*{_S}{{0,3}}?\s+(?:tamamla\p{{L}}*|yap\p{{L}}*|muaf|tecil\p{{L}}*|ilişi\p{{L}}*)(?:\s+ol\p{{L}}*)?",
    rf"seyahat\s+(?:engel\p{{L}}*(?:{_OL})?|edebil\p{{L}}*)",
    rf"ulaşım\p{{L}}*{_S}{{0,2}}?\s+(?:sorun|problem|sıkıntı)\p{{L}}*(?:{_OL})?",
    rf"(?:esnek|vardiya\p{{L}}*){_S}{{0,6}}?\s+(?:uyum\s+sağla\p{{L}}*|uyumlu|uygun|uyabil\p{{L}}*|çalışabil\p{{L}}*)",
    rf"(?:sağlık\s+ve\s+)?sabıka\p{{L}}*{_S}{{0,2}}?(?:{_OL}|\s+temiz)",
    r"adli\s+sicil\s+kaydı(?:\s+ve\s+arşivi)?\s+(?:temiz|olma\p{L}*|bulunma\p{L}*)",
    r"sigara\s+(?:kullanma\p{L}*|içme\p{L}*)",
    # cinsiyet: "bay/bayan" ve "kadın / erkek" kısıt değildir; "erkek adaylar için askerlik" askerlik şartıdır
    r"(?<!(?:bay|kadın|erkek|bayan)\s*(?:/|-|,|ve|veya|ya\s+da)?\s*)(?:bayan|kadın|erkek|bay)(?=\s+(?:çalışma\s+arkadaş|eleman|personel|aday(?!lar[ıi]?n?\s+için)|çalışan|"
    r"yönetici|sekreter|asistan|garson|aşçı|satış|pazarlama|temizlik|ofis|danışman|işçi|usta|operatör|aranı|alına))",
    r"(?<![\d:.])(?:en\s+az\s+|en\s+fazla\s+|max\.?\s+)?[1-9]\d(?:\s*[-–/]\s*\d{2})?\s*yaş(?!\s*grub)(?:\s+(?:ara\p{L}*|üst\p{L}*|alt\p{L}*|üzeri))?(?:ını\s+(?:doldur|geçme)\p{L}*)?",
    r"engelli\s+(?:aday|personel|kontenjan|çalışan|rapor)\p{L}*|engel\s+oranı\p{L}*",
]) + r")(?!\p{L})")
_TUR = [("Askerlik", r"asker"), ("Seyahat", r"seyahat"), ("Ulaşım", r"ulaşım|araç"), ("Vardiya / esnek saat", r"vardiya|esnek|hafta\s?sonu"),
        ("Sigara", r"sigara"), ("Engelli kontenjanı", r"engelli|engel\s+oran"), ("Sağlık / sabıka", r"sabıka|sicil|sağlık"),
        ("Yaş", r"yaş"), ("Cinsiyet", r"\b(?:bayan|kadın|erkek|bay)")]


def sart_araliklari(metin: str) -> list[tuple[int, int]]:
    k = tr_lower(metin)
    return [m.span() for m in _ARALIK.finditer(k)] if len(k) == len(metin) else []


def sart_turu(ham: str) -> str:
    k = tr_lower(ham)
    return next((ad for ad, d in _TUR if re.search(d, k)), "Diğer")


# ------------------------------------------------------------------ süresiz deneyim koşulu
_KONU = r"(?:(?!en |ve |veya )[\p{L}/&-]+ ){0,5}?(?!birinde )[\p{L}/&-]+(?:da|de|ta|te|nda|nde|sında|sinde) "
_TECRUBE = re.compile(r"(?<!\p{L})(?:(?:tercihen\s+)?" + _KONU + r"(?:deneyimli|tecrübeli|(?:deneyim|tecrübe)\p{L}*\s+(?:sahibi|sahip|olan|bulunan))|"
                      r"(?:deneyim|tecrübe)\s+(?:şartı\s+|zorunlu\p{L}*\s+|şart\s+)?(?:aranma\p{L}*|yok\p{L}*|değil\p{L}*|gerekme\p{L}*)|"
                      r"(?:deneyimli|tecrübeli)(?:\s+(?:veya|ya\s+da|ve))\s+(?:deneyimsiz|tecrübesiz)|deneyimsiz|tecrübesiz|"
                      r"(?:deneyimli|tecrübeli)(?=\s*(?:[,.;)\n]|$|\p{L}+\s+(?:arıyoruz|aranıyor|alına))))(?!\p{L})")


def tecrube_araliklari(metin: str) -> list[tuple[int, int]]:
    k = tr_lower(metin)
    if len(k) != len(metin):
        return []
    def kirp(b, e):   # "Aranan Nitelikler Genel muhasebe..." -> başlık sözcüğünden sonrası
        on = re.match(r".*(?:nitelikler|mezun|geçerlidir|veya)\s+", k[b:e])
        return (b + on.end(), e) if on and not re.match(r"(?:deneyim|tecrübe)", k[b:]) else (b, e)
    return [kirp(*m.span()) for m in _TECRUBE.finditer(k) if not re.search(r"\d|firma|şirket", m.group()) and
            not re.search(r"(?:\d|\b(?:bir|iki|üç|dört|beş))\s*(?:yıl|sene|ay)\p{L}*\s+(?:\p{L}+\s+)?$", k[max(0, m.start() - 25):m.start()])]


def tecrube_normalize(ham: str) -> str | None:
    """'Deneyim şartı aranmaz', 'deneyimsiz' -> 'deneyim şart değil'; diğerleri kısaltılmış ifade."""
    k = re.sub(r"\s+", " ", tr_lower(ham)).strip(" ,.-()")
    if re.search(r"deneyimsiz|tecrübesiz|aranma|yok|değil|gerekme", k):
        return "deneyim şart değil"
    return k or None
