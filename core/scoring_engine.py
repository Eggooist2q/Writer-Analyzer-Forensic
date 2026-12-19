"""MODULE 9 (bagian) — Skor per kategori & penilaian keseluruhan berbobot yang dapat dikonfigurasi."""
from __future__ import annotations
import statistics

LEVELS = {"low": "Indikasi rendah", "mid": "Indikasi sedang", "high": "Indikasi tinggi", "none": "Tidak cukup bukti"}

def category_score(indicators: list[dict]):
    s = [i["score"] for i in indicators if i.get("score") is not None]
    return (statistics.mean(s), len(s)) if s else (None, 0)

def overall(cat_scores: dict, ml: dict, ref: dict, settings: dict, word_count: int, min_words: int) -> dict:
    W = dict(settings["weights"]); T = settings["thresholds"]
    parts = {}
    for k in ("linguistic", "structural", "consistency", "content"):
        sc, n = cat_scores.get(k, (None, 0))
        if sc is not None and n >= 2 or (k == "consistency" and sc is not None):
            parts[k] = sc
    if ml.get("probability") is not None:
        parts["ml"] = ml["probability"]
        if ml.get("status") != "Validated (internal test set)": W["ml"] = W["ml"] * 0.5  # model eksperimental: bobot dikurangi
    used = {k: W[k] for k in parts if W.get(k, 0) > 0}
    reasons = []
    if word_count < min_words: reasons.append(f"Teks hanya {word_count} kata (< {min_words}); statistik tidak stabil.")
    if len(parts) < 2: reasons.append("Kurang dari dua kelompok indikator yang dapat dinilai.")
    if reasons or not used:
        return {"level": LEVELS["none"], "level_key": "none", "score": None, "components": parts, "weights_used": used,
                "reasons": reasons, "agreement": None}
    total = sum(used.values()); score = sum(parts[k] * used[k] for k in used) / total
    spread = statistics.pstdev(list(parts.values())) if len(parts) > 1 else 0
    # Ketidaksepakatan tinggi antar komponen di sekitar ambang -> Tidak cukup bukti
    if spread > 0.30 and T["low"] - 0.05 <= score <= T["high"] + 0.05:
        return {"level": LEVELS["none"], "level_key": "none", "score": round(score, 3), "components": parts, "weights_used": used,
                "reasons": ["Komponen analisis saling bertentangan (simpangan antarkomponen > 0,30)."], "agreement": round(1 - spread, 3)}
    key = "high" if score >= T["high"] else "mid" if score >= T["low"] else "low"
    return {"level": LEVELS[key], "level_key": key, "score": round(score, 3), "components": parts, "weights_used": used,
            "reasons": [], "agreement": round(1 - spread, 3)}
