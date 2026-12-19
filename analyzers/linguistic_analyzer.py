"""MODULE 3 — Linguistic Analyzer."""
from __future__ import annotations
import re, statistics
from collections import Counter
from analyzers.common import Indicator, ramp, cv, quote, loc, clamp
from analyzers.lexicon import TRANSITIONS, AI_STYLE_PHRASES, STOPWORDS_ID, STOPWORDS_EN, lang_key
from core.text_segmenter import tokenize

LIM_GENERAL = "Karakteristik ini juga umum pada tulisan manusia yang formal/akademik dan dipengaruhi genre, penyuntingan, serta panjang teks."

def mtld(tokens, threshold=0.72):
    """Measure of Textual Lexical Diversity (McCarthy & Jarvis, 2010), stabil terhadap panjang teks."""
    def one_pass(toks):
        factors, types, count = 0.0, set(), 0
        for t in toks:
            count += 1; types.add(t)
            if len(types) / count <= threshold:
                factors += 1; types, count = set(), 0
        if count > 0:
            ttr = len(types) / count
            factors += (1 - ttr) / (1 - threshold) if ttr != 1 else 0
        return len(toks) / factors if factors else float(len(toks))
    if len(tokens) < 50: return float("nan")
    return (one_pass(tokens) + one_pass(tokens[::-1])) / 2

def syllables_id(word: str) -> int:
    return max(1, len(re.findall(r"[aiueo]+", word.lower())))

def ngram_repeats(tokens, n=3, min_count=3, stop=set()):
    grams = Counter(tuple(tokens[i:i+n]) for i in range(len(tokens)-n+1))
    return [(" ".join(g), c) for g, c in grams.most_common(30)
            if c >= min_count and not all(t in stop for t in g)]

