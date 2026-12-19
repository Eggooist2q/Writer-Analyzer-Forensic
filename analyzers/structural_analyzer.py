"""MODULE 4 — Structural Analyzer."""
from __future__ import annotations
import re, statistics
from collections import Counter
from analyzers.common import Indicator, ramp, cv, quote, loc
from analyzers.lexicon import CLOSING_OPENERS, TRANSITIONS, lang_key
from core.text_segmenter import tokenize

LIM = "Template penulisan akademik dan pedoman institusi dapat menghasilkan struktur yang seragam pada tulisan manusia."

def analyze(seg: dict, lang: str = "id") -> dict:
    L = lang_key(lang)
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka" and p["words"] >= 15]
    inds = []
    if len(paras) < 4:
        return {"indicators": [], "metrics": {}, "note": "Paragraf terlalu sedikit (<4) untuk analisis struktural."}
    plen = [p["words"] for p in paras]; spp = [len(p["sentences"]) for p in paras]
    c1 = cv(plen)
    inds.append(Indicator("structural", "Variasi panjang paragraf (CV)", round(c1, 3), ramp(c1, 0.55, 0.25),
        f"Rata-rata {statistics.mean(plen):.0f} kata/paragraf (min {min(plen)}, maks {max(plen)}). Paragraf yang sangat seragam panjangnya merupakan pola yang sering muncul pada teks LLM.",
        LIM, unit="CV"))
    c2 = cv(spp)
    inds.append(Indicator("structural", "Variasi jumlah kalimat per paragraf (CV)", round(c2, 3), ramp(c2, 0.50, 0.20),
        f"Rata-rata {statistics.mean(spp):.1f} kalimat/paragraf. Distribusi: {dict(sorted(Counter(spp).items()))}.", LIM, unit="CV"))
    # Pola pembukaan paragraf: kata pertama + transisi
    first = Counter(" ".join(tokenize(p["text"])[:1]) for p in paras)
    trans_open = [p for p in paras if any(p["text"].lower().startswith(t) for t in TRANSITIONS[L])]
    r = len(trans_open) / len(paras)
    inds.append(Indicator("structural", "Paragraf dibuka dengan kata transisi", round(r, 3), ramp(r, 0.25, 0.60),
        f"{len(trans_open)} dari {len(paras)} paragraf diawali kata transisi. Pembuka terbanyak: " +
        ", ".join(f"'{k}'×{v}" for k, v in first.most_common(5)), LIM,
        locations=[loc(p) for p in trans_open][:30], evidence=[quote(p["text"], 120) for p in trans_open[:4]], unit="proporsi"))
    # Pola penutup paragraf: kalimat terakhir berupa ringkasan
    closers = [p for p in paras if p["sentences"] and any(p["sentences"][-1].lower().startswith(c) or (" " + c + " ") in p["sentences"][-1].lower()[:40]
               for c in CLOSING_OPENERS[L])]
    r2 = len(closers) / len(paras)
    inds.append(Indicator("structural", "Paragraf ditutup kalimat ringkasan", round(r2, 3), ramp(r2, 0.10, 0.35),
        f"{len(closers)} paragraf diakhiri kalimat bernada simpulan ('secara keseluruhan', 'dengan demikian', dll.). Pola 'mini-kesimpulan' per paragraf sering terlihat pada keluaran LLM.",
        LIM, locations=[loc(p) for p in closers][:30], evidence=[quote(p["sentences"][-1], 160) for p in closers[:4]], unit="proporsi"))
    # Struktur 3-bagian berulang (enumerasi/triad)
    triad = re.compile(r"\b\w+(?:\s\w+)?,\s\w+(?:\s\w+)?,\s(?:dan|serta|and)\s\w+")
    tri = [p for p in paras if len(triad.findall(p["text"])) >= 1]
    r3 = len(tri) / len(paras)
    inds.append(Indicator("structural", "Pola enumerasi tiga unsur (triad)", round(r3, 3), ramp(r3, 0.35, 0.75),
        f"{len(tri)} paragraf memuat daftar tiga unsur ('A, B, dan C'). Kecenderungan triad berlebihan adalah salah satu pola gaya LLM.",
        "Enumerasi juga lazim pada teks ilmiah manusia.", locations=[loc(p) for p in tri][:30],
        evidence=[m for p in tri[:4] for m in triad.findall(p["text"])[:1]], unit="proporsi"))
    # Distribusi subjudul
    hs = seg["headings"]; nwords = sum(p["words"] for p in seg["paragraphs"])
    hd = len(hs) / max(1, nwords / 1000)
    inds.append(Indicator("structural", "Kepadatan subjudul (per 1000 kata)", round(hd, 2), None,
        f"{len(hs)} heading terdeteksi. Bagian dikenali: {', '.join(seg['sections_found']) or '—'}.",
        "Ditampilkan sebagai konteks.", unit="per 1000 kata"))
    metrics = {"paragraph_lengths": [(p["id"], p["words"]) for p in paras],
               "sentences_per_paragraph": [(p["id"], len(p["sentences"])) for p in paras]}
    return {"indicators": [i.to_dict() for i in inds], "metrics": metrics}
