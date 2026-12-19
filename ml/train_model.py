"""
Latih baseline classifier dari dataset berlabel.

Format CSV (data/datasets/*.csv) kolom wajib:
  text   : isi teks
  label  : human | ai | ai_edited | ai_assisted
  group  : ID sumber/penulis/dokumen (untuk mencegah data leakage)
Kolom opsional: generator (mis. gpt-4o, gemini), genre, lang

Contoh:
  python -m ml.train_model --data data/datasets/korpus.csv
  python -m ml.train_model --data data/datasets/korpus.csv --holdout-generator gemini

Biner: human (0) vs {ai, ai_edited, ai_assisted} (1). Split berbasis group (GroupShuffleSplit),
kalibrasi isotonic/sigmoid (CalibratedClassifierCV), evaluasi pada test set yang tidak pernah dilihat.
"""
from __future__ import annotations
import argparse, json, datetime
import numpy as np, pandas as pd, joblib
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import GroupShuffleSplit
from ml.feature_extractor import build_features
from ml.evaluate_model import evaluate
import config

AI_LABELS = {"ai", "ai_edited", "ai_assisted"}
MIN_SAMPLES_PER_CLASS = 200  # di bawah ini model selalu berstatus Experimental

def load_dataset(path):
    df = pd.read_csv(path)
    for c in ("text", "label", "group"):
        if c not in df.columns: raise ValueError(f"Kolom '{c}' wajib ada di dataset.")
    df = df.dropna(subset=["text", "label", "group"]); df["label"] = df["label"].str.strip().str.lower()
    df = df[df["label"].isin({"human"} | AI_LABELS)]; df = df[df["text"].str.split().str.len() >= 50]
    df["y"] = df["label"].isin(AI_LABELS).astype(int)
    return df.reset_index(drop=True)

def make_models(n):
    return {"logreg": LogisticRegression(max_iter=2000, C=2.0, class_weight="balanced"),
            "linear_svm": LinearSVC(C=0.5, class_weight="balanced"),
            "random_forest": RandomForestClassifier(n_estimators=300, n_jobs=-1, class_weight="balanced", random_state=42)}

def train(data_path, holdout_generator=None, test_size=0.25, out_dir=None, seed=42):
    out_dir = out_dir or config.MODEL_DIR
    df = load_dataset(data_path)
    if holdout_generator and "generator" in df.columns:
        test_mask = (df["generator"].str.lower() == holdout_generator.lower()) | (df["y"] == 0) & (df["group"].apply(hash) % 4 == 0)
        train_df, test_df = df[~test_mask], df[test_mask]
        split_desc = f"cross-generator: test = generator '{holdout_generator}' + 25% grup manusia"
    else:
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        tr, te = next(gss.split(df, df["y"], df["group"])); train_df, test_df = df.iloc[tr], df.iloc[te]
        split_desc = f"GroupShuffleSplit {int((1-test_size)*100)}/{int(test_size*100)} berdasarkan kolom group"
    assert not set(train_df["group"]) & set(test_df["group"]), "Data leakage: group tumpang tindih"
    results, best = {}, None
    method = "isotonic" if len(train_df) >= 1000 else "sigmoid"
    for name, clf in make_models(len(train_df)).items():
        pipe = Pipeline([("feat", build_features()), ("clf", CalibratedClassifierCV(clf, method=method, cv=3))])
        pipe.fit(train_df["text"].tolist(), train_df["y"].values)
        prob = pipe.predict_proba(test_df["text"].tolist())[:, 1]
        ev = evaluate(test_df["y"].values, prob); results[name] = ev
        # evaluasi per sublabel (mis. ai_edited)
        ev["by_label"] = {lab: float(np.mean((prob[test_df["label"].values == lab] >= 0.5) == (lab != "human")))
                          for lab in sorted(test_df["label"].unique())}
        if best is None or ev["f1"] > results[best[0]]["f1"]: best = (name, pipe)
    counts = df["label"].value_counts().to_dict()
    n_h, n_ai = int((df["y"] == 0).sum()), int((df["y"] == 1).sum())
    validated = n_h >= MIN_SAMPLES_PER_CLASS and n_ai >= MIN_SAMPLES_PER_CLASS and results[best[0]]["f1"] >= 0.80
    card = {"created": datetime.datetime.now().isoformat(timespec="seconds"), "dataset": str(data_path),
            "label_counts": counts, "n_train": len(train_df), "n_test": len(test_df), "n_groups": int(df["group"].nunique()),
            "split": split_desc, "calibration_method": method, "best_model": best[0], "results": results,
            "status": "Validated (internal test set)" if validated else "Experimental",
            "status_reason": ("Memenuhi ambang minimum internal" if validated else
                              f"Dataset < {MIN_SAMPLES_PER_CLASS} sampel/kelas atau F1 < 0,80 — hasil tidak boleh dianggap tervalidasi."),
            "limitations": ["Kinerja hanya berlaku untuk distribusi data uji ini.",
                            "Belum tentu tergeneralisasi ke generator AI, genre, atau penyuntingan yang tidak ada di dataset."]}
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(best[1], out_dir / "baseline_model.joblib")
    (out_dir / "model_card.json").write_text(json.dumps(card, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    write_markdown_report(card, out_dir / "evaluation_report.md")
    return card

def write_markdown_report(card, path):
    L = [f"# Laporan Evaluasi Model\n", f"- Dibuat: {card['created']}", f"- Dataset: `{card['dataset']}`",
         f"- Label: {card['label_counts']}", f"- Train/Test: {card['n_train']}/{card['n_test']} ({card['split']})",
         f"- Kalibrasi: {card['calibration_method']}", f"- **Status: {card['status']}** — {card['status_reason']}\n",
         "| Model | Acc | Prec | Rec | F1 | FPR | FNR | AUC | ECE |", "|---|---|---|---|---|---|---|---|---|"]
    for n, r in card["results"].items():
        f = lambda v: "-" if v is None else f"{v:.3f}"
        L.append(f"| {n} | {f(r['accuracy'])} | {f(r['precision'])} | {f(r['recall'])} | {f(r['f1'])} | {f(r['false_positive_rate'])} | {f(r['false_negative_rate'])} | {f(r['roc_auc'])} | {f(r['calibration']['ece'])} |")
    L.append("\n## Keterbatasan\n" + "\n".join("- " + x for x in card["limitations"]))
    path.write_text("\n".join(L), encoding="utf-8")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--holdout-generator")
    a = ap.parse_args(); c = train(a.data, a.holdout_generator)
    print(json.dumps({k: c[k] for k in ("status", "best_model", "n_train", "n_test")}, indent=2)); print("Laporan: models/evaluation_report.md")
