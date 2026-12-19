"""MODULE 7 — Consistency Analyzer: membandingkan gaya antarbagian/antarblok."""
from __future__ import annotations
import re, statistics
from collections import Counter
from analyzers.common import Indicator, ramp, cv, quote, loc
from analyzers.lexicon import AI_STYLE_PHRASES, TRANSITIONS, STOPWORDS_ID, STOPWORDS_EN, lang_key
from core.text_segmenter import tokenize, SECTION_LABELS

LIM = "Perubahan gaya dapat disebabkan oleh penulis berbeda, kutipan, penyuntingan, atau sifat bagian (metode vs pembahasan). Hanya indikasi untuk diperiksa."

def _block_features(paras, L):
    toks = [t for p in paras for t in tokenize(p["text"])]
    sents = [s for p in paras for s in p["sentences"]]
    if len(toks) < 40 or len(sents) < 3: return None
    sl = [len(tokenize(s)) for s in sents]
    txt = " ".join(p["text"].lower() for p in paras)
    ph = sum(len(re.findall(r"\b" + re.escape(k) + r"\b", txt)) for k in AI_STYLE_PHRASES[L])
    tr = sum(len(re.findall(r"\b" + re.escape(k) + r"\b", txt)) for k in TRANSITIONS[L])
    return {"mean_sentence_len": statistics.mean(sl), "sentence_len_cv": cv(sl),
            "ttr_100": statistics.mean(len(set(toks[i:i+100])) / 100 for i in range(0, max(1, len(toks) - 99), 50)) if len(toks) >= 100 else len(set(toks)) / len(toks),
            "avg_word_len": statistics.mean(len(t) for t in toks),
            "llm_phrases_per_1k": ph / (len(toks) / 1000), "transitions_per_sent": tr / len(sents), "words": len(toks)}

FEATURE_LABELS = {"mean_sentence_len": "Rata-rata panjang kalimat", "sentence_len_cv": "Variasi panjang kalimat",
                  "ttr_100": "Keragaman kosakata (TTR/100 kata)", "avg_word_len": "Rata-rata panjang kata",
                  "llm_phrases_per_1k": "Frasa gaya LLM /1000 kata", "transitions_per_sent": "Transisi per kalimat"}

def analyze(seg: dict, lang: str = "id") -> dict:
    L = lang_key(lang)
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka"]
    inds = []
    # Blok: per bagian jika ≥2 bagian dikenali, jika tidak per blok ±5 paragraf
    groups = {}
    for p in paras: groups.setdefault(p["section"], []).append(p)
    blocks = [(SECTION_LABELS.get(k, k), v) for k, v in groups.items() if k != "lainnya" and sum(x["words"] for x in v) >= 60]
    mode = "bagian"
    if len(blocks) < 2:
        mode = "blok paragraf"; size = max(4, len(paras) // 6 or 4)
        blocks = [(f"Paragraf {paras[i]['id']}–{paras[min(i+size, len(paras))-1]['id']}", paras[i:i+size]) for i in range(0, len(paras), size)]
    feats = [(name, ps, _block_features(ps, L)) for name, ps in blocks]
    feats = [f for f in feats if f[2]]
    table = [{"block": n, **{k: round(v, 3) for k, v in f.items()}} for n, _, f in feats]
    if len(feats) < 2:
        return {"indicators": [], "table": table, "mode": mode, "note": "Bagian/blok tidak cukup untuk perbandingan konsistensi."}
    # Pergeseran gaya: z-score tiap blok vs blok lain
    shifts = []
    for key in ("mean_sentence_len", "sentence_len_cv", "ttr_100", "llm_phrases_per_1k"):
        vals = [f[key] for _, _, f in feats]
        m, sd = statistics.mean(vals), statistics.pstdev(vals)
        if sd == 0: continue
        for (n, ps, f) in feats:
            z = (f[key] - m) / sd
            rel = abs(f[key] - m) / (abs(m) + 1e-9)
            if abs(z) >= 1.5 and rel >= 0.25:
                shifts.append({"block": n, "feature": FEATURE_LABELS[key], "value": round(f[key], 2), "mean": round(m, 2), "z": round(z, 2), "paras": ps})
    n_shift_blocks = len({s["block"] for s in shifts})
    ratio = n_shift_blocks / len(feats)
    inds.append(Indicator("consistency", f"Pergeseran gaya antar{mode}", n_shift_blocks, ramp(ratio, 0.10, 0.40) if len(feats) >= 3 else None,
        ("Blok dengan karakteristik menyimpang: " + "; ".join(f"{s['block']} — {s['feature']} {s['value']} (rata-rata {s['mean']}, z={s['z']})" for s in shifts[:6]))
        if shifts else "Tidak ditemukan pergeseran gaya yang menonjol antar" + mode + ".",
        LIM, locations=[loc(s["paras"][0]) for s in shifts][:20], evidence=[quote(s["paras"][0]["text"], 150) for s in shifts[:3]]))
    # Konsistensi terminologi: varian ejaan/singkatan istilah yang sama
    toks = [t for p in paras for t in tokenize(p["text"])]
    cnt = Counter(toks); variants = []
    pairs = [("analisa", "analisis"), ("praktek", "praktik"), ("resiko", "risiko"), ("obyek", "objek"), ("sistim", "sistem"),
             ("kwalitas", "kualitas"), ("efektifitas", "efektivitas"), ("aktifitas", "aktivitas"), ("ijin", "izin"), ("nasehat", "nasihat")]
    for a, b in pairs:
        if cnt[a] and cnt[b]: variants.append(f"{a}({cnt[a]}) / {b}({cnt[b]})")
    inds.append(Indicator("consistency", "Konsistensi terminologi/ejaan", len(variants), None,
        ("Varian ditemukan: " + ", ".join(variants)) if variants else "Tidak ditemukan varian ejaan yang bertentangan dari daftar pemeriksaan.",
        "Inkonsistensi ejaan lebih sering menandakan penulisan/penggabungan manual; ditampilkan sebagai konteks."))
    # Kesesuaian pendahuluan–pembahasan–kesimpulan (overlap kata kunci)
    stop = STOPWORDS_EN if L == "en" else STOPWORDS_ID
    def kw(sec):
        ws = [t for p in groups.get(sec, []) for t in tokenize(p["text"]) if t not in stop and len(t) > 3]
        return set(w for w, _ in Counter(ws).most_common(40))
    for a, b, label in (("pendahuluan", "hasil_pembahasan", "Pendahuluan ↔ Pembahasan"), ("hasil_pembahasan", "kesimpulan", "Pembahasan ↔ Kesimpulan")):
        ka, kb = kw(a), kw(b)
        if ka and kb:
            j = len(ka & kb) / len(ka | kb)
            inds.append(Indicator("consistency", f"Keterkaitan kata kunci {label} (Jaccard)", round(j, 3), None,
                f"Kata kunci bersama: {', '.join(sorted(ka & kb)[:12]) or '—'}. Nilai sangat rendah (<0,08) perlu diperiksa apakah bagian saling berhubungan.",
                "Ukuran leksikal sederhana; tidak menangkap sinonim/makna."))
    return {"indicators": [i.to_dict() for i in inds], "table": table, "mode": mode, "shifts": [{k: v for k, v in s.items() if k != "paras"} for s in shifts]}
