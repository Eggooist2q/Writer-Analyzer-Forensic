"""MODULE 5 — Content Analyzer (heuristik lokal + LLM opsional)."""
from __future__ import annotations
import re, json
from collections import Counter
from analyzers.common import Indicator, ramp, quote, loc
from analyzers.lexicon import GENERIC_PHRASES, CAUSAL, HEDGES, FIRST_PERSON, STOPWORDS_ID, STOPWORDS_EN, lang_key
from core.text_segmenter import tokenize

LIM = "Kedalaman isi yang rendah BUKAN bukti penggunaan AI; banyak tulisan manusia juga bersifat umum."
NUM = re.compile(r"\b\d+(?:[.,]\d+)?\s?(?:%|persen|mg|ml|g|kg|µg|mcg|ppm|°c|tahun|responden|sampel|n=)?", re.I)
CITE = re.compile(r"\(([A-Z][A-Za-z\-]+(?: (?:et al\.?|dkk\.?|&|dan) ?[A-Za-z\-]*)?),? (\d{4}[a-z]?)\)|\[(\d+(?:[,–-]\s?\d+)*)\]")

def _jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0

def analyze(seg: dict, lang: str = "id", settings: dict | None = None) -> dict:
    L = lang_key(lang); stop = STOPWORDS_EN if L == "en" else STOPWORDS_ID
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka" and p["words"] >= 10]
    inds = []
    if len(paras) < 2:
        return {"indicators": [], "llm": {"status": "skipped"}, "note": "Teks terlalu pendek."}
    words = sum(p["words"] for p in paras)
    # 1. Relevansi terhadap topik (judul)
    title_kw = {t for t in tokenize(seg.get("title", "")) if t not in stop and len(t) > 3}
    if title_kw:
        off = [p for p in paras if not (title_kw & set(tokenize(p["text"])))]
        r = 1 - len(off) / len(paras)
        inds.append(Indicator("content", "Relevansi paragraf terhadap kata kunci judul", round(r, 3), None,
            f"{len(paras)-len(off)} dari {len(paras)} paragraf memuat kata kunci judul ({', '.join(sorted(title_kw))}).",
            "Ukuran leksikal; paragraf relevan dapat memakai sinonim.", locations=[loc(p) for p in off][:20]))
    # 6. Penggunaan data & bukti
    nums = sum(len(NUM.findall(p["text"])) for p in paras); cites = sum(len(CITE.findall(p["text"])) for p in paras)
    dens = (nums + cites) / (words / 1000)
    inds.append(Indicator("content", "Kepadatan data/angka & sitasi (per 1000 kata)", round(dens, 2), ramp(dens, 12, 2),
        f"{nums} angka/satuan dan {cites} sitasi dalam teks. Teks yang panjang namun minim data spesifik dan sitasi sering muncul pada keluaran LLM generik.",
        LIM, unit="per 1000 kata"))
    no_ev = [p for p in paras if p["words"] >= 60 and not NUM.search(p["text"]) and not CITE.search(p["text"])]
    # 8. Pernyataan terlalu umum
    gl = " ".join(p["text"].lower() for p in paras)
    gh = Counter({g: len(re.findall(r"\b" + re.escape(g) + r"\b", gl)) for g in GENERIC_PHRASES[L]})
    gh = +gh; gd = sum(gh.values()) / (words / 1000)
    gp = [p for p in paras if any(g in p["text"].lower() for g in gh)]
    inds.append(Indicator("content", "Pernyataan bersifat umum (per 1000 kata)", round(gd, 2), ramp(gd, 1, 6),
        "Frasa umum: " + (", ".join(f"'{k}'×{v}" for k, v in gh.most_common(8)) or "tidak ada"), LIM,
        locations=[loc(p) for p in gp][:20], evidence=[quote(p["text"], 160) for p in gp[:3]], unit="per 1000 kata"))
    # 5. Sebab-akibat & hedging
    cz = sum(len(re.findall(r"\b" + re.escape(c) + r"\b", gl)) for c in CAUSAL[L]) / (words / 1000)
    hz = sum(len(re.findall(r"\b" + re.escape(c) + r"\b", gl)) for c in HEDGES[L]) / (words / 1000)
    fp = sum(len(re.findall(r"\b" + re.escape(c) + r"\b", gl)) for c in FIRST_PERSON[L]) / (words / 1000)
    inds.append(Indicator("content", "Penanda sebab-akibat (per 1000 kata)", round(cz, 2), None,
        "Konteks kejelasan hubungan sebab-akibat secara leksikal.", "Tidak dinilai."))
    inds.append(Indicator("content", "Penanda kehati-hatian/hedging & sudut pandang penulis", f"hedge {hz:.1f} | orang pertama {fp:.1f} /1000 kata", None,
        "Konteks: tulisan laporan praktikum manusia sering memuat pengalaman/observasi langsung.", "Tidak dinilai."))
    # 7. Pengulangan informasi: paragraf yang sangat mirip
    sets = [(p, {t for t in tokenize(p["text"]) if t not in stop and len(t) > 3}) for p in paras]
    dup = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            s = _jaccard(sets[i][1], sets[j][1])
            if s >= 0.45: dup.append((sets[i][0], sets[j][0], s))
    inds.append(Indicator("content", "Pengulangan informasi antarparagraf", len(dup), ramp(len(dup) / len(paras), 0.03, 0.20),
        ("Pasangan paragraf mirip: " + ", ".join(f"P{a['id']}–P{b['id']} ({s:.2f})" for a, b, s in dup[:8])) if dup else "Tidak ada pasangan paragraf yang sangat mirip.",
        "Ringkasan di abstrak/kesimpulan wajar mengulang isi.", locations=[loc(a) for a, _, _ in dup][:20],
        evidence=[quote(a["text"], 120) + "  ⟷  " + quote(b["text"], 120) for a, b, _ in dup[:2]]))
    llm = run_llm_review(seg, settings or {}, lang)
    if llm.get("findings"):
        for f in llm["findings"]:
            inds.append(Indicator("content", "LLM: " + f.get("aspect", "temuan"), f.get("severity", "-"), None,
                f.get("explanation", ""), "Temuan LLM bersifat penalaran opsional dan telah diverifikasi bahwa kutipannya ada di dokumen; tetap perlu ditinjau manusia.",
                locations=[{"paragraph": f.get("paragraph")}] if f.get("paragraph") else [], evidence=[f.get("quote", "")]))
    return {"indicators": [i.to_dict() for i in inds], "llm": {k: v for k, v in llm.items() if k != "findings"},
            "paragraphs_without_evidence": [p["id"] for p in no_ev]}

