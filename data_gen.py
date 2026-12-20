from __future__ import annotations

import numpy as np

DEFAULT_MEAN = (72.0, 70.0)
DEFAULT_STD = (12.0, 13.0)
DEFAULT_RHO = 0.7  # korelasi target sebelum pemotongan dan pembulatan


def generate_grades(
    n: int,
    seed: int = 2026,
    mean: tuple[float, float] = DEFAULT_MEAN,
    std: tuple[float, float] = DEFAULT_STD,
    rho: float = DEFAULT_RHO,
) -> tuple[np.ndarray, np.ndarray]:
    """Mengembalikan (x, y): dua array float64 berukuran n, nilai 0..100 dengan 2 desimal."""
    rng = np.random.default_rng(seed)
    cov = np.array(
        [
            [std[0] ** 2, rho * std[0] * std[1]],
            [rho * std[0] * std[1], std[1] ** 2],
        ]
    )
    kept = np.empty((0, 2))
    while len(kept) < n:
        draw = rng.multivariate_normal(mean, cov, size=2 * n + 16)
        ok = np.all((draw >= 0.0) & (draw <= 100.0), axis=1)
        kept = np.vstack([kept, draw[ok]])
    kept = np.round(kept[:n], 2)
    return kept[:, 0].copy(), kept[:, 1].copy()


if __name__ == "__main__":
    x, y = generate_grades(1000)
    print("N =", len(x), "mean =", x.mean().round(3), y.mean().round(3),
          "corr =", np.corrcoef(x, y)[0, 1].round(3))
