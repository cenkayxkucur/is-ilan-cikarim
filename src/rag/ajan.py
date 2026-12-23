"""Hafif Agentic RAG: yerel LLM + projenin kendi çıkarım veritabanı üzerinde araç çağırma.

Fikir: Klasik RAG metin parçalarını vektörle getirir. Burada getirme (retrieval) adımı, bilgi çıkarımı
sisteminin ürettiği YAPILANDIRILMIŞ alanlar (şehir, deneyim, beceri, maaş) ve SQLite FTS5 tam metin indeksi
üzerinden yapılır. LLM, soruyu çözmek için hangi aracı hangi filtrelerle çağıracağına kendisi karar verir
(ajan döngüsü), sonuçlara dayanarak ilan kimliklerini kaynak göstererek yanıt yazar.

    Kullanıcı sorusu ─► LLM ─(araç çağrısı JSON)─► ilan_ara / ilan_detay / istatistik ─► SQLite
         ▲                                                                       │
         └──────────────── araç sonucu (JSON) ◄──────────────────────────────────┘
    (en çok AZAMI_ADIM tur) ─► kaynaklı yanıt + kaynak doğrulama (uydurma kimlik kontrolü)

Model: Qwen/Qwen3-4B-Instruct-2507 (Apache-2.0, bf16 ≈ 8 GB VRAM, araç çağırma eğitimi var).
Neden yerel: API anahtarı ve ücret gerektirmez, ilan verisi makineden çıkmaz.

    uv run python -m src.rag.ajan "İstanbul'da Excel bilen muhasebe ilanları hangileri?"
"""
from __future__ import annotations

import functools
import json
import sqlite3
import sys

import regex as re

import src.common.ortam  # noqa: E402, F401  (.env: HF_HOME, API anahtarları)

from src.db.veritabani import ara, baglan  # noqa: E402
from src.normalize.meslek import gruplar, meslek_gruplari  # noqa: E402
from src.normalize.normal import beceri_kumesi, sehir_normalize  # noqa: E402

MODEL = "Qwen/Qwen3-4B-Instruct-2507"
YONTEM = "hibrit"          # test kümesinde en yüksek makro F1 (Türkçe)
AZAMI_ADIM = 5

SISTEM = """Sen bir iş ilanı arama asistanısın. Yanıtlarını YALNIZCA araçlardan gelen verilere dayandır.
Veritabanında sabit derlem (200 Türkçe isbul.net + 80 İngilizce) ve canlı kaynaklardan eklenen güncel ilanlar var; alanlar ilan
metinlerinden otomatik çıkarılmıştır (hatalı olabilir).
Kurallar:
- Önce uygun aracı çağır. Filtre değerlerini kullanıcının yazdığı gibi verebilirsin (araç normalize eder).
- HER ilan arama isteğinde sorgu_ile_ara aracını kullan ve kullanıcının arama cümlesini DEĞİŞTİRMEDEN ver
  (soru ekleri "listeler misin, var mı" kalabilir). Ve/veya, hariç, deneyim ve maaş koşullarını araç çözer;
  sen yorumlamaya çalışma. Yanıtın başında aracın 'yorum' alanını tek satırda yaz.
- "Karşılaştır" istenirse (maaş, şart) önce sorgu_ile_ara ile ilanları getir; maaş karşılaştırmasında sorguya
  "maaşı yazan" ekle (ör. sorgu="SRC belgesi isteyen, maaşı yazan şoför ilanları"). Sonra maaşları yan yana yaz ve en yükseği söyle.
- Yalnız araç sonucundaki ilanları yaz; sonuç boşsa "uyan ilan bulunamadı" de ve koşul dışı ilan listeleme.
- Kullanıcı "güncel / yeni / bugünkü" ilan isterse ya da sonuç azsa sorgu_ile_ara'yı guncel=true ile çağır.
  Sonuçlar yalnız yayında olan (günlük denetimde kapanmamış) ilanlardır.
- Sonuç azsa filtreleri gevşetip (ör. beceriyi anahtar kelimeye çevirip) bir kez daha dene.
- Yanıtta her ilanı köşeli parantez içinde kimliğiyle göster, ör. [isbul_101220]. Araçlardan gelmeyen
  kimlik ya da bilgi UYDURMA.
- Unvan sorularında benzer_pozisyonlar varsayılan olarak açıktır (aynı meslek grubundaki unvanlar da gelir,
  ör. "backend developer" -> yazılım geliştirme ailesi); kullanıcı yalnız tam unvanı isterse false ver.
- Yanıt biçimi: önce bir cümlelik özet (toplam kaç ilan bulundu), sonra en çok 8 ilan, her biri tek satır:
  "[kimlik] Başlık — şirket · şehir · deneyim · maaş · öne çıkan beceriler" (boş alanları yazma).
  Bağlantı (http), kaynak adı ve sonda tekrar ilan listesi YAZMA; bağlantıyı program ekler.
  Karşılaştırma ya da istatistik sorulduysa sayıları açıkça ver.
- Kullanıcı hangi dilde sorduysa o dilde yanıt ver."""

