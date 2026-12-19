"""Metrik evaluasi biner (1 = AI-generated)."""
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix, roc_auc_score, brier_score_loss
from ml.calibration import reliability
def evaluate(y_true, prob, threshold=0.5):
    y_pred = [int(p >= threshold) for p in prob]
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    r = {"n": len(y_true), "accuracy": accuracy_score(y_true, y_pred), "precision": precision_score(y_true, y_pred, zero_division=0),
         "recall": recall_score(y_true, y_pred, zero_division=0), "f1": f1_score(y_true, y_pred, zero_division=0),
         "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
         "false_positive_rate": fp / (fp + tn) if (fp + tn) else None, "false_negative_rate": fn / (fn + tp) if (fn + tp) else None,
         "brier": brier_score_loss(y_true, prob)}
    try: r["roc_auc"] = roc_auc_score(y_true, prob)
    except ValueError: r["roc_auc"] = None
    r["calibration"] = reliability(y_true, prob)
    return r
