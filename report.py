from __future__ import annotations

import argparse
import csv
import math
import os
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
COLOR = {"Paillier": BLUE, "CKKS": ORANGE}
MARKER = {"Paillier": "o", "CKKS": "s"}
SCHEMES = ("Paillier", "CKKS")
STATS = [("mean_x", "Rata-rata"), ("var_x", "Variansi"), ("std_x", "Simpangan baku"), ("corr_xy", "Korelasi")]
STAGES = [("keygen", "Setup (kunci)"), ("encrypt", "Enkripsi"), ("evaluate", "Evaluasi"), ("decrypt", "Dekripsi")]

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Liberation Sans"],
    "font.size": 9.5,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.facecolor": SURFACE,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK2,
    "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE,
})


# Pemuatan data dan statistik
def load(path: str) -> dict:
    rows: dict = defaultdict(list)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            d = {k: (v if k == "scheme" else float(v)) for k, v in r.items()}
            rows[(d["scheme"], int(d["n"]))].append(d)
    return rows


def ms(rows: dict, scheme: str, n: int, key: str) -> tuple[float, float]:
    vals = np.array([r[key] for r in rows[(scheme, n)]], dtype=float)
    return float(vals.mean()), float(vals.std(ddof=1)) if len(vals) > 1 else 0.0


def sizes_of(rows: dict) -> list[int]:
    return sorted({n for (_, n) in rows})


def have(rows: dict, scheme: str) -> bool:
    return any(s == scheme for (s, _) in rows)


# Pemformatan angka gaya Indonesia (koma desimal, titik ribuan)
def num_id(v: float, sig: int = 3) -> str:
    if v == 0:
        return "0"
    if abs(v) >= 1000:
        return f"{v:,.0f}".replace(",", ".")
    if abs(v) >= 1 and abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    if abs(v) < 1e-3:
        return f"{v:.{sig - 1}e}".replace(".", ",")
    return f"{v:.{sig}g}".replace(".", ",")


def sci_id(v: float, tex: bool = False) -> str:
    if v == 0:
        return "0"
    m, e = f"{v:.1e}".split("e")
    e = int(e)
    if tex:
        return f"${m.replace('.', '{,}')}\\times10^{{{e}}}$"
    return f"{m.replace('.', ',')}e{e:+03d}"


def sec_label(v: float) -> str:
    return f"{num_id(v)} s"


def kb_label(v_bytes: float) -> str:
    if v_bytes >= 1e6:
        return f"{num_id(v_bytes / 1e6)} MB"
    if v_bytes >= 1e3:
        return f"{num_id(v_bytes / 1e3)} KB"
    return f"{num_id(v_bytes)} B"


# Gaya sumbu
def style(ax, grid_axis: str = "both") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.grid(True, axis=grid_axis, color=GRID, linewidth=1.0, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def plain_log_formatter() -> FuncFormatter:
    return FuncFormatter(lambda v, _: num_id(v, 2))


def scheme_handles() -> list:
    return [
        Line2D([0], [0], color=COLOR[s], marker=MARKER[s], markersize=7, linewidth=2,
               markeredgecolor=SURFACE, markeredgewidth=1.5, label=s)
        for s in SCHEMES
    ]


def dot(ax, x, y, scheme: str) -> None:
    ax.scatter([x], [y], s=70, color=COLOR[scheme], marker=MARKER[scheme],
               edgecolors=SURFACE, linewidths=1.8, zorder=3)


# Gambar 1: waktu total vs N
def fig_total_time(rows, outdir):
    ns = sizes_of(rows)
    fig, ax = plt.subplots(figsize=(6.6, 4.1))
    style(ax)
    for s in SCHEMES:
        if not have(rows, s):
            continue
        xs = [n for n in ns if (s, n) in rows]
        m = [ms(rows, s, n, "t_total")[0] for n in xs]
        sd = [ms(rows, s, n, "t_total")[1] for n in xs]
        ax.errorbar(xs, m, yerr=sd, color=COLOR[s], marker=MARKER[s], markersize=7, linewidth=2,
                    markeredgecolor=SURFACE, markeredgewidth=1.5, elinewidth=1.2, capsize=3, zorder=3)
        ax.annotate(f"{s}\n{sec_label(m[-1])}", xy=(xs[-1], m[-1]), xytext=(9, 0),
                    textcoords="offset points", va="center", ha="left", color=INK2, fontsize=9)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(ns)
    ax.xaxis.set_major_formatter(plain_log_formatter())
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(plain_log_formatter())
    ax.set_xlim(ns[0] * 0.8, ns[-1] * 2.6)
    ax.set_xlabel("Jumlah mahasiswa N (skala log)")
    ax.set_ylabel("Waktu total satu alur (detik, skala log)")
    ax.legend(handles=scheme_handles(), frameon=False, loc="upper left", labelcolor=INK2)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "figures", "fig1_waktu_total.png"), dpi=200)
    plt.close(fig)


