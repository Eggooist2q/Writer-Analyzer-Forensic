"""MODULE 8 — AI Detection Engine. Jujur: tanpa model terlatih, classifier dinyatakan TIDAK AKTIF."""
from __future__ import annotations
from ml.predict import load_model, predict_texts

def classify(prob: float, status: str, para_probs: list[float]) -> str:
    if prob is None: return "Inconclusive"
    hi = [p for p in para_probs if p >= 0.7]; lo = [p for p in para_probs if p <= 0.3]
    if 0.4 <= prob <= 0.6: return "Inconclusive"
    if prob > 0.6:
        if lo and len(lo) / max(1, len(para_probs)) >= 0.25: return "AI Generated and Human Edited (indikatif)"
        return "AI Generated (indikatif)"
    if hi and len(hi) / max(1, len(para_probs)) >= 0.2: return "AI Assisted (indikatif)"
    return "Human Written (indikatif)"

def analyze(seg: dict) -> dict:
    model, card = load_model()
    if model is None:
        return {"status": "Not Available", "label": "Inconclusive", "probability": None, "paragraph_probs": {},
                "message": "Belum ada model terlatih di folder models/. Latih model dengan dataset berlabel (lihat docs/MODEL_TRAINING.md). "
                           "Skor ML tidak disertakan dalam penilaian.", "card": None}
    paras = [p for p in seg["paragraphs"] if p["section"] != "daftar_pustaka" and p["words"] >= 40]
    full = " ".join(p["text"] for p in paras)
    prob = predict_texts(model, [full])[0]
    pp = predict_texts(model, [p["text"] for p in paras]) if paras else []
    status = card.get("status", "Experimental")
    return {"status": status, "probability": prob, "paragraph_probs": {p["id"]: v for p, v in zip(paras, pp)},
            "label": classify(prob, status, pp), "card": {k: card.get(k) for k in ("created", "best_model", "label_counts", "status", "status_reason", "split")},
            "test_metrics": card.get("results", {}).get(card.get("best_model"), {}),
            "message": ("Model berstatus EXPERIMENTAL — probabilitas belum tervalidasi secara memadai." if status != "Validated (internal test set)"
                        else "Probabilitas terkalibrasi pada test set internal; tetap bukan kepastian.")}
