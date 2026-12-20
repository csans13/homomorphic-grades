from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field

from baseline import stats_from_sums


@contextmanager
def timer(store: dict, key: str):
    """Mengukur waktu dinding (detik) satu tahap dengan time.perf_counter."""
    t0 = time.perf_counter()
    try:
        yield
    finally:
        store[key] = time.perf_counter() - t0


@dataclass
class RunResult:
    scheme: str
    n: int
    times: dict = field(default_factory=dict) # keygen, encrypt, evaluate, decrypt (detik)
    sizes: dict = field(default_factory=dict) # keys, upload, download (byte)
    estimate: dict = field(default_factory=dict) # rata-rata, variansi, simpangan baku, korelasi


class Analyst:
    @staticmethod
    def analyze(n: int, sx, sy, sxx, syy, sxy) -> dict:
        return stats_from_sums(n, sx, sy, sxx, syy, sxy)
