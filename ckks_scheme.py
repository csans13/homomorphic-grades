from __future__ import annotations

import numpy as np
import tenseal as ts

from common import Analyst, RunResult, timer

POLY_DEGREE = 8192
COEFF_BITS = [60, 40, 40, 60]
GLOBAL_SCALE = 2 ** 40


class CKKSOwner:
    def __init__(self):
        self.ctx = None

    def keygen(self) -> bytes:
        ctx = ts.context(ts.SCHEME_TYPE.CKKS, poly_modulus_degree=POLY_DEGREE,
                         coeff_mod_bit_sizes=COEFF_BITS)
        ctx.global_scale = GLOBAL_SCALE
        ctx.generate_galois_keys()  # diperlukan untuk rotate-and-add pada sum()
        self.ctx = ctx
        return ctx.serialize(save_public_key=False, save_secret_key=False,
                             save_galois_keys=True, save_relin_keys=True)

    def encrypt_columns(self, x: np.ndarray, y: np.ndarray) -> dict[str, bytes]:
        return {
            "X": ts.ckks_vector(self.ctx, x.tolist()).serialize(),
            "Y": ts.ckks_vector(self.ctx, y.tolist()).serialize(),
        }

    def decrypt_sums(self, result: dict[str, bytes]) -> dict[str, float]:
        return {k: ts.ckks_vector_from(self.ctx, b).decrypt()[0] for k, b in result.items()}


class CKKSServer:
    def __init__(self):
        self.ctx = None

    def load_context(self, public_bytes: bytes) -> None:
        self.ctx = ts.context_from(public_bytes)

    def evaluate(self, payload: dict[str, bytes]) -> dict[str, bytes]:
        xv = ts.ckks_vector_from(self.ctx, payload["X"])
        yv = ts.ckks_vector_from(self.ctx, payload["Y"])
        out = {
            "X": xv.sum(),
            "Y": yv.sum(),
            "XX": (xv * xv).sum(),   # perkalian ciphertext (pers. 6) + relinearisasi + rescale
            "YY": (yv * yv).sum(),
            "XY": (xv * yv).sum(),
        }
        return {k: v.serialize() for k, v in out.items()}


def run_ckks(x: np.ndarray, y: np.ndarray) -> RunResult:
    n = len(x)
    if n > POLY_DEGREE // 2:
        raise ValueError(f"N={n} melebihi jumlah slot {POLY_DEGREE // 2}; perlu pemecahan ciphertext.")
    res = RunResult("CKKS", n)
    owner, server = CKKSOwner(), CKKSServer()

    with timer(res.times, "keygen"):
        public_bytes = owner.keygen()
        server.load_context(public_bytes)
    res.sizes["keys"] = len(public_bytes)

    with timer(res.times, "encrypt"):
        payload = owner.encrypt_columns(x, y)
    res.sizes["upload"] = sum(len(b) for b in payload.values())

    with timer(res.times, "evaluate"):
        result = server.evaluate(payload)
    res.sizes["download"] = sum(len(b) for b in result.values())

    with timer(res.times, "decrypt"):
        s = owner.decrypt_sums(result)

    res.estimate = Analyst.analyze(n, s["X"], s["Y"], s["XX"], s["YY"], s["XY"])
    return res
