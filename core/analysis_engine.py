"""Orkestrator pipeline: Upload → Extraction → Cleaning → Segmentation → Analyzer → ML → Evidence → Evaluation."""
from __future__ import annotations
import datetime, time
import config
from core.document_processor import extract_document
from core.text_segmenter import segment_document
from core.evidence_engine import aggregate
from core.scoring_engine import category_score, overall
from analyzers import linguistic_analyzer, structural_analyzer, content_analyzer, consistency_analyzer, reference_verifier, ai_detector

LIMITATIONS = [
    "Tidak ada metode otomatis yang dapat memastikan siapa penulis suatu dokumen; hasil ini adalah skrining awal berbasis indikator.",
    "Indikator linguistik/struktural adalah heuristik yang bobotnya belum dikalibrasi pada data validasi berbahasa Indonesia.",
    "Tulisan akademik manusia yang formal, penulis non-penutur asli, dan teks yang disunting dengan alat tata bahasa dapat memicu indikasi palsu (false positive).",
    "Teks AI yang telah diparafrase atau disunting manusia dapat lolos dari deteksi (false negative).",
    "Referensi 'Not Found' tidak berarti fiktif; banyak buku dan jurnal lokal tidak terindeks Crossref/OpenAlex.",
    "Hasil tidak boleh dijadikan satu-satunya dasar sanksi akademik; wajib disertai telaah manusia (mis. wawancara, riwayat draf).",
]

def run_analysis(filename: str, data: bytes, settings: dict | None = None, lang: str | None = None,
                 options: dict | None = None, progress=None) -> dict:
    settings = settings or config.load_settings(); lang = lang or settings.get("doc_language", "id")
    opt = {"linguistic": True, "structural": True, "content": True, "consistency": True, "reference": True, "ml": True, **(options or {})}
    step = (lambda f, m: progress(f, m)) if progress else (lambda f, m: None)
    t0 = time.time(); trace = []
    def mark(name): trace.append({"step": name, "t": round(time.time() - t0, 2)})
    step(0.05, "Mengekstrak dokumen…"); doc = extract_document(filename, data, settings); mark("extraction")
    step(0.15, "Membersihkan & segmentasi…"); seg = segment_document(doc.pages, doc.file_type); mark("segmentation")
    empty = {"indicators": []}
    step(0.25, "Analisis linguistik…"); ling = linguistic_analyzer.analyze(seg, lang) if opt["linguistic"] else empty; mark("linguistic")
    step(0.35, "Analisis struktural…"); struct = structural_analyzer.analyze(seg, lang) if opt["structural"] else empty; mark("structural")
    step(0.45, "Analisis substansi…"); content = content_analyzer.analyze(seg, lang, settings) if opt["content"] else empty; mark("content")
    step(0.60, "Verifikasi referensi…")
    ref = reference_verifier.verify(seg, settings, online=bool(settings.get("reference_check_online"))) if opt["reference"] else {"references": [], "counts": {}, "total": 0, "indicators": [], "online": False}
    mark("reference")
    step(0.75, "Analisis konsistensi…"); cons = consistency_analyzer.analyze(seg, lang) if opt["consistency"] else empty; mark("consistency")
    step(0.85, "AI classifier…"); ml = ai_detector.analyze(seg) if opt["ml"] else {"status": "Disabled", "probability": None, "label": "Inconclusive", "paragraph_probs": {}, "message": "Dinonaktifkan pengguna."}
    mark("ml")
    step(0.92, "Agregasi bukti…"); ev = aggregate(seg, ling, struct, content, cons, ref, ml)
    wc = sum(p["words"] for p in seg["paragraphs"] if p["section"] != "daftar_pustaka")
    cats = {k: category_score(b.get("indicators", [])) for k, b in (("linguistic", ling), ("structural", struct), ("content", content), ("consistency", cons))}
    evaluation = overall(cats, ml, ref, settings, wc, config.MIN_WORDS_FOR_ANALYSIS); mark("evaluation")
    step(1.0, "Selesai.")
    return {
        "app_version": config.APP_VERSION, "analyzed_at": datetime.datetime.now().isoformat(timespec="seconds"), "language": lang,
        "options": opt, "document": {**{k: v for k, v in doc.to_dict().items() if k != "pages"}, "paragraph_count": len(seg["paragraphs"]),
                                     "analyzed_word_count": wc},
        "segmentation": {"title": seg["title"], "sections_found": seg["sections_found"], "sections_missing": seg["sections_missing"],
                         "headings": seg["headings"], "unrecognized_paragraphs": seg["unrecognized_paragraphs"]},
        "paragraphs": [{k: p[k] for k in ("id", "page", "section", "text", "words")} for p in seg["paragraphs"]],
        "linguistic": ling, "structural": struct, "content": content, "consistency": cons, "reference": ref, "ml": ml,
        "category_scores": {k: {"score": v[0], "n_scored": v[1]} for k, v in cats.items()},
        "evidence": ev, "evaluation": evaluation, "limitations": LIMITATIONS, "trace": trace,
        "disclaimer": "Skor indikasi BUKAN probabilitas bahwa dokumen dibuat AI. Ini adalah ringkasan berbobot dari indikator karakteristik tulisan.",
    }