ARACLAR = [
    {"type": "function", "function": {
        "name": "sorgu_ile_ara",
        "description": "BİLEŞİK arama için önerilen araç: kullanıcının arama cümlesini (Türkçe ya da İngilizce) olduğu "
                       "gibi ver; projenin sorgu ayrıştırıcısı ve/veya gruplarını, hariçleri ('İstanbul hariç', "
                       "'not remote'), deneyim aralığını ve maaşı çözer, yorumu ve uyan ilanları döndürür.",
        "parameters": {"type": "object", "properties": {
            "sorgu": {"type": "string", "description": "Kullanıcının arama cümlesi, değiştirmeden"},
            "guncel": {"type": "boolean", "description": "true: önce canlı kaynaklardan güncel ilan getir"},
        }, "required": ["sorgu"]}}},
    {"type": "function", "function": {
        "name": "guncel_ilan_getir",
        "description": "İnternetteki API kaynaklarından (isbul.net, Arbeitnow, Remotive, RemoteOK, Jobicy, Himalayas, "
                       "şirket kariyer sayfaları) GÜNCEL ilanları getirip veritabanına ekler. Sonra sorgu_ile_ara ile ara.",
        "parameters": {"type": "object", "properties": {
            "anahtar_kelime": {"type": "string", "description": "Pozisyon ya da beceri (ör. 'muhasebe', 'python developer')"},
            "sehir": {"type": "string", "description": "Şehir (isteğe bağlı)"},
        }, "required": ["anahtar_kelime"]}}},
    {"type": "function", "function": {
        "name": "ilan_detay",
        "description": "Bir ilanın metninin başını ve çıkarılmış iş özetini getirir.",
        "parameters": {"type": "object", "properties": {"ilan_id": {"type": "string"}}, "required": ["ilan_id"]}}},
    {"type": "function", "function": {
        "name": "istatistik",
        "description": "Yalnız SAYIM: ilanlarda en sık geçen beceri, şehir ya da meslekleri sayar (ör. 'Ankara'da en çok istenen "
                       "beceriler'). Maaş ya da şart karşılaştırması için KULLANMA; onun için sorgu_ile_ara.",
        "parameters": {"type": "object", "properties": {
            "alan": {"type": "string", "enum": ["beceri", "sehir", "meslek"]},
            "sehirler": {"type": "array", "items": {"type": "string"}},
            "pozisyon": {"type": "string"},
            "dil": {"type": "string", "enum": ["tr", "en"]},
        }, "required": ["alan"]}}},
]


# ------------------------------------------------------------------ araçlar
def _sehirler(liste):
    out = []
    for s in liste or []:
        n = sehir_normalize(s) or sehir_normalize(s, "en")
        if n:
            out.append(n)
    return out or None


def _beceriler(liste):
    out = set()
    for b in liste or []:
        out |= beceri_kumesi(b) | beceri_kumesi(b, "en")
    return sorted(out) or None


def _satir(r: sqlite3.Row) -> dict:
    # Yer ve maaş: metinden çıkarılanla kaynağın ilan kartı birleştirilir (src/normalize/site.py)
    from src.normalize.site import maas_metni, yer_metni
    return {"id": r["id"], "baslik": r["baslik"], "sirket": r["sirket"], "kaynak": r["kaynak"], "url": r["url"],
            "dil": r["dil"], "calisma_sekli": r["kart_calisma"] if "kart_calisma" in r.keys() else None,
            "egitim": r["kart_egitim"] if "kart_egitim" in r.keys() else None,
            "sehir": yer_metni(r) or None, "deneyim_istenen": r["deneyim_istenen"],
            "deneyim_tercih": r["deneyim_tercih"], "maas": maas_metni(r) or None,
            "meslek": r["meslek_list"], "beceriler": (r["beceri_list"] or "")[:200],
            "canli": r["kume"] == "canli", "son_kontrol": r["son_kontrol"]}


