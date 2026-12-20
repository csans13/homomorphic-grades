from __future__ import annotations

import functools
import operator
from fractions import Fraction

import numpy as np
from phe import paillier
from phe.paillier import EncryptedNumber

from common import Analyst, RunResult, timer

SCALE = 100  # 2 digit desimal
COLUMNS = ("X", "Y", "XX", "YY", "XY")


class PaillierOwner:
    """Pemilik data (bagian akademik): memegang kunci rahasia dan data asli."""

    def __init__(self, key_bits: int = 2048):
        self.key_bits = key_bits
        self.ct_bytes = (2 * key_bits) // 8  # ukuran ciphertext = 2*log2(n) bit
        self.pk = None
        self._sk = None

    def keygen(self) -> bytes:
        self.pk, self._sk = paillier.generate_paillier_keypair(n_length=self.key_bits)
        return self.pk.n.to_bytes(self.key_bits // 8, "big")

    def encrypt_columns(self, x: np.ndarray, y: np.ndarray) -> dict[str, bytes]:
        xi = np.rint(x * SCALE).astype(np.int64)
        yi = np.rint(y * SCALE).astype(np.int64)
        cols = {"X": xi, "Y": yi, "XX": xi * xi, "YY": yi * yi, "XY": xi * yi}
        payload = {}
        for name, arr in cols.items():
            blobs = []
            for v in arr.tolist():
                ct = self.pk.encrypt(int(v)).ciphertext(be_secure=False)
                blobs.append(ct.to_bytes(self.ct_bytes, "big"))
            payload[name] = b"".join(blobs)
        return payload

    def decrypt_sums(self, result: dict[str, bytes]) -> dict[str, int]:
        sums = {}
        for name, blob in result.items():
            c = int.from_bytes(blob, "big")
            sums[name] = int(self._sk.decrypt(EncryptedNumber(self.pk, c, 0)))
        return sums


class PaillierServer:
    """Pengolah semi-jujur: hanya memiliki kunci publik dan ciphertext."""

    def __init__(self, ct_bytes: int):
        self.ct_bytes = ct_bytes
        self.pk = None

    def load_public_key(self, pk_bytes: bytes) -> None:
        self.pk = paillier.PaillierPublicKey(int.from_bytes(pk_bytes, "big"))

    def evaluate(self, payload: dict[str, bytes]) -> dict[str, bytes]:
        out = {}
        for name, blob in payload.items():
            cts = [
                EncryptedNumber(self.pk, int.from_bytes(blob[i:i + self.ct_bytes], "big"), 0)
                for i in range(0, len(blob), self.ct_bytes)
            ]
            total = functools.reduce(operator.add, cts)  # perkalian ciphertext mod n^2 (pers. 9)
            out[name] = total.ciphertext(be_secure=False).to_bytes(self.ct_bytes, "big")
        return out


def run_paillier(x: np.ndarray, y: np.ndarray, key_bits: int = 2048) -> RunResult:
    n = len(x)
    res = RunResult("Paillier", n)
    owner = PaillierOwner(key_bits)
    server = PaillierServer(owner.ct_bytes)

    # 1) Setup: pembangkitan kunci, pengiriman kunci publik, pemuatan di sisi pengolah
    with timer(res.times, "keygen"):
        pk_bytes = owner.keygen()
        server.load_public_key(pk_bytes)
    res.sizes["keys"] = len(pk_bytes)

    # 2) Enkripsi dan serialisasi di sisi pemilik data
    with timer(res.times, "encrypt"):
        payload = owner.encrypt_columns(x, y)
    res.sizes["upload"] = sum(len(b) for b in payload.values())

    # 3) Evaluasi homomorfik di sisi pengolah
    with timer(res.times, "evaluate"):
        result = server.evaluate(payload)
    res.sizes["download"] = sum(len(b) for b in result.values())

    # 4) Dekripsi di sisi pemilik data
    with timer(res.times, "decrypt"):
        s = owner.decrypt_sums(result)

    # 5) Analis menyusun statistik; pembagian skala dilakukan eksak dengan Fraction
    res.estimate = Analyst.analyze(
        n,
        Fraction(s["X"], SCALE), Fraction(s["Y"], SCALE),
        Fraction(s["XX"], SCALE ** 2), Fraction(s["YY"], SCALE ** 2), Fraction(s["XY"], SCALE ** 2),
    )
    return res
