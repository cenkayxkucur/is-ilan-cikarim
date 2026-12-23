"""Meslek grubu eşlemesinin değerlendirmesi ve benzerlik eşiğinin seçimi.

Altın: altın pozisyonlara Claude'un atadığı aile(ler) (aşağıda; data/gold/meslek.jsonl'e yazılır).
Deney:
  1) Eşik seçimi: YALNIZ benzerlik katmanı, geliştirme kümesinde (TR dev 25) 0.80–0.95 taranır.
  2) Test (TR 50 + EN 25), girdi = altın pozisyon: sözlük / benzerlik / sözlük+benzerlik yedeği.
  3) Uçtan uca (girdi = sistemin çıkardığı pozisyon + ek unvanlar): kural ve hibrit.
    uv run python scripts/meslek_degerlendir.py
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from src.normalize.meslek import benzerlik_eslestir, meslek_gruplari, sozluk_eslestir  # noqa: E402

ALTIN = {
    # --- TR geliştirme (eşik seçimi) ---
    "isbul_100982": ["muhasebe_finans"], "isbul_100835": ["egitim"], "isbul_101870": ["ofis"],
    "isbul_102136": ["sofor"], "isbul_102113": ["muhendislik"], "isbul_102423": ["saglik"],
    "isbul_101212": ["uretim"], "isbul_102244": ["lojistik"], "isbul_102543": ["satis", "lojistik"],
    "isbul_102233": ["uretim"], "isbul_100694": ["muhasebe_finans"], "isbul_100686": ["ofis"],
    "isbul_102561": ["pazarlama"], "isbul_102100": ["muhasebe_finans"], "isbul_101107": ["satis"],
    "isbul_100677": ["muhasebe_finans"], "isbul_100620": ["perakende"], "isbul_101171": ["ofis"],
    "isbul_100626": ["sofor"], "isbul_102396": ["guzellik"], "isbul_100915": ["perakende"],
    "isbul_102196": ["sofor"], "isbul_102453": ["muhasebe_finans"], "isbul_100796": ["guvenlik_temizlik"],
    "isbul_100932": ["musteri"],
    # --- TR test ---
    "isbul_101100": [], "isbul_102126": ["sofor"], "isbul_102229": ["usta"], "isbul_100919": ["uretim"],
    "isbul_101131": ["perakende", "guvenlik_temizlik"], "isbul_100962": ["usta"], "isbul_102405": ["musteri"],
    "isbul_100797": ["sanat_medya"], "isbul_102473": ["usta"], "isbul_100986": ["tekstil"],
    "isbul_101080": ["usta", "uretim"], "isbul_101022": ["satis"], "isbul_101892": ["ofis"],
    "isbul_101153": ["satis", "perakende"], "isbul_100877": ["pazarlama"], "isbul_100790": ["ofis"],
    "isbul_100757": ["lojistik"], "isbul_100710": ["pazarlama"], "isbul_100627": ["muhendislik"],
    "isbul_101168": ["uretim"], "isbul_102538": ["guvenlik_temizlik"], "isbul_102261": ["satis"],
    "isbul_100676": ["musteri"], "isbul_101182": ["usta"], "isbul_102394": ["satis"],
    "isbul_102149": ["muhasebe_finans"], "isbul_101941": ["ofis"], "isbul_101081": ["usta"],
    "isbul_100861": ["satis"], "isbul_102424": ["saglik"], "isbul_102488": ["yiyecek"],
    "isbul_101220": ["muhasebe_finans"], "isbul_101096": ["isg"], "isbul_100975": ["sanat_medya"],
    "isbul_100772": ["pazarlama"], "isbul_100898": ["uretim"], "isbul_102146": ["sofor"],
    "isbul_102087": ["satis"], "isbul_100670": ["muhasebe_finans", "lojistik"], "isbul_100603": ["usta"],
    "isbul_101000": [], "isbul_101209": ["sanat_medya", "ofis"], "isbul_100697": ["yonetim"],
    "isbul_100782": ["sofor"], "isbul_100647": ["muhendislik"], "isbul_102401": ["pazarlama"],
    "isbul_101089": ["satis"], "isbul_100916": ["satis", "perakende"], "isbul_101215": ["musteri"],
    "isbul_102138": ["veri_yz"],
    # --- EN test ---
    "arbeitnow_283936": ["veri_yz"], "remotive_1680495": ["ofis"], "arbeitnow_421894": ["yazilim"],
    "remotive_1749306": ["pazarlama"], "arbeitnow_32579": ["arastirma"], "remotive_2091177": [],
    "arbeitnow_170200": ["pazarlama", "veri_yz"], "arbeitnow_394786": ["tasarim"],
    "arbeitnow_440954": ["pazarlama"], "arbeitnow_256120": ["arastirma", "veri_yz"],
    "arbeitnow_347027": ["yazilim"], "arbeitnow_373222": ["yazilim"], "arbeitnow_406523": ["veri_yz", "arastirma"],
    "arbeitnow_84122": ["ofis"], "arbeitnow_205790": ["veri_yz", "muhendislik"], "arbeitnow_443742": ["bt_altyapi"],
    "arbeitnow_136744": ["musteri"], "arbeitnow_251906": ["muhendislik"], "arbeitnow_68007": ["satis"],
    "arbeitnow_8841": ["muhasebe_finans"], "arbeitnow_196630": ["bt_altyapi", "yazilim"],
    "arbeitnow_429865": ["bt_altyapi"], "arbeitnow_215001": ["hukuk"], "arbeitnow_205945": ["pazarlama"],
    "arbeitnow_184287": ["muhasebe_finans"],
}


def altin_pozisyonlar(kume):
    return {d["id"]: d["pozisyon"] for d in map(json.loads, (KOK / f"data/gold/{kume}.jsonl").read_text(
        encoding="utf-8").rstrip("\n").split("\n"))}


def prf(tahmin: dict, kume_idler) -> dict:
    tp = fp = fn = 0
    for i in kume_idler:
        P, G = set(tahmin.get(i) or []), set(ALTIN[i])
        tp, fp, fn = tp + len(P & G), fp + len(P - G), fn + len(G - P)
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    return {"P": round(p, 3), "R": round(r, 3), "F1": round(2 * p * r / (p + r) if p + r else 0, 3)}


def main():
    out = KOK / "data" / "gold" / "meslek.jsonl"
    out.write_text("".join(json.dumps({"id": i, "meslekler": m}, ensure_ascii=False) + "\n"
                           for i, m in ALTIN.items()), encoding="utf-8")
    dev = altin_pozisyonlar("dev")
    test = altin_pozisyonlar("test") | altin_pozisyonlar("en_test")
    kumeler = {"TR test": list(altin_pozisyonlar("test")), "EN test": list(altin_pozisyonlar("en_test"))}

    # 1) eşik seçimi (yalnız benzerlik, dev)
    skorlar = {i: benzerlik_eslestir(p or "", esik=0.0) for i, p in dev.items()}
    izgara = []
    for e in [x / 100 for x in range(80, 96)]:
        t = {i: [g] if g and s >= e else [] for i, (g, s, _) in skorlar.items()}
        izgara.append((e, prf(t, list(dev))))
    en_iyi = max(izgara, key=lambda x: (x[1]["F1"], x[0]))
    print("Eşik ızgarası (dev, yalnız benzerlik):", [(e, m["F1"]) for e, m in izgara])
    print("Seçilen eşik:", en_iyi)

    # 2) altın pozisyon girdisiyle
    sozluk_t = {i: list(sozluk_eslestir(p or "")) for i, p in test.items()}
    bs = {i: benzerlik_eslestir(p, esik=en_iyi[0]) if p else (None, 0.0, "") for i, p in test.items()}
    benz_t = {i: [g] if g else [] for i, (g, _, _) in bs.items()}
    birlesik_t = {i: (sozluk_t[i] or benz_t[i]) for i in test}

    # 3) uçtan uca: sistem pozisyonu (+ hibritte ek unvanlar)
    uctan = {}
    for y in ("kural", "hibrit"):
        oz = {d["id"]: d["ozet"] for d in map(json.loads, (KOK / f"results/cikarimlar/{y}.jsonl").read_text(
            encoding="utf-8").rstrip("\n").split("\n"))}
        uctan[y] = {i: list(meslek_gruplari(oz[i].get("pozisyon"), *(oz[i].get("ek_pozisyonlar") or [])))
                    for i in test}

    satir = ["| Girdi / yöntem | TR test (50) P / R / **F1** | EN test (25) P / R / **F1** |", "|---|---|---|"]
    def hucre(t, k):
        m = prf(t, kumeler[k])
        return f"{m['P']:.2f} / {m['R']:.2f} / **{m['F1']:.2f}**"
    for ad, t in (("Altın pozisyon → sözlük", sozluk_t), (f"Altın pozisyon → benzerlik (eşik {en_iyi[0]})", benz_t),
                  ("Altın pozisyon → sözlük + benzerlik yedeği", birlesik_t),
                  ("Uçtan uca: A · Kural pozisyonu", uctan["kural"]),
                  ("Uçtan uca: C · Hibrit (kural + GLiNER ek unvanlar)", uctan["hibrit"])):
        satir.append(f"| {ad} | {hucre(t, 'TR test')} | {hucre(t, 'EN test')} |")
    yedek = [i for i in test if not sozluk_t[i] and benz_t[i]]
    ornek = "; ".join(f"`{test[i]}` → {benz_t[i][0]} ({bs[i][2]} @ " +
                      f"{benzerlik_eslestir(test[i] or '', esik=0)[1]:.2f}; altın: {ALTIN[i] or '∅'})" for i in yedek)
    md = ("\n".join(satir) + f"\n\nEşik geliştirme kümesinde seçildi: {en_iyi[0]} (yalnız benzerlik F1 = "
          f"{en_iyi[1]['F1']:.2f}). Benzerlik yedeğinin devreye girdiği test unvanları: {ornek or 'yok'}.")
    (KOK / "results/tablolar/meslek_deneyi.md").write_text(md, encoding="utf-8")
    (KOK / "results/tablolar/meslek_deneyi.json").write_text(json.dumps(
        {"esik": en_iyi[0], "izgara": izgara}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
