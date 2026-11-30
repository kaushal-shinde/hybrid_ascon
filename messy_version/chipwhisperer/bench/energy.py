#!/usr/bin/env python3
"""Energy ESTIMATE following Khan et al. (arXiv 2508.07840), eqs. 3-8, plus E-RANK (eq. 10).

    V     = Vref / G * V_hat            (V_hat: ADC sample normalised to +-0.5)
    I     = V / R_shunt
    P     = I * V_sup
    P_rms = sqrt(mean(P^2)) over one trace
    T     = cycles / f_clk
    E     = T * P_rms
    E-RANK = (1e9 / cpb) / ((ROM + 2*RAM) * E)

This is an estimate computed from the shape of the trace, not a measured energy:
the MEASURE input appears to be AC-coupled, so P_rms reflects how much the supply
fluctuates, not how much current is drawn. Differences from the paper:
  - G is 10^(dB/20) (the paper used "5 dB" as a factor of 5);
  - R_shunt = 1 ohm, V_sup = 3.3 V, f_clk = 160 MHz (ESP32-C6);
  - the ADC sees the supply on the module side of the shunt, not the voltage across it;
  - the trace is the first ~0.8 ms of each call, not the whole call;
  - cycles = cycles/byte (4096 B, best of 8, embedded/results/cycles_esp32c6.csv) x message size.
Both variants are written: all samples (as the paper), and without the first
SKIP samples, which hold a trigger-edge spike.

Usage: python3 -I bench/energy.py
"""
import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
VREF, GAIN_DB = 1.0, 15.168          # gain read back from the scope after gain.db = 15
G = 10 ** (GAIN_DB / 20)
R_SHUNT, V_SUP, F_CLK = 1.0, 3.3, 160e6
SIZE, SKIP = 1000, 50

cyc = {r["algorithm"]: r for r in csv.DictReader(open(ROOT.parent / "embedded" / "results" / "cycles_esp32c6.csv"))}
mem = {r["algo"]: r for r in csv.DictReader(open(ROOT / "results" / "memory_esp32c6.csv"))}
ALGOS = list(mem)


def p_rms(tr):
    p = (VREF / G * tr) / R_SHUNT * V_SUP
    return np.sqrt((p ** 2).mean(axis=1)).mean()


rows = []
for a in ALGOS:
    for mode in ("enc", "dec"):
        tr = np.load(ROOT / "results_1000B" / f"{a}_{mode}_{SIZE}.npz")["traces"]
        cpb = float(cyc[a][f"{mode}_cyc_per_byte"])
        t_exec = cpb * SIZE / F_CLK
        row = dict(algo=a, mode=mode, cpb=cpb, t_exec_ms=t_exec * 1e3)
        for tag, sl in (("all", slice(None)), ("skip", slice(SKIP, None))):
            pr = p_rms(tr[:, sl])
            e_nj = t_exec * pr * 1e9
            row[f"P_rms_uW_{tag}"] = pr * 1e6
            row[f"E_nJ_{tag}"] = e_nj
            rom, ram = int(mem[a]["ROM"]), int(mem[a]["RAM"])
            row[f"E_RANK_{tag}"] = (1e9 / cpb) / ((rom + 2 * ram) * e_nj)
        rows.append(row)

out = ROOT / "results" / "energy_paper_method.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print(f"G={G:.3f} (gain {GAIN_DB} dB), shunt {R_SHUNT} ohm, Vsup {V_SUP} V, {F_CLK/1e6:.0f} MHz, message {SIZE} B")
print(f"{'algo':13s}{'mode':>5s}{'cpb':>9s}{'T ms':>9s}{'Prms uW(all)':>14s}{'E nJ(all)':>11s}{'Prms uW(skip)':>15s}{'E nJ(skip)':>12s}")
for r in rows:
    print(f"{r['algo']:13s}{r['mode']:>5s}{r['cpb']:9.1f}{r['t_exec_ms']:9.3f}{r['P_rms_uW_all']:14.1f}{r['E_nJ_all']:11.0f}{r['P_rms_uW_skip']:15.1f}{r['E_nJ_skip']:12.0f}")
print("wrote", out)
