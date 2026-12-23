"""İngilizce genişleme test altın etiketleri (25 ilan, data/gold/en_test.jsonl).

Etiketleyen: Claude (LLM asistan), docs/etiketleme_kilavuzu.md 'İngilizce ilanlar' bölümüne göre,
yalnız ilan metni okunarak ve sistem çıktılarına bakılmadan. İngilizce kural sistemi ve sözlükler
bu etiketlemeden ÖNCE donduruldu (yalnız en_gelistirme ilanlarına bakılarak yazıldı).
"""
import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def m(mn, mx=None, para="USD"):
    return {"min": float(mn), "max": float(mx if mx is not None else mn), "para": para, "tip": None}


# (id, pozisyon, sehir, istenen, tercih, beceriler_ham, maas, not)
ETIKET = [
    ("arbeitnow_283936", "Product Data Scientist", ["London", "Antwerp", "New York"], None, None,
     "Python, statistics, time series modelling, regression, conjoint analysis, MaxDiff",
     m(116000, 133000, "GBP"), "'In office in London, Antwerp or New York' -> üçü de işin yeri"),
    ("remotive_1680495", "Remote Office Assistant", ["UZAKTAN"], None, None,
     "bookkeeping, data entry, Google Sheets, Excel, QuickBooks, Google Workspace",
     m(15, 25), "saatlik"),
    ("arbeitnow_421894", "Cloud QA Engineer", ["UZAKTAN"], 5.0, None,
     "test automation, Go, Python, AWS, GCP, Azure, Kubernetes, CI/CD, LLM, ClickHouse", None,
     "#LI-Remote + remote-friendly; '$500 home office' maaş değil"),
    ("remotive_1749306", "Copywriter", [], None, 2.0, "SEO, English, proofreading", None,
     "'2 to 4 years ... preferred' -> tercih; kelime başı ücret maaş sayılmadı (belirsiz)"),
    ("arbeitnow_32579", "Robotics Lab Technician", ["London"], None, None, "ROS, Python, Linux", None,
     "'King's cross' -> London (semt -> şehir, Türkçe kılavuzdaki ilçe kuralı)"),
    ("remotive_2091177", "Content Reviewer", ["UZAKTAN"], None, None, "English, Gmail", m(14),
     "'Residency ... last 3 consecutive years' deneyim DEĞİL (tuzak); 14 USD/saat tahmini kazanç"),
    ("arbeitnow_170200", "Trade Marketing & Data Intern", [], None, None,
     "Python, SQL, Looker Studio, Power BI, Tableau, Excel, Figma, English, French", None,
     "'Boston headquarters' şirket merkezi"),
    ("arbeitnow_394786", "Graphic Design Intern", [], None, None,
     "Adobe Creative Suite, Photoshop, Illustrator, InDesign, Figma", m(2600, 3000, "CHF"), "aylık"),
    ("arbeitnow_440954", "UK Growth Lead", [], None, None,
     "AppsFlyer, SKAdNetwork, Google Analytics, generative AI", None, "hybrid; şehir adı yok"),
    ("arbeitnow_256120", "Research Engineer, Index Intelligence", [], None, None, "machine learning", None,
     "'based in San Francisco, with offices in ...' şirket ayak izi"),
    ("arbeitnow_347027", "Senior Java Developer", ["Zurich"], 5.0, None,
     "Java, Spring, JPA/Hibernate, SQL, Oracle, PostgreSQL, SQL Server, Agile, English, "
     "Kubernetes, OpenShift, CI/CD, DevOps, Apache Camel", None, ""),
    ("arbeitnow_373222", "Senior Java/Angular Engineer", ["Zurich"], None, None,
     "German, English, Java, Angular, Spring, JPA/Hibernate, Maven, SQL, PostgreSQL, Scrum, Kanban, "
     "Camunda, Kotlin, Kubernetes, AKS, Docker, Git, IntelliJ, Jenkins, Sonar, Jira", None,
     "'within the last three years' bir süre şartı değil, yakınlık (tuzak)"),
    ("arbeitnow_406523", "Applied Science - Time Series", [], None, None,
     "English, PyTorch, JAX, deep learning, LLM, time series modelling, Python, gradient boosting", None, ""),
    ("arbeitnow_84122", "Facilities Manager", ["Munich"], None, None, "German, English", None,
     "'our Munich office' (iş yeri büyük olasılıkla Münih; belirsiz)"),
    ("arbeitnow_205790", "Applied Scientist - Chip Design / Semiconductor", [], None, None,
     "English, PyTorch, JAX, LLM, Python, Verilog, SystemVerilog, VHDL, HLS, UVM, EDA, Yosys, OpenROAD, "
     "Verilator, Icarus, cocotb, DFT", None, ""),
    ("arbeitnow_443742", "Site Reliability Engineer, Fleet Health & Delivery", [], None, None,
     "Linux, Python, Go, Slurm, Kubernetes", None, ""),
    ("arbeitnow_136744", "Scale Customer Success Manager", ["London"], 3.0, None, "", None,
     "hybrid London ofisi; şehir listesi şirketin ayak izi"),
    ("arbeitnow_251906", "Pyrotechnics Engineer", [], None, None,
     "finite element analysis, LS-DYNA, Abaqus, ANSYS", None, "'Founded in 2024' süre değil"),
    ("arbeitnow_68007", "Business Development Director", [], 5.0, None, "", None,
     "'for over 20 years' şirketin süresi"),
    ("arbeitnow_8841", "Senior Group Internal Auditor Private Banking", ["Zurich"], None, None,
     "CPA, CIA, MS Office, German, English", None,
     "danışmanlık firmasının merkezi/şubeleri (Düsseldorf, Shanghai) iş yeri değil"),
    ("arbeitnow_196630", "Senior System Engineer", [], 6.0, None,
     "C++, QEMU, KVM, virtio, Linux, English, SPDK, FUSE, RDMA", None,
     "'headquartered in Amsterdam' şirket merkezi; metinde HTML artığı vardı"),
    ("arbeitnow_429865", "IT Solution Architect", ["Bern"], None, None, "Azure, Entra ID, German", None,
     "'remote work discussed at interview' açık uzaktan değil"),
    ("arbeitnow_215001", "Contract Manager", [], None, 5.0,
     "English, German, French, Italian, Odoo, ERP", None,
     "'ideally, you will have the following: 5+ years' -> tercih (belirsiz)"),
    ("arbeitnow_205945", "Events Manager Growth", ["London", "UZAKTAN"], 4.0, None,
     "Claude, HubSpot, Luma", None, "'Location: London' + 'Remote-first'"),
    ("arbeitnow_184287", "Quantitative Trader", ["Amsterdam"], 3.0, None, "Python", None,
     "'headquartered in Amsterdam' + 'On-site ... in Amsterdam'"),
]


def main():
    ilanlar = [json.loads(l) for l in (KOK / "data/interim/ilanlar_en.jsonl").read_text(encoding="utf-8").rstrip("\n").split("\n")]
    test = [d["id"] for d in ilanlar if d["kume"] == "en_test"]
    etiket = {t[0]: t for t in ETIKET}
    assert set(test) == set(etiket), set(test) ^ set(etiket)
    with open(KOK / "data/gold/en_test.jsonl", "w", encoding="utf-8") as f:
        for i in test:
            _, poz, sehir, ist, ter, bec, maas, not_ = etiket[i]
            f.write(json.dumps({"id": i, "pozisyon": poz, "sehir": sehir, "deneyim_istenen": ist,
                                "deneyim_tercih": ter, "beceriler_ham": bec,
                                "beceriler": [b.strip() for b in bec.split(",") if b.strip()],
                                "maas": maas, "not": f"claude; {not_}".rstrip("; "),
                                "etiketleyen": "claude"}, ensure_ascii=False) + "\n")
    print(f"{len(test)} İngilizce test etiketi yazıldı")


if __name__ == "__main__":
    main()
