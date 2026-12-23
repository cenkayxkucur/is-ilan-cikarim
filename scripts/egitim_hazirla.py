"""İnce ayar (GLiNER / BERTurk) için etiketlenecek Türkçe ilanları hazırlar.

Kaynak: 150 ilanlık geliştirme havuzunun altın etiketli 25'i DIŞINDA kalan ilanlar. Test kümesiyle (50) ve geliştirme
kümesiyle (25) neredeyse aynı metne sahip ilanlar çıkarılır (sızıntı önlemi). Her ilana kaynağın API'sindeki BÜTÜN kart
alanları eklenir. Ön etiket: hibrit sistemin bulguları (etiketleyen düzeltir; kaynağı 'oneri' olarak saklanır).

    uv run python scripts/egitim_hazirla.py   -> data/egitim/ilanlar.json
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from rapidfuzz import fuzz

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from src.common.metin import cumleler  # noqa: E402
from src.normalize.aday_sarti import sart_araliklari, tecrube_araliklari  # noqa: E402
from src.normalize.egitim import bolum_araliklari, egitim_araliklari  # noqa: E402

CIKTI = KOK / "data" / "egitim" / "ilanlar.json"
ESIK_BENZER = 85   # rapidfuzz token_set_ratio
KART = [("company", "Şirket"), ("city", "Şehir"), ("district", "İlçe"), ("salary", "Maaş aralığı (TL)"),
        ("work_type", "Çalışma şekli"), ("position", "Pozisyon"), ("sector", "Sektör"),
        ("experience_level", "Tecrübe"), ("education_level", "Eğitim seviyesi"),
        ("vacancy_count", "Alınacak kişi"), ("published_at", "Yayın tarihi"), ("expires_at", "Yayın bitişi (API; sayfada görünmez)")]


def jsonl(yol):
    return [json.loads(x) for x in (KOK / yol).read_text(encoding="utf-8").split("\n") if x.strip()]


def oneriler(bulgular, metin):
    """Hibrit bulguları + eğitim ve aday şartı ifadeleri -> çakışmasız aralıklar (uzun olan kalır)."""
    # öncelik: eğitim/bölüm/şart kalıpları > hibrit bulguları > süresiz deneyim (içinde beceri varsa beceri kalır)
    kalip = [(b, s, t) for t, f in (("egitim", egitim_araliklari), ("bolum", bolum_araliklari), ("sart", sart_araliklari))
             for b, s in f(metin)]
    aday = []
    for b in bulgular:
        if b["alan"] not in ("pozisyon", "sehir", "deneyim", "beceri", "maas"):
            continue
        bas, son = b["bas"], b["son"]
        while bas < son and metin[bas].isspace():
            bas += 1
        while son > bas and metin[son - 1].isspace():
            son -= 1
        tur = b["alan"] if b["alan"] != "deneyim" else ("deneyim_tercih" if b.get("nitelik") == "tercih" else "deneyim_istenen")
        if bas < son:
            aday.append((bas, son, tur))
    secilen = []
    for grup in (kalip, aday, [(b, s, "tecrube") for b, s in tecrube_araliklari(metin)]):
        for bas, son, tur in sorted(set(grup), key=lambda x: (x[0] - x[1], x[0], x[2] != "pozisyon", x[2])):
            if all(son <= b or bas >= s or (tur == "pozisyon" and t == "sart") for b, s, t in secilen):
                secilen = [z for z in secilen if son <= z[0] or bas >= z[1]] + [(bas, son, tur)]
    return [{"bas": b, "son": s, "tur": t, "kaynak": "oneri"} for b, s, t in sorted(secilen)]


def main():
    ilanlar = jsonl("data/interim/ilanlar.jsonl")
    ham = {f"isbul_{d['slug'].rsplit('-', 1)[-1]}": d for d in jsonl("data/raw/isbul_detaylar.jsonl")}
    hibrit = {d["id"]: d["bulgular"] for d in jsonl("results/cikarimlar/hibrit.jsonl")}
    if not (KOK / "data/gold/dev.jsonl").exists():
        sys.exit("data/gold/dev.jsonl yok: önce geliştirme kümesini etiketleyin (docs/KURULUM.md, 4. bölüm)")
    dev = {d["id"] for d in jsonl("data/gold/dev.jsonl")}
    olcum = [i for i in ilanlar if i["kume"] == "test" or i["id"] in dev]
    havuz, atilan = [], []
    for i in ilanlar:
        if i["kume"] == "test" or i["id"] in dev:
            continue
        skor, es = max((fuzz.token_set_ratio(i["metin"], t["metin"]), t["id"]) for t in olcum)
        (atilan if skor >= ESIK_BENZER else havuz).append((i, round(skor), es))
    # sektörler arasında sırayla: yarıda bırakılsa da çeşitlilik korunur
    rnd, grup = random.Random(2026), defaultdict(list)
    for i, _, _ in havuz:
        grup[i["site_alanlari"]["sector"] or "Diğer"].append(i)
    for g in grup.values():
        rnd.shuffle(g)
    adlar, sira = sorted(grup), []
    rnd.shuffle(adlar)
    while any(grup.values()):
        sira += [grup[a].pop() for a in adlar if grup[a]]
    out = []
    for i in sira:
        d, m = ham[i["id"]], i["metin"]
        kart = [[ad, str(d[k])[:10] if k.endswith("_at") else str(d[k])] for k, ad in KART if d.get(k) not in (None, "")]
        out.append({"id": i["id"], "baslik": i["baslik"], "url": i["url"], "metin": m, "kart": kart,
                    "kart_bos": [ad for k, ad in KART if d.get(k) in (None, "")],
                    "satir": sorted({b for b, _ in cumleler(m)} - {0}), "oneri": oneriler(hibrit[i["id"]], m)})
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} ilan -> {CIKTI}; ölçüm kümelerine çok benzediği için çıkarılan: "
          f"{[(i['id'], s, e) for i, s, e in atilan]}")
    print("öneri sayısı:", dict(Counter(o["tur"] for i in out for o in i["oneri"])))
    print("kartta boş:", dict(Counter(b for i in out for b in i["kart_bos"])))


if __name__ == "__main__":
    main()
