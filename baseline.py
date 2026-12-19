from __future__ import annotations

import math

import numpy as np

STAT_KEYS = ("mean_x", "var_x", "std_x", "corr_xy")


def baseline_stats(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    return {
        "mean_x": float(np.mean(x)),
        "var_x": float(np.var(x, ddof=1)),
        "std_x": float(np.std(x, ddof=1)),
        "corr_xy": float(np.corrcoef(x, y)[0, 1]),
    }


def stats_from_sums(n: int, sx, sy, sxx, syy, sxy) -> dict[str, float]:
    """dinyatakan lewat jumlah dan jumlah kuadrat."""
    mean_x = sx / n
    var_x = (sxx - sx * sx / n) / (n - 1)
    num = n * sxy - sx * sy
    den_sq = (n * sxx - sx * sx) * (n * syy - sy * sy)
    return {
        "mean_x": float(mean_x),
        "var_x": float(var_x),
        "std_x": math.sqrt(float(var_x)),
        "corr_xy": float(num) / math.sqrt(float(den_sq)),
    }


def errors(estimate: dict[str, float], truth: dict[str, float]) -> dict[str, float]:
    """Galat absolut dan relatif per statistik."""
    out: dict[str, float] = {}
    for k in STAT_KEYS:
        abs_e = abs(estimate[k] - truth[k])
        out[f"abs_err_{k}"] = abs_e
        out[f"rel_err_{k}"] = abs_e / abs(truth[k]) if truth[k] != 0 else float("nan")
    return out