def run_llm_review(seg, settings, lang):
    if not settings.get("llm_enabled"):
        return {"status": "disabled", "message": "Analisis semantik LLM nonaktif (opsional, aktifkan di Settings)."}
    from services.llm_service import LLMService, LLMError
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka"][:40]
    body = "\n".join(f"[P{p['id']}] {p['text'][:900]}" for p in paras)
    prompt = ("Anda adalah penelaah naskah akademik. Analisis HANYA teks di bawah. Identifikasi maksimal 8 temuan tentang: "
              "kedalaman penjelasan, hubungan antarargumen, kontradiksi, klaim tanpa bukti, pernyataan terlalu umum. "
              "Setiap temuan WAJIB menyertakan kutipan persis (verbatim, 5–30 kata) dari teks dan nomor paragraf. "
              "Jangan menyimpulkan siapa penulisnya. Balas JSON saja: "
              '{"findings":[{"aspect":"...","paragraph":<int>,"quote":"...","explanation":"...","severity":"rendah|sedang|tinggi"}]}'
              "\n\nTEKS:\n" + body)
    try:
        raw = LLMService(settings).complete(prompt)
        m = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(m.group(0)) if m else {"findings": []}
    except (LLMError, ValueError) as e:
        return {"status": "error", "message": str(e)}
    full = {p["id"]: " ".join(p["text"].split()).lower() for p in seg["paragraphs"]}
    alltext = " ".join(full.values())
    ok, rejected = [], 0
    for f in data.get("findings", []):
        q = " ".join(str(f.get("quote", "")).split()).lower().strip(' "\'')
        if q and len(q) >= 15 and q in alltext:   # anti-halusinasi: kutipan harus benar-benar ada
            ok.append(f)
        else:
            rejected += 1
    return {"status": "ok", "findings": ok, "rejected_unverifiable": rejected,
            "message": f"{len(ok)} temuan LLM diterima; {rejected} ditolak karena kutipan tidak ditemukan di dokumen."}