def ilan_ara(con, sehirler=None, beceriler=None, beceri_hepsi=True, deneyim_yil=None,
             deneyim_modu="en_az_isteyen", maas_min=None, pozisyon=None, anahtar_kelime=None, dil=None,
             benzer_pozisyonlar=True, meslek_grubu=None):
    fts = None
    if anahtar_kelime:
        sozcukler = re.findall(r"\p{L}[\p{L}\d+#.]*", anahtar_kelime)
        fts = " OR ".join(f'"{s}"' for s in sozcukler) or None
    sonuc = ara(con, YONTEM, _sehirler(sehirler), _beceriler(beceriler), bool(beceri_hepsi),
                deneyim_yil, deneyim_modu or "en_az_isteyen", maas_min, fts, pozisyon, dil,
                benzer_pozisyonlar is not False, meslek_grubu or None)
    aileler = list(meslek_gruplari(pozisyon)) if pozisyon and benzer_pozisyonlar is not False else []
    return {"normalize_filtre": {"sehirler": _sehirler(sehirler), "beceriler": _beceriler(beceriler),
                                 "meslek_grubu_genisletme": aileler},
            "toplam": len(sonuc), "ilanlar": [_satir(r) for r in sonuc[:12]]}


def ilan_detay(con, ilan_id):
    il = con.execute("SELECT * FROM ilan WHERE id=?", (ilan_id,)).fetchone()
    if not il:
        return {"hata": f"{ilan_id} bulunamadı"}
    r = ara(con, YONTEM, dil=None)
    oz = next((_satir(x) for x in r if x["id"] == ilan_id), None)
    return {"id": ilan_id, "baslik": il["baslik"], "kaynak": il["kaynak"], "url": il["url"],
            "metin_basi": il["metin"][:1500], "ozet": oz}


def istatistik(con, alan, sehirler=None, pozisyon=None, dil=None):
    idler = [r["id"] for r in ara(con, YONTEM, _sehirler(sehirler), pozisyon=pozisyon, dil=dil)]
    if not idler:
        return {"toplam_ilan": 0, "sayim": []}
    tablo, kol = {"beceri": ("ozet_beceri", "beceri"), "sehir": ("ozet_sehir", "sehir"),
                  "meslek": ("ozet_meslek", "meslek")}[alan]
    q = (f"SELECT {kol}, COUNT(*) n FROM {tablo} WHERE yontem=? AND ilan_id IN ({','.join('?' * len(idler))}) "
         f"GROUP BY {kol} ORDER BY n DESC LIMIT 12")
    return {"toplam_ilan": len(idler), "sayim": [list(x) for x in con.execute(q, [YONTEM, *idler])]}


def sorgu_ile_ara(con, sorgu, guncel=False):
    from src.db.veritabani import ara_filtre
    from src.sorgu import sorgu_coz
    f = sorgu_coz(sorgu)
    canli = None
    if guncel:
        from src.canli.depo import canli_ara_filtre
        r = canli_ara_filtre(f, limit=8, con=con)
        canli = {"getirilen": r["getirilen"], "yeni_eklenen": r["eklenen"]}
    sonuc = ara_filtre(con, YONTEM, f)
    return {"yorum": f.get("aciklama"), "canli": canli, "toplam": len(sonuc), "ilanlar": [_satir(r) for r in sonuc[:12]]}


def guncel_ilan_getir(con, anahtar_kelime, sehir=None):
    from src.canli.depo import canli_ara
    s = _sehirler([sehir]) if sehir else None
    r = canli_ara(anahtar_kelime, (s or [None])[0], limit=8, con=con)
    return {"getirilen": r["getirilen"], "yeni_eklenen": r["eklenen"], "kaynaklar": r["kaynak_raporu"]}


ARAC_FN = {"sorgu_ile_ara": sorgu_ile_ara, "ilan_ara": ilan_ara, "ilan_detay": ilan_detay, "istatistik": istatistik,
           "guncel_ilan_getir": guncel_ilan_getir}


# ------------------------------------------------------------------ LLM
@functools.cache
def _model():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16)
    return tok, model.to("cuda" if torch.cuda.is_available() else "cpu").eval()


def _uret(mesajlar: list[dict], azami: int = 700) -> str:
    import torch
    tok, model = _model()
    girdi = tok.apply_chat_template(mesajlar, tools=ARACLAR, add_generation_prompt=True,
                                    return_tensors="pt", return_dict=True).to(model.device)
    with torch.no_grad():
        cikti = model.generate(**girdi, max_new_tokens=azami, do_sample=False)
    return tok.decode(cikti[0][girdi["input_ids"].shape[1]:], skip_special_tokens=True)


_CAGRI = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
_MODELE_GEREKSIZ = {"url", "kaynak", "son_kontrol", "meslek", "dil"}
_KIMLIK = re.compile(r"\b((?:isbul|arbeitnow|remotive|remoteok|jobicy|himalayas|ats|rss|adzuna|jooble)_[\w-]+)")


