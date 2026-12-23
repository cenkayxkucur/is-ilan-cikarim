"""Tüm yöntemleri 200 ilan üzerinde çalıştırır, çıktıları results/cikarimlar/<yontem>.jsonl'e yazar.

    uv run python -m src.pipeline                      # tüm yöntemler
    uv run python -m src.pipeline --yontem kural       # tek yöntem

Yöntemler:
    kural              A  : kural tabanlı (öncül/şablon/devam + sözlükler)
    ner_bert           B1 : BERTurk NER (LOC/MONEY/DATE), saf
    ner_gliner         B2 : GLiNER sıfır atış, saf (deneyimler 'istenen')
    ner_gliner_baglam  B2+: GLiNER + yan cümlecik niteleyicisi (istenen/tercih)
    hibrit             C  : alan bazında en iyi kaynak (geliştirme kümesinde seçildi)
"""
from __future__ import annotations

import argparse
import json
import time

from src.common.metin import KOK
from src.common.ozet import ozetle

ILANLAR = KOK / "data" / "interim" / "ilanlar.jsonl"
ILANLAR_EN = KOK / "data" / "interim" / "ilanlar_en.jsonl"   # İngilizce genişleme (varsa)
HIBRIT_ESIK = float(__import__("os").environ.get("HIBRIT_ESIK", 0.6))  # dev kümesinde seçildi
EK_UNVAN_ESIK = 0.5   # GLiNER ek unvan güven eşiği
CIKTI = KOK / "results" / "cikarimlar"


def _yontemler():
    from src.ner.ince_ayar import MODELLER, ince_cikar
    from src.ner.modeller import b1_cikar, b2_cikar
    from src.rules.kurallar import cikar as kural_tr
    from src.rules.kurallar_en import cikar as kural_en

    def kural_cikar(metin, dil="tr"):
        return kural_en(metin) if dil == "en" else kural_tr(metin)

    def hibrit(metin, dil="tr"):
        k = kural_cikar(metin, dil)
        g = b2_cikar(metin, baglam=True, dil=dil)
        b = b1_cikar(metin, dil=dil)
        # şehir: kural ∪ BERT-LOC ; deneyim & maaş: kural ; pozisyon: kural (+ GLiNER ek unvanlar)
        # beceri: kural ∪ GLiNER(sözlükte olan ya da güvenli)
        from src.normalize.normal import beceri_desenleri
        sozluk_adlari = {a for a, _ in beceri_desenleri(dil)}
        # GLiNER becerisi: sözlükte varsa doğrudan; sözlük dışıysa yalnız yüksek güvenle (>= HIBRIT_ESIK)
        return ([x for x in k if x["alan"] in ("pozisyon", "deneyim", "maas", "sehir", "beceri")] +
                [x for x in b if x["alan"] == "sehir"] +
                [x for x in g if x["alan"] == "beceri" and
                 (x["deger"] in sozluk_adlari or x.get("guven", 0) >= HIBRIT_ESIK)] +
                # pozisyon: ana unvan kuraldan; GLiNER'in metinde bulduğu diğer unvanlar 'ek' olarak
                # (aramada meslek grubu genişletmesi için; değerlendirmeye girmez)
                [dict(x, alan="pozisyon_ek") for x in g if x["alan"] == "pozisyon" and x.get("guven", 0) >= EK_UNVAN_ESIK])

    return {
        "kural": kural_cikar,
        "ner_bert": lambda m, dil="tr": b1_cikar(m, baglam=False, dil=dil),
        "ner_gliner": lambda m, dil="tr": b2_cikar(m, baglam=False, dil=dil),
        "ner_gliner_baglam": lambda m, dil="tr": b2_cikar(m, baglam=True, dil=dil),
        "hibrit": hibrit,
        # ince ayarlı modeller (modeller/ klasörü varsa; ağırlıklar depoya konmaz, scripts/ince_ayar.py ile üretilir)
        **{f"{ad}_ince": (lambda m, dil="tr", ad=ad: ince_cikar(ad, m, dil)) for ad in ("gliner", "berturk")
           if (MODELLER / f"{ad}_ince" / "ayar.json").exists()},
    }


def cikar_hepsi(metin: str, dil: str = "tr") -> dict[str, list[dict]]:
    """Canlı ilanlar için: modeller BİR kez çalışır, beş yöntemin çıktısı bundan türetilir
    (B2 saf = B2+ ile aynı aralıklar, deneyim niteliği 'istenen'; hibrit = alan bazlı birleşim)."""
    from src.ner.modeller import b1_cikar, b2_cikar
    from src.normalize.normal import beceri_desenleri
    from src.rules.kurallar import cikar as kural_tr
    from src.rules.kurallar_en import cikar as kural_en
    k = kural_en(metin) if dil == "en" else kural_tr(metin)
    g = b2_cikar(metin, baglam=True, dil=dil)
    b = b1_cikar(metin, dil=dil)
    g_saf = [dict(x, nitelik="istenen") if x["alan"] == "deneyim" else x for x in g]
    sozluk_adlari = {a for a, _ in beceri_desenleri(dil)}
    hibrit = ([x for x in k if x["alan"] in ("pozisyon", "deneyim", "maas", "sehir", "beceri")] +
              [x for x in b if x["alan"] == "sehir"] +
              [x for x in g if x["alan"] == "beceri" and
               (x["deger"] in sozluk_adlari or x.get("guven", 0) >= HIBRIT_ESIK)] +
              [dict(x, alan="pozisyon_ek") for x in g if x["alan"] == "pozisyon" and x.get("guven", 0) >= EK_UNVAN_ESIK])
    return {"kural": k, "ner_bert": b, "ner_gliner": g_saf, "ner_gliner_baglam": g, "hibrit": hibrit}


def _jsonla(o):
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


def tum_ilanlar() -> list[dict]:
    """Türkçe ilanlar (dil='tr') + varsa İngilizce genişleme ilanları (dil='en')."""
    out = []
    for yol, dil in ((ILANLAR, "tr"), (ILANLAR_EN, "en")):
        if yol.exists():
            for x in yol.read_text(encoding="utf-8").rstrip("\n").split("\n"):
                if x.strip():
                    d = json.loads(x)
                    d.setdefault("dil", dil)
                    out.append(d)
    return out


def calistir(yontem_adlari: list[str] | None = None) -> None:
    ilanlar = tum_ilanlar()
    yontemler = _yontemler()
    CIKTI.mkdir(parents=True, exist_ok=True)
    sureler = {}
    for ad in yontem_adlari or list(yontemler):
        fn = yontemler[ad]
        fn(ilanlar[0]["metin"])  # ısınma (model yükleme süresini ölçüme katma)
        t0 = time.perf_counter()
        with (CIKTI / f"{ad}.jsonl").open("w", encoding="utf-8") as f:
            for il in ilanlar:
                bulgular = fn(il["metin"], il.get("dil", "tr"))
                f.write(json.dumps({"id": il["id"], "kume": il["kume"], "bulgular": bulgular,
                                    "ozet": ozetle(bulgular)}, ensure_ascii=False, default=_jsonla) + "\n")
        sureler[ad] = round(len(ilanlar) / (time.perf_counter() - t0), 1)
        print(f"{ad:20s} {sureler[ad]:>8} ilan/sn")
    yol = KOK / "results" / "hiz.json"
    eski = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    eski.update(sureler)
    yol.write_text(json.dumps(eski, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--yontem", nargs="*")
    calistir(ap.parse_args().yontem)
