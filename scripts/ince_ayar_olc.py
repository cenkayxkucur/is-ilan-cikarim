"""İnce ayarlı modellerin ek ölçümleri -> results/tablolar/ince_ayar.json + ince_ayar.md

 1) tohum  : üç eğitim tohumunun geliştirme ve test F1'leri (ana model baştan 2026; en iyi tohum seçilmez)
 2) uyum   : aynı modellerin EĞİTİM ilanlarındaki aralık F1'i (ezber göstergesi, başarı ölçüsü değildir)
 3) cv     : 51 etiketli ilanda 5 katlı çapraz doğrulama, tür bazında aralık F1'i. Test kümesinde etiketi olmayan
             sınıflar (eğitim, bölüm, aday şartı, süresiz deneyim) yalnız burada ölçülür.
    uv run python scripts/ince_ayar_olc.py tohum | cv gliner | cv berturk | yaz
"""
import json
import random
import sys
from collections import defaultdict

import ince_ayar as I
import torch

from src.common.metin import KOK
from src.common.ozet import ozetle
from src.eval.degerlendir import ALANLAR, ilan_sayimlari, prf, toplam, yukle_altin
from src.ner.ince_ayar import MODELLER, TURLER, _yukle, berturk_araliklari, bulgulara, gliner_araliklari

CIKTI = KOK / "results" / "tablolar"
AD = {"gliner": "B3 · GLiNER", "berturk": "B4 · BERTurk"}
TUR_AD = {"pozisyon": "Pozisyon", "sehir": "Şehir", "deneyim": "Deneyim (süreli)", "beceri": "Beceri", "maas": "Maaş", "egitim": "Eğitim",
          "sart": "Aday şartı", "tecrube": "Deneyim (süresiz)", "bolum": "Bölüm"}


def tahmin(ad, model, tok, metinler, esik):
    return gliner_araliklari(model, metinler, esik) if ad == "gliner" else berturk_araliklari(model, tok, metinler, esik)


def aralik_say(altin, tah, say):
    """Tam (sınır + tür) ve örtüşen (aynı tür, ortak karakter; bire bir) eşleşme sayıları."""
    for t in TURLER:
        A, B = [x for x in altin if x[2] == t], [x for x in tah if x[2] == t]
        tam = len({x[:2] for x in A} & {x[:2] for x in B})
        kalan, ort = list(B), 0
        for x in A:
            y = next((y for y in kalan if y[0] < x[1] and x[0] < y[1]), None)
            if y:
                kalan.remove(y)
                ort += 1
        for k, v in zip(("tam", "ort", "altin", "tah"), (tam, ort, len(A), len(B))):
            say[t][k] += v


def f1(s, k):
    return 2 * s[k] / (s["altin"] + s["tah"]) if s["altin"] + s["tah"] else 0.0


def ozet_say(say):
    hepsi = {k: sum(s[k] for s in say.values()) for k in ("tam", "ort", "altin", "tah")}
    return {t: {"tam": f1(s, "tam"), "ortusen": f1(s, "ort"), "destek": s["altin"]} for t, s in [*say.items(), ("hepsi", hepsi)]}


def yaz(ad, veri):
    (CIKTI / f"ince_ayar_{ad}.json").write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")


def tohum():
    metin = {d["id"]: d["metin"] for d in map(json.loads, filter(str.strip, (
        KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").split("\n")))}
    egitim, out = I.egitim_verisi(False), {}
    for ad in AD:
        for t in (2026, 2027, 2028):
            m, tok, ayar = _yukle(ad, t)
            r = {"tur": ayar["tur"], "esik": ayar["esik"]}
            for kume in ("dev", "test"):
                g = yukle_altin(kume)
                ar = tahmin(ad, m, tok, [metin[i] for i in g], ayar["esik"])
                s = [ilan_sayimlari(ozetle(bulgulara(metin[i], a, ad), meslek=False), g[i]) for i, a in zip(g, ar)]
                r[kume] = {a: prf(*toplam(s, a))[2] for a in ALANLAR}
                r[kume]["makro"] = sum(v for a, v in r[kume].items() if a != "pozisyon_kati") / 6
            say = defaultdict(lambda: defaultdict(int))
            for (_, _, altin), a in zip(egitim, tahmin(ad, m, tok, [x[1] for x in egitim], ayar["esik"])):
                aralik_say(altin, a, say)
            r["egitim"] = ozet_say(say)
            out[f"{ad}_{t}"] = r
            _yukle.cache_clear()
            torch.cuda.empty_cache()
            print(ad, t, {k: round(v, 2) for k, v in r["test"].items()}, "eğitim", round(r["egitim"]["hepsi"]["tam"], 2), flush=True)
    yaz("tohum", out)


def cv(ad, kat=5):
    ayar = json.loads((MODELLER / f"{ad}_ince" / "ayar.json").read_text(encoding="utf-8"))   # tur ve eşik ana modelden (dev'de seçildi)
    veri = I.egitim_verisi(False)
    random.Random(2026).shuffle(veri)
    say = defaultdict(lambda: defaultdict(int))
    for k in range(kat):
        random.seed(2026)
        torch.manual_seed(2026)
        dis = veri[k::kat]
        ic = [x for x in veri if x not in dis]
        m, tok, _, bir_tur = I.kur(ad, ic, ayar["ayar"] | {"tur": ayar["ayar"]["tur"]})
        for _ in range(ayar["tur"]):
            bir_tur()
        m.eval()
        for (_, _, altin), a in zip(dis, tahmin(ad, m, tok, [x[1] for x in dis], ayar["esik"])):
            aralik_say(altin, a, say)
        del m, bir_tur
        torch.cuda.empty_cache()
        print("kat", k + 1, flush=True)
    yaz(f"cv_{ad}", ozet_say(say))
    print({t: (round(v["tam"], 2), round(v["ortusen"], 2), v["destek"]) for t, v in ozet_say(say).items()})


if __name__ == "__main__":
    tohum() if sys.argv[1] == "tohum" else cv(sys.argv[2])
