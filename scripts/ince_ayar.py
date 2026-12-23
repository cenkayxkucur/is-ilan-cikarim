"""GLiNER ve BERTurk ince ayarı. Tur (epoch) ve eşik YALNIZ 25 ilanlık geliştirme kümesinde seçilir; test kümesi burada
hiç okunmaz.

    uv run python scripts/ince_ayar.py gliner      # öğrenci etiketleriyle (data/egitim/etiketler_*.json, durum=tamam)
    uv run python scripts/ince_ayar.py berturk
    uv run python scripts/ince_ayar.py gliner --deneme   # etiket beklemeden hattı sınar (hibrit önerileriyle, 1 tur, kaydetmez)
"""
import argparse
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
import torch  # noqa: E402

from src.common.ozet import ozetle  # noqa: E402
from src.common.metin import tr_lower  # noqa: E402
from src.eval.degerlendir import ilan_sayimlari, prf, toplam, yukle_altin  # noqa: E402
from src.ner.ince_ayar import (BIO, GLINER_AD, GLINER_BECERI, YUMUSAK, beceri_etiketi, MODELLER, PARCA, TABAN, TURLER, berturk_araliklari,  # noqa: E402
                               bulgulara, gliner_araliklari)
from src.ner.modeller import _parcalar  # noqa: E402
from src.normalize.egitim import egitim_araliklari, egitim_normalize  # noqa: E402
from src.normalize.normal import deneyim_degeri  # noqa: E402

ETIKETLER = list(dict.fromkeys([*GLINER_AD.values(), *GLINER_BECERI.values()]))
ESIKLER = [0.3, 0.4, 0.5, 0.6, 0.7]
SECIM = ["sehir", "deneyim_istenen", "beceriler", "pozisyon_gevsek", "maas"]   # seçim ölçütü: havuzlanmış mikro F1
AYAR = {"gliner": {"tur": 12, "batch": 8, "lr": 1e-5, "lr_bas": 5e-5}, "berturk": {"tur": 20, "batch": 16, "lr": 3e-5, "lr_bas": 3e-4}}


def egitim_verisi(deneme: bool):
    """[(id, metin, [(bas, son, tur)])]. İki kişi aynı ilanı bitirdiyse ilk dosyadaki alınır; uyum ayrıca yazılır."""
    ilan = {i["id"]: i for i in json.loads((KOK / "data/egitim/ilanlar.json").read_text(encoding="utf-8"))}
    if deneme:
        secilen = {k: i["oneri"] for k, i in ilan.items()}
    else:
        secilen, say = {}, Counter()
        for f in sorted((KOK / "data/egitim").glob("etiketler_*.json")):
            for k, e in json.loads(f.read_text(encoding="utf-8")).items():
                if e["durum"] != "tamam" or k not in ilan:
                    continue
                if k in secilen:
                    a, b = ({(x["bas"], x["son"], x["tur"]) for x in s} for s in (secilen[k], e["araliklar"]))
                    say["ortak ilan"] += 1
                    say["kesisim"] += len(a & b)
                    say["toplam"] += len(a) + len(b)
                else:
                    secilen[k] = e["araliklar"]
                    say[f.stem] += 1
        print("etiketler:", dict(say), *([f"aralık uyumu F1={2 * say['kesisim'] / say['toplam']:.2f}"] if say["toplam"] else []))
        ka = Counter(x["kaynak"] for a in secilen.values() for x in a)
        print("aralık kaynağı:", dict(ka))
    # Etiket dosyası değişmeden küçük uyumlaştırma: süresi olmayan deneyim -> tecrube; seviyesi olmayan eğitim -> bolum;
    # birden çok seviyeyi kapsayan uzun eğitim aralığı -> seviye başına bir aralık.
    out, degisen, yumusak = [], [], []
    for k, a in secilen.items():
        ar = []
        for x in a:
            b, s, m = x["bas"], x["son"], ilan[k]["metin"]
            t, ham = x["tur"].split("_")[0], m[b:s]
            if t == "beceri" and YUMUSAK.search(tr_lower(ham)):   # kılavuz dışı: kişilik özelliği
                yumusak.append(ham)
                continue
            if t == "deneyim" and deneyim_degeri(ham) is None:
                t = "tecrube"
            elif t == "egitim" and egitim_normalize(ham) is None:
                t = "bolum"
            elif t == "egitim" and len(egitim_araliklari(ham)) > 1:
                ar += [(b + c, b + d, t) for c, d in egitim_araliklari(ham)]
                degisen.append(ham)
                continue
            if t != x["tur"].split("_")[0]:
                degisen.append(f"{ham} -> {t}")
            ar.append((b, s, t))
        out.append((k, ilan[k]["metin"], ar))
    if yumusak:
        print(f"kılavuz gereği beceri sayılmayan {len(yumusak)} kişilik özelliği:", yumusak)
    if degisen:
        print(f"uyumlaştırılan {len(degisen)} aralık:", degisen[:12])
    return out