# Gambar 2: waktu per tahap pada N terbesar
def fig_stage_time(rows, outdir):
    n = sizes_of(rows)[-1]
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    style(ax, "x")
    ypos = {k: len(STAGES) - 1 - i for i, (k, _) in enumerate(STAGES)}
    for k, _ in STAGES:
        vals = {s: ms(rows, s, n, f"t_{k}")[0] for s in SCHEMES if (s, n) in rows}
        if len(vals) == 2:
            ax.plot(list(vals.values()), [ypos[k]] * 2, color=AXIS, linewidth=1.5, zorder=1)
        for s, v in vals.items():
            dot(ax, v, ypos[k], s)
            ax.annotate(sec_label(v), xy=(v, ypos[k]), xytext=(0, 10 if s == "Paillier" else -14),
                        textcoords="offset points", ha="center", color=INK2, fontsize=8.5)
    ax.set_xscale("log")
    ax.set_yticks(list(ypos.values()))
    ax.set_yticklabels([lbl for _, lbl in STAGES], color=INK2)
    ax.set_ylim(-0.7, len(STAGES) - 0.3)
    lo = min(r["t_" + k] for r in sum(rows.values(), []) for k, _ in STAGES if r["n"] == n)
    hi = max(r["t_" + k] for r in sum(rows.values(), []) for k, _ in STAGES if r["n"] == n)
    ax.set_xlim(lo / 6, hi * 3)
    ax.xaxis.set_major_formatter(plain_log_formatter())
    ax.set_xlabel(f"Waktu per tahap pada N = {n:,}".replace(",", ".") + " (detik, skala log)")
    fig.legend(handles=scheme_handles(), frameon=False, loc="lower center", ncol=2, labelcolor=INK2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(os.path.join(outdir, "figures", "fig2_waktu_tahap.png"), dpi=200)
    plt.close(fig)


# Gambar 3: ukuran ciphertext vs N dan ukuran kunci
def fig_sizes(rows, outdir):
    ns = sizes_of(rows)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.2, 4.0), gridspec_kw={"width_ratios": [1.6, 1]})
    style(ax)
    for s in SCHEMES:
        if not have(rows, s):
            continue
        xs = [n for n in ns if (s, n) in rows]
        m = [ms(rows, s, n, "bytes_upload")[0] / 1e6 for n in xs]
        ax.plot(xs, m, color=COLOR[s], marker=MARKER[s], markersize=7, linewidth=2,
                markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3)
        ax.annotate(f"{s}\n{num_id(m[-1])} MB", xy=(xs[-1], m[-1]), xytext=(9, 0),
                    textcoords="offset points", va="center", ha="left", color=INK2, fontsize=9)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(ns)
    ax.xaxis.set_major_formatter(plain_log_formatter())
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(plain_log_formatter())
    ax.set_xlim(ns[0] * 0.8, ns[-1] * 2.8)
    ax.set_xlabel("Jumlah mahasiswa N (skala log)")
    ax.set_ylabel("Ciphertext yang diunggah (MB, skala log)")
    ax.set_title("(a) Ukuran ciphertext masukan", loc="left", color=INK, fontsize=10)
    ax.legend(handles=scheme_handles(), frameon=False, loc="upper left", labelcolor=INK2)

    style(bx, "x")
    n_ref = ns[-1]
    vals = {s: ms(rows, s, n_ref, "bytes_keys")[0] / 1e3 for s in SCHEMES if (s, n_ref) in rows}
    if len(vals) == 2:
        bx.plot(list(vals.values()), [0, 0], color=AXIS, linewidth=1.5, zorder=1)
    for s, v in vals.items():
        dot(bx, v, 0, s)
        bx.annotate(kb_label(v * 1e3), xy=(v, 0), xytext=(0, 11 if s == "Paillier" else -15),
                    textcoords="offset points", ha="center", color=INK2, fontsize=8.5)
    bx.set_xscale("log")
    if vals:
        bx.set_xlim(min(vals.values()) / 8, max(vals.values()) * 8)
    bx.set_ylim(-1, 1)
    bx.set_yticks([])
    bx.set_xticks([t for t in (0.1, 10, 1e3, 1e5) if bx.get_xlim()[0] <= t <= bx.get_xlim()[1]])
    bx.xaxis.set_minor_locator(NullLocator())
    bx.xaxis.set_major_formatter(plain_log_formatter())
    bx.set_xlabel("Ukuran (KB, skala log)")
    bx.set_title("(b) Kunci publik/evaluasi", loc="left", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "figures", "fig3_ukuran.png"), dpi=200)
    plt.close(fig)


