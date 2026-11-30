#!/usr/bin/env python3
"""Plot the ChipWhisperer captures. Reads results/ and results_1000B/, writes graphs/.

Values are relative scope readings (AC-coupled MEASURE input, uncalibrated), not
energy or power. Run with the system python: python3 -I bench/plot.py
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "graphs"
OUT.mkdir(exist_ok=True)

# reference palette, light mode: surface, text, categorical slots 1-2, grid
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
BLUE, ORANGE = "#2a78d6", "#eb6834"
ALGOS = ["ascon", "sipcon64", "tinyjambu", "xoodyak", "giftcofb", "grain",
         "sparkle", "elephant", "isap", "photonbeetle", "romulus"]

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": GRID, "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False,
})


def load(path):
    return {(r["algo"], r["mode"]): r for r in csv.DictReader(open(path))}


s2 = load(ROOT / "results_1000B" / "summary.csv")  # 1000 B, 1000 traces
s1 = load(ROOT / "results" / "summary.csv")        # 1500 B, 50 traces


def savefig(fig, name):
    fig.savefig(OUT / name, dpi=160, bbox_inches="tight")
    plt.close(fig)


# 1. spread of the trace samples per algorithm, enc vs dec (1000 B, 1000 traces)
fig, ax = plt.subplots(figsize=(9, 4.6))
x = np.arange(len(ALGOS))
w = 0.38
for i, (mode, col) in enumerate((("enc", BLUE), ("dec", ORANGE))):
    v = [float(s2[(a, mode)]["std"]) * 1e3 for a in ALGOS]
    ax.bar(x + (i - 0.5) * (w + 0.04), v, w, color=col, label=mode, zorder=3)
ax.set_xticks(x, ALGOS, rotation=30, ha="right")
ax.set_ylabel("std of samples (x10$^{-3}$, ADC units)")
ax.set_title("Trace spread per algorithm, 1000 B messages, 1000 traces each", loc="left", color=INK)
ax.legend(ncol=2, loc="upper right")
savefig(fig, "1_std_per_algorithm.png")

# 2. the same algorithms in the two sessions: does the value hold still?
fig, ax = plt.subplots(figsize=(9, 4.6))
for i, a in enumerate(ALGOS):
    v1 = float(s1[(a, "enc")]["std"]) * 1e3
    v2 = float(s2[(a, "enc")]["std"]) * 1e3
    ax.plot([i, i], [v1, v2], color=GRID, lw=2, zorder=2)
    ax.scatter(i, v1, s=46, color=BLUE, zorder=3, label="session 1: 1500 B, 50 traces" if i == 0 else None)
    ax.scatter(i, v2, s=46, color=ORANGE, zorder=3, label="session 2: 1000 B, 1000 traces" if i == 0 else None)
ax.set_xticks(range(len(ALGOS)), ALGOS, rotation=30, ha="right")
ax.set_ylabel("std of samples (x10$^{-3}$, ADC units)")
ax.set_ylim(bottom=0)
ax.set_title("Same algorithm, two sessions (enc): the spread is not stable", loc="left", color=INK)
ax.legend(loc="upper right")
savefig(fig, "2_session_comparison.png")

# 3. trigger-aligned mean trace, a quiet vs a noisy algorithm (enc, 1000 B)
fig, ax = plt.subplots(figsize=(9, 4.4))
n, skip = 3000, 50   # the first samples hold a large trigger-edge spike (~0.1)
for a, col in (("ascon", BLUE), ("tinyjambu", ORANGE)):
    t = np.load(ROOT / "results_1000B" / f"{a}_enc_1000.npz")["traces"][:, skip:n]
    ax.plot(np.arange(skip, n), t.mean(0), color=col, lw=1, label=f"{a} (mean of {len(t)} traces)")
ax.set_xlabel("sample index after the trigger (first 50 samples, the trigger-edge spike, not shown)")
ax.set_ylabel("mean ADC value")
ax.set_title("Mean trace after the trigger edge", loc="left", color=INK)
ax.legend(loc="lower right")
savefig(fig, "3_mean_trace.png")

# --- paper-method figures (bench/mem.py, bench/energy.py) -------------------------
mem = {r["algo"]: r for r in csv.DictReader(open(ROOT / "results" / "memory_esp32c6.csv"))}
en = {(r["algo"], r["mode"]): r for r in csv.DictReader(open(ROOT / "results" / "energy_paper_method.csv"))}


def hbar(ax, vals, title, xlabel):
    order = sorted(vals, key=vals.get)
    ax.barh(order, [vals[k] for k in order], color=BLUE, height=0.62, zorder=3)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", color=INK)
    ax.grid(axis="y", visible=False)


# 4. ROM and RAM per algorithm (ESP32-C6 build)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.8))
hbar(a1, {a: int(mem[a]["ROM"]) for a in ALGOS}, "ROM = .text + .rodata", "bytes")
hbar(a2, {a: int(mem[a]["RAM"]) for a in ALGOS}, "RAM = .data + .bss + stack (sum of .su)", "bytes")
fig.suptitle("Memory footprint per algorithm, ESP32-C6 build (paper's method)", x=0.01, ha="left", color=INK)
fig.tight_layout()
savefig(fig, "4_rom_ram.png")

# 5. energy ESTIMATE per 1000 B message, log scale
fig, ax = plt.subplots(figsize=(9, 4.8))
v = {a: float(en[(a, "enc")]["E_nJ_all"]) / 1e3 for a in ALGOS}
order = sorted(v, key=v.get)
ax.scatter([v[a] for a in order], order, s=60, color=BLUE, zorder=3)
ax.hlines(order, 0.1, [v[a] for a in order], color=GRID, lw=2, zorder=2)
ax.set_xscale("log"); ax.set_xlim(0.5, 600); ax.invert_yaxis()
ax.set_xlabel("estimated energy per 1000 B encrypt (uJ), log scale")
ax.set_title("Energy ESTIMATE, paper method (not a measured energy)", loc="left", color=INK)
ax.grid(axis="y", visible=False)
ax.text(0.99, 0.96, "P_rms is about 1.6-1.8 mW for every algorithm,\nso this ranking is the cycle-count ranking",
        transform=ax.transAxes, ha="right", va="top", color=INK2, fontsize=9)
savefig(fig, "5_energy_estimate.png")

# 6. E-RANK (higher is better), log scale
fig, ax = plt.subplots(figsize=(9, 4.8))
v = {a: float(en[(a, "enc")]["E_RANK_all"]) for a in ALGOS}
order = sorted(v, key=v.get, reverse=True)
ax.scatter([v[a] for a in order], order, s=60, color=BLUE, zorder=3)
ax.hlines(order, min(v.values()) / 3, [v[a] for a in order], color=GRID, lw=2, zorder=2)
ax.set_xscale("log"); ax.invert_yaxis()
ax.set_xlabel("E-RANK = (1e9/cpb) / ((ROM + 2 RAM) x E), higher is better, log scale")
ax.set_title("E-RANK from the estimated energy (encrypt, 1000 B)", loc="left", color=INK)
ax.grid(axis="y", visible=False)
savefig(fig, "6_e_rank.png")

print("wrote", sorted(p.name for p in OUT.glob("*.png")))
