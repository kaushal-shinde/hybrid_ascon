#!/usr/bin/env python3
"""Per-trace CSV, energy estimate and graphs for one capture folder.

Usage: python3 -I bench/analyze.py <results_dir> <graphs_dir> [size_bytes] [reference_results_dir]

Writes into <results_dir>:
  per_trace_stats.csv   one row per trace: algo, mode, trace, mean, std, min, max, p2p, rms
  energy_estimate.csv   per algorithm and mode, from the traces and the cycle counts
and the graphs into <graphs_dir>. Raw samples stay in the .npz files.

Energy figures are estimates computed from the shape of the trace (the MEASURE
input is AC coupled), not measured energy.
"""
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RES = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
REF = Path(sys.argv[4]).resolve() if len(sys.argv) > 4 else None
OUT.mkdir(exist_ok=True)

ALGOS = ["ascon", "sipcon64", "tinyjambu", "xoodyak", "giftcofb", "grain",
         "sparkle", "elephant", "isap", "photonbeetle", "romulus"]
G = 10 ** (15.168 / 20)        # gain read back from the scope after gain.db = 15
R_SHUNT, V_SUP, F_CLK, SKIP = 1.0, 3.3, 160e6, 50

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
BLUE, ORANGE = "#2a78d6", "#eb6834"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": GRID, "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False,
})


def savefig(fig, name):
    fig.savefig(OUT / name, dpi=160, bbox_inches="tight")
    plt.close(fig)


# ---- per-trace CSV and per-set stats ------------------------------------------
cyc = {r["algorithm"]: r for r in csv.DictReader(open(ROOT.parent / "embedded" / "results" / "cycles_esp32c6.csv"))}
mem = {r["algo"]: r for r in csv.DictReader(open(ROOT / "results" / "memory_esp32c6.csv"))}
stat, prms, mean_tr, n_tr = {}, {}, {}, {}
with open(RES / "per_trace_stats.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["algo", "mode", "size_B", "trace", "mean", "std", "min", "max", "p2p", "rms"])
    for a in ALGOS:
        for mode in ("enc", "dec"):
            p = RES / f"{a}_{mode}_{SIZE}.npz"
            if not p.exists():
                continue
            raw = np.load(p)["traces"]            # float32, loaded once
            n = len(raw)
            acc_mean, acc_p = np.zeros(3000 - SKIP), 0.0
            for i0 in range(0, n, 1000):         # chunks keep memory small
                tr = raw[i0:i0 + 1000].astype(np.float64)
                m, s_ = tr.mean(1), tr.std(1)
                lo, hi = tr.min(1), tr.max(1)
                rms = np.sqrt((tr ** 2).mean(1))
                for j in range(len(tr)):
                    w.writerow([a, mode, SIZE, i0 + j, f"{m[j]:.6g}", f"{s_[j]:.6g}", f"{lo[j]:.6g}",
                                f"{hi[j]:.6g}", f"{hi[j]-lo[j]:.6g}", f"{rms[j]:.6g}"])
                acc_mean += tr[:, SKIP:3000].sum(0)
                p_w = (1.0 / G * tr[:, SKIP:]) / R_SHUNT * V_SUP
                acc_p += np.sqrt((p_w ** 2).mean(1)).sum()
            # std over all samples of the set = sqrt(mean of per-trace (var + mean^2) - set mean^2)
            sums = raw.sum(dtype=np.float64); sq = np.square(raw, dtype=np.float32).sum(dtype=np.float64)
            cnt = raw.size
            stat[(a, mode)] = float(np.sqrt(sq / cnt - (sums / cnt) ** 2))
            n_tr[(a, mode)] = n
            mean_tr[(a, mode)] = acc_mean / n
            prms[(a, mode)] = acc_p / n
            del raw
print("wrote", RES / "per_trace_stats.csv")

# ---- energy estimate csv ---------------------------------------------------------
rows = []
for a in ALGOS:
    for mode in ("enc", "dec"):
        if (a, mode) not in prms:
            continue
        cpb = float(cyc[a][f"{mode}_cyc_per_byte"])
        t = cpb * SIZE / F_CLK
        e_nj = t * prms[(a, mode)] * 1e9
        rom, ram = int(mem[a]["ROM"]), int(mem[a]["RAM"])
        rows.append(dict(algo=a, mode=mode, size_B=SIZE, traces=n_tr[(a, mode)], cpb=cpb,
                         t_exec_ms=t * 1e3, P_rms_uW=prms[(a, mode)] * 1e6, E_nJ=e_nj,
                         ROM=rom, RAM=ram, E_RANK=(1e9 / cpb) / ((rom + 2 * ram) * e_nj)))
with open(RES / "energy_estimate.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
en = {(r["algo"], r["mode"]): r for r in rows}
have = [a for a in ALGOS if (a, "enc") in stat and (a, "dec") in stat]

# 1. spread per algorithm, enc vs dec
fig, ax = plt.subplots(figsize=(9, 4.6))
x = np.arange(len(have)); w_ = 0.38
for i, (mode, col) in enumerate((("enc", BLUE), ("dec", ORANGE))):
    ax.bar(x + (i - 0.5) * (w_ + 0.04), [stat[(a, mode)] * 1e3 for a in have], w_,
           color=col, label=mode, zorder=3)
ax.set_xticks(x, have, rotation=30, ha="right")
ax.set_ylabel("std of samples (x10$^{-3}$, ADC units)")
ax.set_title(f"Trace spread per algorithm, {SIZE} B messages, {n_tr[(have[0],'enc')]} traces each", loc="left", color=INK)
ax.legend(ncol=2, loc="upper right")
savefig(fig, "1_std_per_algorithm.png")

# 2. against the earlier, smaller capture
if REF and (REF / "summary.csv").exists():
    ref = {(r["algo"], r["mode"]): r for r in csv.DictReader(open(REF / "summary.csv"))}
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for i, a in enumerate(have):
        if (a, "enc") not in ref:
            continue
        v1, v2 = float(ref[(a, "enc")]["std"]) * 1e3, stat[(a, "enc")] * 1e3
        ax.plot([i, i], [v1, v2], color=GRID, lw=2, zorder=2)
        ax.scatter(i, v1, s=46, color=BLUE, zorder=3, label="earlier capture (50 traces)" if i == 0 else None)
        ax.scatter(i, v2, s=46, color=ORANGE, zorder=3, label=f"this capture ({n_tr[(a,'enc')]} traces)" if i == 0 else None)
    ax.set_xticks(range(len(have)), have, rotation=30, ha="right")
    ax.set_ylabel("std of samples (x10$^{-3}$, ADC units)"); ax.set_ylim(bottom=0)
    ax.set_title(f"Same algorithm, two captures (enc, {SIZE} B)", loc="left", color=INK)
    ax.legend(loc="upper right")
    savefig(fig, "2_capture_comparison.png")

# 3. mean trace, quiet vs noisy algorithm
fig, ax = plt.subplots(figsize=(9, 4.4))
for a, col in (("ascon", BLUE), ("tinyjambu", ORANGE)):
    if (a, "enc") in mean_tr:
        ax.plot(np.arange(SKIP, 3000), mean_tr[(a, "enc")], color=col, lw=1,
                label=f"{a} (mean of {n_tr[(a,'enc')]} traces)")
ax.set_xlabel("sample index after the trigger (first 50 samples, the trigger-edge spike, not shown)")
ax.set_ylabel("mean ADC value")
ax.set_title("Mean trace after the trigger edge", loc="left", color=INK)
ax.legend(loc="lower right")
savefig(fig, "3_mean_trace.png")


def hbar(ax, vals, title, xlabel):
    order = sorted(vals, key=vals.get)
    ax.barh(order, [vals[k] for k in order], color=BLUE, height=0.62, zorder=3)
    ax.invert_yaxis(); ax.set_xlabel(xlabel); ax.set_title(title, loc="left", color=INK)
    ax.grid(axis="y", visible=False)


# 4. ROM and RAM
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.8))
hbar(a1, {a: int(mem[a]["ROM"]) for a in ALGOS}, "ROM = .text + .rodata", "bytes")
hbar(a2, {a: int(mem[a]["RAM"]) for a in ALGOS}, "RAM = .data + .bss + stack", "bytes")
fig.suptitle("Memory footprint per algorithm, ESP32-C6 build", x=0.01, ha="left", color=INK)
fig.tight_layout()
savefig(fig, "4_rom_ram.png")