# Gambar 4: galat relatif per statistik pada N terbesar
def fig_error(rows, outdir):
    n = sizes_of(rows)[-1]
    floor = 1e-17
    eps = np.finfo(np.float64).eps
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    style(ax, "x")
    ypos = {k: len(STATS) - 1 - i for i, (k, _) in enumerate(STATS)}
    any_zero = False
    for k, _ in STATS:
        vals = {s: ms(rows, s, n, f"rel_err_{k}")[0] for s in SCHEMES if (s, n) in rows}
        plotted = {s: max(v, floor) for s, v in vals.items()}
        any_zero |= any(v < floor for v in vals.values())
        if len(plotted) == 2:
            ax.plot(list(plotted.values()), [ypos[k]] * 2, color=AXIS, linewidth=1.5, zorder=1)
        for s, v in plotted.items():
            dot(ax, v, ypos[k], s)
    ax.axvline(eps, color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=2)
    ax.annotate("ε float64 ≈ 2,2×10⁻¹⁶", xy=(eps, len(STATS) - 0.45), xytext=(5, 0),
                textcoords="offset points", ha="left", va="center", color=INK2, fontsize=8.5)
    ax.set_xscale("log")
    ax.set_yticks(list(ypos.values()))
    ax.set_yticklabels([lbl for _, lbl in STATS], color=INK2)
    ax.set_ylim(-0.7, len(STATS) - 0.2)
    ax.set_xlim(floor / 3, 1e-3)
    ax.set_xlabel(f"Galat relatif terhadap NumPy float64 pada N = {n:,}".replace(",", ".") + " (skala log)")
    fig.legend(handles=scheme_handles(), frameon=False, loc="lower center", ncol=2, labelcolor=INK2)
    if any_zero:
        fig.text(0.99, 0.015, "Galat tepat nol digambar pada 10⁻¹⁷.", ha="right", va="bottom",
                 color=INK2, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(outdir, "figures", "fig4_galat.png"), dpi=200)
    plt.close(fig)