def parcala(veri):
    for _, metin, ar in veri:
        for ofs, p in _parcalar(metin, PARCA):
            yield p, [(b - ofs, s - ofs, t) for b, s, t in ar if b >= ofs and s <= ofs + len(p)]


def gliner_hazirla(veri):
    from gliner import GLiNER
    model = GLiNER.from_pretrained(TABAN["gliner"], local_files_only=True)
    ayir, ornek, kayip = model.data_processor.words_splitter, [], 0
    for p, ar in parcala(veri):
        w = list(ayir(p))
        ner = []
        for b, s, t in ar:
            i = [k for k, (_, x, y) in enumerate(w) if x < s and y > b]
            if i and i[-1] - i[0] < model.config.max_width:
                ner.append([i[0], i[-1], beceri_etiketi(p[b:s]) if t == "beceri" else GLINER_AD[t]])
            else:
                kayip += 1
        if w:
            ornek.append({"tokenized_text": [x[0] for x in w], "ner": ner})
    print(f"GLiNER: {len(ornek)} parça, {sum(len(o['ner']) for o in ornek)} aralık ({kayip} aralık 12 sözcükten uzun, atlandı)")
    toplayici = model._create_data_collator()

    def topla(grup):   # her parçada bütün türler sorulur: o parçada olmayan türler olumsuz örnektir
        return toplayici(grup, entity_types=[ETIKETLER] * len(grup))
    return model, None, ornek, topla, lambda b: model(alpha=0.75, gamma=2.0, reduction="mean", **b).loss


def berturk_hazirla(veri):
    from transformers import AutoModelForTokenClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(TABAN["berturk"])
    model = AutoModelForTokenClassification.from_pretrained(TABAN["berturk"], num_labels=len(BIO), ignore_mismatched_sizes=True,
                                                            id2label=dict(enumerate(BIO)), label2id={b: i for i, b in enumerate(BIO)})
    ornek, bulunan = [], 0
    for p, ar in parcala(veri):
        g = tok(p, truncation=True, max_length=512, return_offsets_mapping=True)
        etk, onceki, gorulen = [], None, set()
        for w, (a, b) in zip(g.word_ids(), g["offset_mapping"]):
            if w is None or w == onceki:
                etk.append(-100)
                continue
            onceki = w
            es = next(((k, t) for k, (x, y, t) in enumerate(ar) if a < y and b > x), None)
            etk.append(0 if es is None else BIO.index(("I-" if es[0] in gorulen else "B-") + es[1]))
            if es:
                gorulen.add(es[0])
        bulunan += len(gorulen)
        ornek.append({"input_ids": g["input_ids"], "attention_mask": g["attention_mask"], "labels": etk})
    print(f"BERTurk: {len(ornek)} parça, {bulunan} aralık")

    def topla(grup):
        n = max(len(o["input_ids"]) for o in grup)
        dol = {"input_ids": tok.pad_token_id, "attention_mask": 0, "labels": -100}
        return {k: torch.tensor([o[k] + [d] * (n - len(o[k])) for o in grup]) for k, d in dol.items()}
    return model, tok, ornek, topla, lambda b: model(**b).loss


def dev_olc(ad, model, tok, metin, altin):
    """Her eşik için dev puanı: (seçim F1, eşik, alan F1'leri). Aralıklar bir kez en düşük eşikle çıkarılır."""
    model.eval()
    idler = list(altin)
    ar = gliner_araliklari(model, [metin[i] for i in idler], min(ESIKLER)) if ad == "gliner" else \
        berturk_araliklari(model, tok, [metin[i] for i in idler])
    out = []
    for e in ESIKLER if ad == "gliner" else [0.0, *ESIKLER]:
        s = [ilan_sayimlari(ozetle(bulgulara(metin[i], [x for x in a if x[3] >= e], ad), meslek=False), altin[i])
             for i, a in zip(idler, ar)]
        havuz = [sum(t) for t in zip(*(toplam(s, a) for a in SECIM))]
        out.append((prf(*havuz)[2], e, {a: round(prf(*toplam(s, a))[2], 2) for a in SECIM}))
    return out


