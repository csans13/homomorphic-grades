from __future__ import annotations

import argparse
import csv
import os
import sys

from baseline import STAT_KEYS, baseline_stats, errors
from ckks_scheme import run_ckks
from data_gen import generate_grades
from paillier_scheme import run_paillier

DEFAULT_SIZES = [100, 500, 1000, 4000]
DEFAULT_PAILLIER_REPS = {100: 10, 500: 5, 1000: 5, 4000: 3}  # Paillier lambat untuk N besar
DEFAULT_CKKS_REPS = 10
SEED = 2026

TIME_KEYS = ("keygen", "encrypt", "evaluate", "decrypt")
FIELDS = (
    ["scheme", "n", "rep"]
    + [f"t_{k}" for k in TIME_KEYS] + ["t_total"]
    + ["bytes_keys", "bytes_upload", "bytes_download"]
    + [f"abs_err_{k}" for k in STAT_KEYS] + [f"rel_err_{k}" for k in STAT_KEYS]
)


def parse_reps(items: list[str]) -> dict[int, int]:
    return {int(a): int(b) for a, b in (s.split(":") for s in items)}


def to_row(res, truth, rep: int) -> dict:
    row = {"scheme": res.scheme, "n": res.n, "rep": rep}
    for k in TIME_KEYS:
        row[f"t_{k}"] = res.times[k]
    row["t_total"] = sum(res.times[k] for k in TIME_KEYS)
    row["bytes_keys"] = res.sizes["keys"]
    row["bytes_upload"] = res.sizes["upload"]
    row["bytes_download"] = res.sizes["download"]
    row.update(errors(res.estimate, truth))
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES)
    ap.add_argument("--schemes", nargs="+", default=["CKKS", "Paillier"], choices=["CKKS", "Paillier"])
    ap.add_argument("--ckks-reps", type=int, default=DEFAULT_CKKS_REPS)
    ap.add_argument("--paillier-reps", nargs="+", default=None, help="format N:perulangan, mis. 100:10 4000:3")
    ap.add_argument("--out", default="results.csv")
    args = ap.parse_args()
    p_reps = parse_reps(args.paillier_reps) if args.paillier_reps else DEFAULT_PAILLIER_REPS

    runners = {"CKKS": run_ckks, "Paillier": run_paillier}

    # Pemanasan (tidak dicatat): memuat pustaka, mengisi cache, dan menstabilkan alokator memori.
    wx, wy = generate_grades(50, seed=SEED)
    for name in args.schemes:
        runners[name](wx, wy)

    new_file = not os.path.exists(args.out)
    with open(args.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for name in args.schemes:
            for n in args.sizes:
                reps = args.ckks_reps if name == "CKKS" else p_reps.get(n, 3)
                x, y = generate_grades(n, seed=SEED)
                truth = baseline_stats(x, y)
                for rep in range(1, reps + 1):
                    res = runners[name](x, y)
                    row = to_row(res, truth, rep)
                    w.writerow(row)
                    f.flush()
                    print(f"{name:8s} N={n:5d} rep {rep}/{reps}  total={row['t_total']:8.3f}s  "
                          f"enc={row['t_encrypt']:7.3f}s eval={row['t_evaluate']:6.3f}s  "
                          f"rel_err_var={row['rel_err_var_x']:.2e}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
