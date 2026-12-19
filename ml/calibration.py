"""Analisis kalibrasi: Expected Calibration Error + reliability bins."""
import numpy as np
def reliability(y_true, prob, n_bins=10):
    y_true = np.asarray(y_true); prob = np.asarray(prob); bins = np.linspace(0, 1, n_bins + 1); out = []; ece = 0.0
    for i in range(n_bins):
        m = (prob >= bins[i]) & (prob < bins[i + 1] if i < n_bins - 1 else prob <= bins[i + 1])
        if m.sum():
            acc, conf = y_true[m].mean(), prob[m].mean(); ece += m.mean() * abs(acc - conf)
            out.append({"bin": f"{bins[i]:.1f}-{bins[i+1]:.1f}", "n": int(m.sum()), "mean_pred": float(conf), "frac_pos": float(acc)})
    return {"ece": float(ece), "bins": out}
