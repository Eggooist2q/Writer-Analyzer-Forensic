"""Muat model terlatih (jika ada) dan prediksi per dokumen & per paragraf."""
from __future__ import annotations
import json
import config

def load_model():
    mp, cp = config.MODEL_DIR / "baseline_model.joblib", config.MODEL_DIR / "model_card.json"
    if not mp.exists() or not cp.exists(): return None, None
    import joblib
    return joblib.load(mp), json.loads(cp.read_text(encoding="utf-8"))

def predict_texts(model, texts):
    return model.predict_proba(texts)[:, 1].tolist()