def analyze(seg: dict, lang: str = "id") -> dict:
    L = lang_key(lang)
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka"]
    sents = [(s, p) for p in paras for s in p["sentences"]]
    tokens = [t for p in paras for t in tokenize(p["text"])]
    stop = STOPWORDS_EN if L == "en" else STOPWORDS_ID
    inds: list[Indicator] = []
    if len(tokens) < 30 or len(sents) < 3:
        return {"indicators": [], "metrics": {}, "paragraph_flags": {}, "note": "Teks terlalu pendek untuk analisis linguistik."}

    # A. Sentence structure
    slens = [len(tokenize(s)) for s, _ in sents]
    mean_len = statistics.mean(slens); sd = statistics.pstdev(slens); burst = sd / mean_len if mean_len else 0
    inds.append(Indicator("linguistic", "Variasi panjang kalimat (burstiness, CV)", round(burst, 3),
        ramp(burst, 0.60, 0.30),
        f"Rata-rata {mean_len:.1f} kata/kalimat, simpangan baku {sd:.1f}. CV rendah (<0,35) berarti panjang kalimat seragam, "
        "pola yang sering dilaporkan pada teks LLM; tulisan manusia cenderung lebih bervariasi.",
        LIM_GENERAL, unit="CV"))
    # Kompleksitas: klausa per kalimat (koma + konjungsi subordinatif)
    sub = r"\b(yang|karena|sehingga|apabila|jika|ketika|meskipun|walaupun|bahwa|which|that|because|although|when|while)\b"
    comp = [len(re.findall(sub, s.lower())) + s.count(",") for s, _ in sents]
    inds.append(Indicator("linguistic", "Kompleksitas kalimat (penanda klausa/kalimat)", round(statistics.mean(comp), 2), None,
        "Rata-rata jumlah penanda klausa per kalimat; ditampilkan sebagai konteks, tidak dinilai.", LIM_GENERAL))
    # Pola kalimat berulang: kata pembuka kalimat
    openers = Counter(" ".join(tokenize(s)[:2]) for s, _ in sents if len(tokenize(s)) >= 2)
    top_open = [(o, c) for o, c in openers.most_common(5) if c >= 3]
    share = sum(c for _, c in top_open) / len(sents) if sents else 0
    ev = [quote(s, 140) for s, _ in sents if " ".join(tokenize(s)[:2]) in dict(top_open)][:4]
    inds.append(Indicator("linguistic", "Pola pembuka kalimat berulang", round(share, 3), ramp(share, 0.10, 0.30),
        "Porsi kalimat yang diawali dua kata yang sama (≥3 kali): " + (", ".join(f"'{o}' ({c}×)" for o, c in top_open) or "tidak ada"),
        LIM_GENERAL, evidence=ev, unit="proporsi"))

    # B. Vocabulary
    m = mtld(tokens); ttr = len(set(tokens)) / len(tokens)
    inds.append(Indicator("linguistic", "Keragaman kosakata (MTLD)", round(m, 1) if m == m else "n/a",
        None if m != m else ramp(m, 90, 55),
        f"MTLD={m:.1f}, TTR={ttr:.3f}. MTLD rendah berarti kosakata lebih berulang. Nilai ini sangat dipengaruhi genre & topik teknis.",
        "Teks teknis/farmasi wajar memiliki pengulangan istilah; MTLD tidak dapat berdiri sendiri." , unit="MTLD"))
    content_words = [t for t in tokens if t not in stop and len(t) > 3]
    freq = Counter(content_words).most_common(15)
    inds.append(Indicator("linguistic", "Istilah paling sering", ", ".join(f"{w}({c})" for w, c in freq[:10]), None,
        "Daftar istilah dominan untuk konteks; pengulangan istilah kunci adalah hal wajar.", "Tidak dinilai."))
    # Frasa gaya LLM
    text_l = " ".join(p["text"].lower() for p in paras)
    hits = Counter()
    for ph in AI_STYLE_PHRASES[L]:
        c = len(re.findall(r"\b" + re.escape(ph) + r"\b", text_l))
        if c: hits[ph] = c
    density = sum(hits.values()) / (len(tokens) / 1000)
    ev, locs = [], []
    for p in paras:
        if any(re.search(r"\b" + re.escape(ph) + r"\b", p["text"].lower()) for ph in hits):
            locs.append(loc(p))
            if len(ev) < 5: ev.append(quote(p["text"]))
    inds.append(Indicator("linguistic", "Kepadatan frasa gaya LLM (per 1000 kata)", round(density, 2), ramp(density, 3, 12),
        "Frasa ditemukan: " + (", ".join(f"'{k}'×{v}" for k, v in hits.most_common(10)) or "tidak ada")
        + ". Frasa seperti ini sering berlebihan pada keluaran LLM, namun juga dipakai penulis manusia.",
        "Daftar frasa bersifat heuristik dan tidak tervalidasi statistik pada korpus berbahasa Indonesia.",
        locations=locs[:30], evidence=ev, unit="per 1000 kata"))

    # C. Writing pattern
    trans_hits = Counter()
    for t in TRANSITIONS[L]:
        c = len(re.findall(r"\b" + re.escape(t) + r"\b", text_l))
        if c: trans_hits[t] = c
    tdens = sum(trans_hits.values()) / len(sents)
    inds.append(Indicator("linguistic", "Kepadatan kata transisi (per kalimat)", round(tdens, 3), ramp(tdens, 0.25, 0.60),
        "Transisi terbanyak: " + ", ".join(f"'{k}'×{v}" for k, v in trans_hits.most_common(8)), LIM_GENERAL, unit="per kalimat"))
    reps = ngram_repeats(tokens, 3, 3, stop)
    rep_rate = sum(c for _, c in reps) / (len(tokens) / 1000)
    inds.append(Indicator("linguistic", "Repetisi frasa (trigram ≥3×, per 1000 kata)", round(rep_rate, 2), ramp(rep_rate, 4, 15),
        "Trigram berulang: " + (", ".join(f"'{g}'×{c}" for g, c in reps[:8]) or "tidak ada"),
        "Istilah teknis multi-kata (mis. nama metode/senyawa) wajar berulang.", unit="per 1000 kata"))

    # D. Readability
    syl = statistics.mean(syllables_id(t) for t in tokens)
    words_per_sent = len(tokens) / len(sents)
    if L == "en":
        fre = 206.835 - 1.015 * words_per_sent - 84.6 * syl
        rname = "Flesch Reading Ease"
    else:
        # Adaptasi Flesch untuk Bahasa Indonesia (rata-rata suku kata ID lebih tinggi) — indikatif saja
        fre = 206.835 - 1.015 * words_per_sent - 60.0 * syl
        rname = "Flesch (adaptasi ID, indikatif)"
    lexical_density = len(content_words) / len(tokens)
    inds.append(Indicator("linguistic", f"Keterbacaan — {rname}", round(fre, 1), None,
        f"{words_per_sent:.1f} kata/kalimat, {syl:.2f} suku kata/kata, kepadatan leksikal {lexical_density:.2f}. Ditampilkan sebagai konteks.",
        "Rumus keterbacaan Indonesia belum baku; tidak digunakan untuk penilaian."))

    # Per-paragraph flags
    pflags = {}
    for p in paras:
        sl = [len(tokenize(s)) for s in p["sentences"]]
        f = []
        if len(sl) >= 4 and cv(sl) < 0.25: f.append("panjang kalimat sangat seragam")
        ph = [k for k in hits if re.search(r"\b" + re.escape(k) + r"\b", p["text"].lower())]
        if len(ph) >= 2: f.append("frasa gaya LLM: " + ", ".join(ph[:4]))
        if f: pflags[p["id"]] = f
    metrics = {"sentence_lengths": slens, "mean_sentence_len": mean_len, "burstiness": burst, "mtld": m, "ttr": ttr,
               "transition_density": tdens, "llm_phrase_density": density, "top_terms": freq,
               "transition_counts": trans_hits.most_common(15), "phrase_hits": hits.most_common(20)}
    return {"indicators": [i.to_dict() for i in inds], "metrics": metrics, "paragraph_flags": pflags}