def _baglanti_ekle(metin: str, ilanlar: dict[str, dict]) -> str:
    """Modelin yazdığı bağlantıları siler, her ilanın ilk geçtiği satıra veritabanındaki tam bağlantıyı ve kaynağı ekler
    (kaynakların atıf şartı). Bağlantıyı model yazmaz: uzun adresler üretimi yavaşlatır ve uydurulabilir."""
    metin = re.sub(r"\[([^\]\n]+)\]\(https?://[^)\s]*\)", lambda m: f"[{m[1]}]" if _KIMLIK.search(m[1]) else "", metin)
    metin = re.sub(r"https?://\S+", "", metin)
    satirlar, yazilan = [], set()
    for satir in metin.split("\n"):
        kimlikler = list(dict.fromkeys(_KIMLIK.findall(satir)))
        yeni = [k for k in kimlikler if k not in yazilan]
        if kimlikler and not yeni:      # aynı ilanın bilgisiz tekrarı ("İlanlar: [..], [..]", "— kaynak: ..")
            kalan = re.sub(r"[\W_]|ilanlar|ilanı|ilan|kaynak\p{L}*|git|isbul(?:net)?|jooble(?:org)?", "", _KIMLIK.sub("", satir.lower()))
            if len(kalan) < 25:
                continue
        yazilan |= set(kimlikler)
        for k in yeni:
            i = ilanlar.get(k) or {}
            if i.get("url"):
                satir = f"{satir.rstrip()} · [ilana git]({i['url']}) ({i.get('kaynak') or 'kaynak'})"
        satirlar.append(satir)
    return "\n".join(satirlar).strip()


def calistir(soru: str, gecmis: list[dict] | None = None):
    """Ajan döngüsü. Her adımı (tür, içerik) olarak üretir: ('arac', {...}), ('sonuc', {...}), ('yanit', str)."""
    con = baglan()
    mesajlar = [{"role": "system", "content": SISTEM}, *(gecmis or []), {"role": "user", "content": soru}]
    gorulen_id: set[str] = set()
    ilan_bilgi: dict[str, dict] = {}
    arac_kullanildi = uyarildi = False
    for _ in range(AZAMI_ADIM):
        yanit = _uret(mesajlar)
        cagrilar = _CAGRI.findall(yanit)
        if not cagrilar and not arac_kullanildi and not uyarildi:
            # Model bazen aracı çağırmadan "ilan bulunamadı" yazıyor; veriye bakmadan verilen ilk yanıt kabul edilmez.
            uyarildi = True
            mesajlar.append({"role": "user", "content": "Araçtan geçerli sonuç almadan yanıt verme. Uygun aracı çağır; ilan "
                                                        f"arama ya da karşılaştırma ise sorgu_ile_ara kullan. Soru: {soru}"})
            continue
        if not cagrilar:
            atif = set(_KIMLIK.findall(yanit))
            uydurma = sorted(atif - gorulen_id)
            yield "yanit", {"metin": _baglanti_ekle(yanit.strip(), ilan_bilgi), "kaynaklar": sorted(atif & gorulen_id), "uydurma": uydurma,
                            "aracsiz": not arac_kullanildi}
            return
        mesajlar.append({"role": "assistant", "content": yanit})
        for c in cagrilar:
            try:
                cagri = json.loads(c)
                ad, arg = cagri["name"], cagri.get("arguments") or {}
                yield "arac", {"ad": ad, "arguman": arg}
                sonuc = ARAC_FN[ad](con, **arg)
            except Exception as e:  # noqa: BLE001  (modelin hatalı çağrısını ona geri bildir)
                sonuc = {"hata": f"{type(e).__name__}: {e}"}
            arac_kullanildi = arac_kullanildi or "hata" not in sonuc   # hatalı çağrı "veriye bakıldı" sayılmaz
            gorulen_id |= set(_KIMLIK.findall(json.dumps(sonuc, ensure_ascii=False)))
            yield "sonuc", sonuc
            satirlar = [x for x in [*(sonuc.get("ilanlar") or []), sonuc] if isinstance(x, dict) and x.get("id")]
            ilan_bilgi |= {x["id"]: x for x in satirlar}
            sade = dict(sonuc, ilanlar=[{a: b for a, b in x.items() if b not in (None, "", []) and a not in _MODELE_GEREKSIZ}
                                        for x in sonuc["ilanlar"]]) if sonuc.get("ilanlar") else sonuc
            mesajlar.append({"role": "tool", "content": json.dumps(sade, ensure_ascii=False, default=str)})
    yield "yanit", {"metin": "Adım sınırına ulaşıldı; soruyu daraltmayı deneyin.", "kaynaklar": [], "uydurma": []}


if __name__ == "__main__":
    soru = " ".join(sys.argv[1:]) or "İstanbul'da Excel bilen muhasebe ilanları hangileri?"
    for tur, icerik in calistir(soru):
        print(f"[{tur}]", json.dumps(icerik, ensure_ascii=False, default=str)[:800])
