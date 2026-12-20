"""Pemeriksaan bahwa pengolah (ComputeServer) tidak memegang kunci rahasia.

Ini adalah uji tingkat implementasi, bukan bukti keamanan kriptografis. Jaminan kerahasiaan
data tetap bertumpu pada asumsi RLWE (CKKS) dan DCR (Paillier) pada BAB II.

    python security_check.py            # mencetak tabel hasil pemeriksaan
"""
from __future__ import annotations

import os
import sys
import tempfile

import numpy as np
import tenseal as ts
from phe import paillier

from ckks_scheme import CKKSOwner, CKKSServer
from data_gen import generate_grades
from paillier_scheme import PaillierOwner, PaillierServer

results: list[tuple[str, str, bool, str]] = []


def check(scheme: str, name: str, ok: bool, detail: str = "") -> None:
    results.append((scheme, name, bool(ok), detail))


def raises(fn) -> str | None:
    """Mengembalikan nama galat bila fn() melempar pengecualian, atau None bila berhasil."""
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return type(e).__name__
    return None


x, y = generate_grades(100)

# ------------------------------- CKKS ---------------------------------------------------
owner, server = CKKSOwner(), CKKSServer()
public_bytes = owner.keygen()          # satu-satunya bahan kunci yang dikirim ke pengolah
server.load_context(public_bytes)
payload = owner.encrypt_columns(x, y)  # ciphertext yang dikirim ke pengolah
result = server.evaluate(payload)      # hasil evaluasi yang dikembalikan

# Pemeriksaan 1: status konteks di kedua sisi
check("CKKS", "Konteks pemilik memuat kunci rahasia", owner.ctx.has_secret_key())
check("CKKS", "Konteks pengolah TIDAK memuat kunci rahasia", not server.ctx.has_secret_key(),
      f"is_private={server.ctx.is_private()}")

# Pemeriksaan 2: pengolah tidak dapat mendekripsi ciphertext masukan maupun hasil
ct_in = ts.ckks_vector_from(server.ctx, payload["X"])
ct_out = ts.ckks_vector_from(server.ctx, result["XX"])
e_in, e_out = raises(ct_in.decrypt), raises(ct_out.decrypt)
check("CKKS", "Pengolah gagal mendekripsi ciphertext masukan", e_in is not None, str(e_in))
check("CKKS", "Pengolah gagal mendekripsi hasil komputasi", e_out is not None, str(e_out))

# Pemeriksaan 3: pemilik data (satu-satunya pemegang kunci) berhasil mendekripsi hasil yang sama
dec = ts.ckks_vector_from(owner.ctx, result["XX"]).decrypt()[0]
exact = float((x * x).sum())
check("CKKS", "Pemilik berhasil mendekripsi hasil yang sama", abs(dec - exact) / exact < 1e-5,
      f"dekripsi={dec:.4f}, acuan={exact:.4f}")

# Pemeriksaan 4: tingkat byte, bahan kunci rahasia tidak muncul pada data yang dikirim
with tempfile.TemporaryDirectory() as tmp:  # SecretKey.save() hanya dapat menulis ke berkas
    sk_path = os.path.join(tmp, "sk.bin")
    owner.ctx.secret_key().data.save(sk_path)
    with open(sk_path, "rb") as f:
        sk_bytes = f.read()
sent = public_bytes + b"".join(payload.values()) + b"".join(result.values())
window = 64


def contains_key_material(blob: bytes) -> bool:
    return any(sk_bytes[i:i + window] in blob for i in range(0, len(sk_bytes) - window, window))


check("CKKS", "Tidak ada bagian kunci rahasia pada seluruh data yang dikirim", not contains_key_material(sent),
      f"kunci rahasia {len(sk_bytes):,} B diperiksa per blok {window} B terhadap {len(sent):,} B".replace(",", "."))
# Kontrol negatif: pemindai harus mendeteksi kebocoran bila kunci rahasia sengaja disisipkan.
check("CKKS", "Kontrol negatif: pemindai mendeteksi kunci rahasia yang sengaja disisipkan",
      contains_key_material(sent + sk_bytes))

# Pemeriksaan 5: isi konteks pengolah hanyalah kunci evaluasi (Galois dan relinearisasi).
# Catatan: TenSEAL membuang kunci Galois dan relinearisasi saat save_secret_key=True, sehingga
# membandingkan ukuran dengan konteks "lengkap" tidak bermakna; isi konteks diperiksa langsung.
galois_b = len(owner.ctx.serialize(save_public_key=False, save_secret_key=False,
                                   save_galois_keys=True, save_relin_keys=False))
relin_b = len(owner.ctx.serialize(save_public_key=False, save_secret_key=False,
                                  save_galois_keys=False, save_relin_keys=True))
check("CKKS", "Konteks pengolah hanya memuat kunci evaluasi (Galois dan relinearisasi)",
      server.ctx.has_galois_keys() and server.ctx.has_relin_keys()
      and not server.ctx.has_public_key() and not server.ctx.has_secret_key(),
      f"Galois {galois_b:,} B, relinearisasi {relin_b:,} B".replace(",", "."))

# ------------------------------ Paillier --------------------------------------------------
p_owner = PaillierOwner(2048)
pk_bytes = p_owner.keygen()
p_server = PaillierServer(p_owner.ct_bytes)
p_server.load_public_key(pk_bytes)
p_payload = p_owner.encrypt_columns(x, y)
p_result = p_server.evaluate(p_payload)

check("Paillier", "Objek kunci pada pengolah hanya kunci publik",
      isinstance(p_server.pk, paillier.PaillierPublicKey) and not hasattr(p_server.pk, "decrypt"),
      type(p_server.pk).__name__)
check("Paillier", "Pengolah tidak memiliki atribut kunci rahasia",
      not any(hasattr(p_server, a) for a in ("sk", "_sk", "private_key")))
check("Paillier", "Data yang diterima pengolah hanya n (kunci publik)", len(pk_bytes) == 2048 // 8,
      f"{len(pk_bytes)} B")

# Enkripsi probabilistik: dua enkripsi dari nilai yang sama menghasilkan ciphertext berbeda
c1 = p_owner.pk.encrypt(7250).ciphertext(be_secure=False)
c2 = p_owner.pk.encrypt(7250).ciphertext(be_secure=False)
check("Paillier", "Dua enkripsi nilai yang sama menghasilkan ciphertext berbeda (probabilistik)", c1 != c2)

# Pemilik berhasil, dan hasil sesuai nilai eksak
s = p_owner.decrypt_sums(p_result)
check("Paillier", "Pemilik berhasil mendekripsi jumlah", s["X"] == int(np.rint(x * 100).astype(np.int64).sum()),
      f"sum(X)={s['X']}")

# ------------------------------- Ringkasan ----------------------------------------------------
width = max(len(r[1]) for r in results)
for scheme, name, ok, detail in results:
    print(f"[{'LULUS' if ok else 'GAGAL'}] {scheme:8s} {name:{width}s}  {detail}")
failed = [r for r in results if not r[2]]
print(f"\n{len(results) - len(failed)}/{len(results)} pemeriksaan lulus")
sys.exit(1 if failed else 0)
