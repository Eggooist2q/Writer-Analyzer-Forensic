"""Mesin analisis versi Colab/publik: fokus karakteristik tulisan, TANPA verifikasi daftar pustaka & TANPA classifier ML."""
from __future__ import annotations
import datetime, time
import config
from core.document_processor import extract_document
from core.text_segmenter import segment_document
from core.evidence_engine import aggregate
from core.scoring_engine import category_score, overall
from analyzers import linguistic_analyzer, structural_analyzer, content_analyzer, consistency_analyzer

LIMITATIONS = [
    "Tidak ada metode otomatis yang dapat memastikan siapa penulis suatu dokumen; hasil ini adalah skrining awal berbasis indikator.",
    "Indikator adalah heuristik yang ambang dan bobotnya belum dikalibrasi pada data validasi berbahasa Indonesia.",
    "Tulisan akademik manusia yang formal, penulis non-penutur asli, dan teks yang dirapikan alat tata bahasa dapat memicu indikasi palsu (false positive).",
    "Teks AI yang diparafrase atau disunting manusia dapat lolos (false negative).",
    "Versi ini tidak memeriksa kecocokan daftar pustaka; bagian daftar pustaka dikeluarkan dari analisis.",
    "Versi ini tidak memakai classifier machine learning.",
    "Hasil tidak boleh dijadikan satu-satunya dasar sanksi akademik; wajib disertai telaah manusia.",
]
NO_REF = {"references": [], "counts": {}, "total": 0, "indicators": [], "online": False}
NO_ML = {"status": "Tidak digunakan", "label": "-", "probability": None, "paragraph_probs": {},
         "message": "Versi ini tidak memakai classifier ML; penilaian hanya berdasarkan karakteristik tulisan."}

def run_analysis(filename: str, data: bytes, settings: dict | None = None, lang: str = "id") -> dict:
    settings = settings or config.load_settings(); settings["llm_enabled"] = settings.get("llm_enabled", False)
    t0 = time.time(); trace = []
    mark = lambda n: trace.append({"step": n, "t": round(time.time() - t0, 2)})
    doc = extract_document(filename, data, settings); mark("extraction")
    seg = segment_document(doc.pages, doc.file_type); mark("segmentation")
    ling = linguistic_analyzer.analyze(seg, lang); mark("linguistic")
    struct = structural_analyzer.analyze(seg, lang); mark("structural")
    content = content_analyzer.analyze(seg, lang, settings); mark("content")
    cons = consistency_analyzer.analyze(seg, lang); mark("consistency")
    ev = aggregate(seg, ling, struct, content, cons, NO_REF, NO_ML)
    wc = sum(p["words"] for p in seg["paragraphs"] if p["section"] != "daftar_pustaka")
    cats = {k: category_score(b.get("indicators", [])) for k, b in (("linguistic", ling), ("structural", struct), ("content", content), ("consistency", cons))}
    s = dict(settings); w = dict(s["weights"]); w["ml"] = 0; s["weights"] = w
    evaluation = overall(cats, {}, NO_REF, s, wc, config.MIN_WORDS_FOR_ANALYSIS); mark("evaluation")
    return {"app_version": config.APP_VERSION + "-colab", "analyzed_at": datetime.datetime.now().isoformat(timespec="seconds"), "language": lang,
            "document": {**{k: v for k, v in doc.to_dict().items() if k != "pages"}, "paragraph_count": len(seg["paragraphs"]), "analyzed_word_count": wc},
            "segmentation": {"title": seg["title"], "sections_found": seg["sections_found"], "sections_missing": seg["sections_missing"],
                             "headings": seg["headings"], "unrecognized_paragraphs": seg["unrecognized_paragraphs"]},
            "paragraphs": [{k: p[k] for k in ("id", "page", "section", "text", "words")} for p in seg["paragraphs"]],
            "linguistic": ling, "structural": struct, "content": content, "consistency": cons, "reference": NO_REF, "ml": NO_ML,
            "category_scores": {k: {"score": v[0], "n_scored": v[1]} for k, v in cats.items()},
            "evidence": ev, "evaluation": evaluation, "limitations": LIMITATIONS, "trace": trace,
            "disclaimer": "Skor indikasi BUKAN probabilitas bahwa dokumen dibuat AI. Ini ringkasan berbobot dari indikator karakteristik tulisan."}