# 5. energy estimate, enc and dec, log scale
fig, ax = plt.subplots(figsize=(9, 5))
v = {a: float(en[(a, "enc")]["E_nJ"]) / 1e3 for a in have}
order = sorted(v, key=v.get)
ax.scatter([v[a] for a in order], order, s=60, color=BLUE, zorder=3, label="enc")
ax.scatter([float(en[(a, "dec")]["E_nJ"]) / 1e3 for a in order], order, s=60, color=ORANGE,
           marker="D", zorder=3, label="dec")
ax.hlines(order, 0.1, [max(v[a], float(en[(a, "dec")]["E_nJ"]) / 1e3) for a in order], color=GRID, lw=2, zorder=2)
ax.set_xscale("log"); ax.invert_yaxis()
ax.set_xlabel(f"estimated energy per {SIZE} B message (uJ), log scale")
ax.set_title("Energy estimate (computed from the traces and cycle counts, not measured)", loc="left", color=INK)
ax.grid(axis="y", visible=False); ax.legend(loc="upper right")
savefig(fig, "5_energy_estimate.png")

# 6. E-RANK (higher is better)
fig, ax = plt.subplots(figsize=(9, 5))
v = {a: float(en[(a, "enc")]["E_RANK"]) for a in have}
order = sorted(v, key=v.get, reverse=True)
ax.scatter([v[a] for a in order], order, s=60, color=BLUE, zorder=3, label="enc")
ax.scatter([float(en[(a, "dec")]["E_RANK"]) for a in order], order, s=60, color=ORANGE,
           marker="D", zorder=3, label="dec")
ax.hlines(order, min(v.values()) / 3, [max(v[a], float(en[(a, "dec")]["E_RANK"])) for a in order], color=GRID, lw=2, zorder=2)
ax.set_xscale("log"); ax.invert_yaxis()
ax.set_xlabel("E-RANK = (1e9/cpb) / ((ROM + 2 RAM) x E), higher is better, log scale")
ax.set_title(f"E-RANK from the estimated energy ({SIZE} B)", loc="left", color=INK)
ax.grid(axis="y", visible=False); ax.legend(loc="lower right")
savefig(fig, "6_e_rank.png")
print("wrote", sorted(p.name for p in OUT.glob("*.png")), "and", RES / "energy_estimate.csv")