def kur(ad, veri, ayar):
    """Modeli, iyileştiriciyi ve tek turluk eğitim fonksiyonunu kurar -> (model, tok, örnekler, bir_tur)."""
    model, tok, ornek, topla, kayip = (gliner_hazirla if ad == "gliner" else berturk_hazirla)(veri)
    model.to("cuda")
    taban = [p for n, p in model.named_parameters() if p.requires_grad and ("bert_layer" in n or n.startswith("bert."))]
    kimlik = {id(p) for p in taban}
    bas = [p for p in model.parameters() if p.requires_grad and id(p) not in kimlik]
    assert taban and bas
    opt = torch.optim.AdamW([{"params": taban, "lr": ayar["lr"]}, {"params": bas, "lr": ayar["lr_bas"]}], weight_decay=0.01)
    adim = ayar["tur"] * -(-len(ornek) // ayar["batch"])
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda k: min((k + 1) / max(1, adim // 10), max(0.0, (adim - k) / adim)))

    def bir_tur() -> float:
        model.train()
        random.shuffle(ornek)
        top, n = 0.0, 0
        for k in range(0, len(ornek), ayar["batch"]):
            b = {x: (y.to("cuda") if hasattr(y, "to") else y) for x, y in topla(ornek[k:k + ayar["batch"]]).items()}
            with torch.autocast("cuda", dtype=torch.bfloat16):
                l = kayip(b)
            assert torch.isfinite(l), "kayıp sonsuz"
            l.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); plan.step(); opt.zero_grad()
            top, n = top + l.item(), n + 1
        return top / n
    return model, tok, ornek, bir_tur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["gliner", "berturk"])
    ap.add_argument("--deneme", action="store_true")
    ap.add_argument("--tur", type=int, help="tur sayısını değiştirir (deneme varsayılanı 1)")
    ap.add_argument("--tohum", type=int, default=2026)
    a = ap.parse_args()
    ayar = AYAR[a.model] | ({"tur": a.tur or 1} if a.deneme else {"tur": a.tur} if a.tur else {})
    random.seed(a.tohum)
    torch.manual_seed(a.tohum)
    veri = egitim_verisi(a.deneme)
    assert len(veri) >= 20, f"yalnız {len(veri)} tamamlanmış ilan var"
    altin = yukle_altin("dev")
    assert not {v[0] for v in veri} & set(altin), "geliştirme kümesi eğitime karışmış"
    metin = {d["id"]: d["metin"] for d in map(json.loads, filter(str.strip, (
        KOK / "data/interim/ilanlar.jsonl").read_text(encoding="utf-8").split("\n"))) if d["id"] in altin}
    print("eğitim:", len(veri), "ilan;", dict(Counter(t for *_, r in veri for *_, t in r)))
    model, tok, ornek, bir_tur = kur(a.model, veri, ayar)
    gecmis, en_iyi, agirlik = [], (-1.0,), None
    if a.model == "gliner":
        f, e, al = max(dev_olc(a.model, model, tok, metin, altin), key=lambda x: x[0])
        print(f"tur  0 (eğitimsiz taban) dev F1={f:.3f} eşik={e} {al}")
        gecmis.append({"tur": 0, "F1": f, "esik": e, "alan": al})
    for t in range(1, ayar["tur"] + 1):
        t0 = time.time()
        kayip_ort = bir_tur()
        sn = time.time() - t0
        f, e, al = max(dev_olc(a.model, model, tok, metin, altin), key=lambda x: x[0])
        gecmis.append({"tur": t, "kayip": kayip_ort, "F1": f, "esik": e, "alan": al})
        print(f"tur {t:2d} kayıp={kayip_ort:.4f} dev F1={f:.3f} eşik={e} {al} ({sn:.0f} sn eğitim)", flush=True)
        if f > en_iyi[0] and not a.deneme:
            en_iyi, agirlik = (f, e, t), {x: y.detach().cpu().clone() for x, y in model.state_dict().items()}
    print(f"en yüksek GPU belleği: {torch.cuda.max_memory_allocated() / 1e9:.1f} GB")
    if a.deneme:
        print("deneme bitti; model kaydedilmedi")
        return
    model.load_state_dict(agirlik)
    yol = MODELLER / (f"{a.model}_ince" if a.tohum == 2026 else f"{a.model}_ince_t{a.tohum}")   # 2026: ana model
    yol.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(yol))
    if tok:
        tok.save_pretrained(yol)
    bilgi = {"taban": TABAN[a.model], "esik": en_iyi[1], "tur": en_iyi[2], "dev_F1": en_iyi[0], "tohum": a.tohum,
             "egitim_ilan": len(veri), "aralik": Counter(t for *_, r in veri for *_, t in r), "ayar": ayar, "gecmis": gecmis}
    (yol / "ayar.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=1), encoding="utf-8")
    print("kaydedildi:", yol, "seçilen:", en_iyi)


if __name__ == "__main__":
    main()
