#!/usr/bin/env python3
"""Capture ChipWhisperer-Lite power traces of the ESP32-C6 AEAD firmware.

The ESP32 runs the firmware in `embedded/idf` (one folder up) built with
-DCW_TRIGGER_GPIO=2. GPIO2 goes high around each enc/dec call and is wired to
the Lite's 20-pin header pin 16 (TIO4). The shunt's module side is on MEASURE.

For each algorithm and mode this script tells the ESP32 (over its own USB
serial port) to loop enc or dec, arms the Lite, captures N triggered traces,
stops the ESP32 and writes:
  results/<algo>_<mode>_<size>.npz   raw traces
  results/summary.csv                one row per trace set

The trace values are relative (the MEASURE input is AC coupled, as far as I
know); do not mix them with the USB-meter energy numbers.
"""
import argparse
import csv
import sys
import time
from pathlib import Path

import numpy as np
import serial  # pyserial
import chipwhisperer as cw

ALGOS = ["ascon", "sipcon64", "tinyjambu", "xoodyak", "giftcofb", "grain",
         "sparkle", "elephant", "isap", "photonbeetle", "romulus"]


def esp_cmd(ser, line, wait=0.3):
    ser.write((line + "\r\n").encode())
    time.sleep(wait)
    return ser.read(ser.in_waiting or 1).decode(errors="replace")


def setup_scope(samples, gain_db, decimate):
    scope = cw.scope()
    scope.default_setup()
    scope.gain.mode = "high"
    scope.gain.db = gain_db
    scope.adc.samples = samples
    scope.adc.decimate = decimate
    scope.adc.offset = 0
    scope.adc.timeout = 5
    scope.trigger.triggers = "tio4"      # header pin 16
    scope.io.tio4 = "high_z"             # the ESP32 drives it
    return scope


def capture_set(scope, n):
    traces = []
    for _ in range(n):
        scope.arm()
        if scope.capture():              # True on timeout
            continue
        traces.append(scope.get_last_trace().astype(np.float32))
    return np.array(traces)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esp-port", required=True, help="ESP32 USB serial port, e.g. /dev/ttyACM0")
    ap.add_argument("--algos", nargs="+", default=ALGOS)
    ap.add_argument("--modes", nargs="+", default=["enc", "dec"])
    ap.add_argument("--size", type=int, default=1500, help="message bytes")
    ap.add_argument("--traces", type=int, default=50)
    ap.add_argument("--run-secs", type=int, default=600, help="ESP32 run length; must outlast the capture (max 3600)")
    ap.add_argument("--samples", type=int, default=24400)
    ap.add_argument("--decimate", type=int, default=1)
    ap.add_argument("--gain-db", type=float, default=15)  # 25 dB clips on elephant
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "results"))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    esp = serial.Serial(args.esp_port, 115200, timeout=0.2)
    scope = setup_scope(args.samples, args.gain_db, args.decimate)
    def stats(algo, mode, tr):
        return dict(algo=algo, mode=mode, size=args.size, n=len(tr),
                    mean=float(tr.mean()), std=float(tr.std()),
                    p2p=float(np.mean(tr.max(1) - tr.min(1))))

    # A set that already has its .npz is kept, not recaptured, so a run that
    # died part-way can be restarted with the same command. summary.csv is
    # rewritten after every set, so a crash still leaves it up to date.
    rows = []
    try:
        for algo in args.algos:
            for mode in args.modes:
                npz = out / f"{algo}_{mode}_{args.size}.npz"
                if npz.exists():
                    rows.append(stats(algo, mode, np.load(npz)["traces"]))
                    print(f"{algo} {mode}: already captured, kept")
                    continue
                # a long timed run; we stop it after capturing
                esp_cmd(esp, f"{algo} {mode} {args.size} {args.run_secs}")
                tr = capture_set(scope, args.traces)
                esp_cmd(esp, "stop")
                if tr.size == 0:
                    print(f"{algo} {mode}: no triggers (check wiring)", file=sys.stderr)
                    continue
                np.savez_compressed(npz, traces=tr)
                rows.append(stats(algo, mode, tr))
                print(rows[-1])
                with open(out / "summary.csv", "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=rows[0].keys())
                    w.writeheader()
                    w.writerows(rows)
    finally:
        esp_cmd(esp, "stop")
        scope.dis()
        esp.close()


if __name__ == "__main__":
    main()