# Tabel Markdown dan LaTeX
def write_table(path_base: str, header: list[str], body: list[list[str]], caption: str, label: str) -> None:
    md = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    md += ["| " + " | ".join(r) + " |" for r in body]
    with open(path_base + ".md", "w") as f:
        f.write(f"**{caption}**\n\n" + "\n".join(md) + "\n")

    def esc(s: str) -> str:
        return s if s.startswith("$") else s.replace("±", "$\\pm$").replace("_", "\\_").replace("%", "\\%")

    col = "ll" + "r" * (len(header) - 2)
    tex = [
        "\\begin{table}[t]", "\\centering", f"\\caption{{{caption}}}", f"\\label{{{label}}}",
        f"\\begin{{tabular}}{{{col}}}", "\\hline", " & ".join(header) + " \\\\", "\\hline",
    ]
    tex += [" & ".join(esc(c) for c in r) + " \\\\" for r in body]
    tex += ["\\hline", "\\end{tabular}", "\\end{table}"]
    with open(path_base + ".tex", "w") as f:
        f.write("\n".join(tex) + "\n")


def tables(rows, outdir):
    tdir = os.path.join(outdir, "tables")
    ns = sizes_of(rows)

    # Kinerja
    body = []
    for s in SCHEMES:
        for n in ns:
            if (s, n) not in rows:
                continue
            cells = [s, f"{n:,}".replace(",", ".")]
            for k in ("keygen", "encrypt", "evaluate", "decrypt", "total"):
                m, sd = ms(rows, s, n, f"t_{k}")
                cells.append(f"{num_id(m)} ± {num_id(sd)}")
            cells.append(str(len(rows[(s, n)])))
            body.append(cells)
    write_table(os.path.join(tdir, "tabel_kinerja"),
                ["Skema", "N", "Setup (s)", "Enkripsi (s)", "Evaluasi (s)", "Dekripsi (s)", "Total (s)", "Perulangan"],
                body, "Waktu eksekusi per tahap, rata-rata ± simpangan baku (detik).", "tab:kinerja")

    # Ukuran
    body = []
    for s in SCHEMES:
        for n in ns:
            if (s, n) not in rows:
                continue
            body.append([s, f"{n:,}".replace(",", "."),
                         kb_label(ms(rows, s, n, "bytes_keys")[0]),
                         kb_label(ms(rows, s, n, "bytes_upload")[0]),
                         kb_label(ms(rows, s, n, "bytes_download")[0])])
    write_table(os.path.join(tdir, "tabel_ukuran"),
                ["Skema", "N", "Kunci ke pengolah", "Ciphertext diunggah", "Hasil diunduh"],
                body, "Ukuran data terserialisasi (1 KB = 1.000 byte).", "tab:ukuran")

    # Galat
    for tex_mode in (False,):
        pass
    body, body_tex = [], []
    for s in SCHEMES:
        for n in ns:
            if (s, n) not in rows:
                continue
            vals = [ms(rows, s, n, f"rel_err_{k}")[0] for k, _ in STATS]
            body.append([s, f"{n:,}".replace(",", ".")] + [sci_id(v) for v in vals])
            body_tex.append([s, f"{n:,}".replace(",", ".")] + [sci_id(v, tex=True) for v in vals])
    header = ["Skema", "N"] + [lbl for _, lbl in STATS]
    cap = "Galat relatif rata-rata terhadap NumPy float64."
    write_table(os.path.join(tdir, "tabel_galat"), header, body, cap, "tab:galat")
    # Versi LaTeX memakai notasi ilmiah matematis
    write_table(os.path.join(tdir, "_galat_tex"), header, body_tex, cap, "tab:galat")
    os.replace(os.path.join(tdir, "_galat_tex.tex"), os.path.join(tdir, "tabel_galat.tex"))
    os.remove(os.path.join(tdir, "_galat_tex.md"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="results.csv")
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args()
    for sub in ("figures", "tables"):
        os.makedirs(os.path.join(args.outdir, sub), exist_ok=True)
    rows = load(args.csv)
    fig_total_time(rows, args.outdir)
    fig_stage_time(rows, args.outdir)
    fig_sizes(rows, args.outdir)
    fig_error(rows, args.outdir)
    tables(rows, args.outdir)
    print("Selesai: figures/ dan tables/ dibuat di", os.path.abspath(args.outdir))


if __name__ == "__main__":
    main()
