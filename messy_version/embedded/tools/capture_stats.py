#!/usr/bin/env python3
"""Collect cycles/byte for all 11 algorithms from the board's `stats` command.

Run with the ESP-IDF Python (it ships pyserial):
    ~/.espressif/tools/python/v6.1/venv/bin/python capture_stats.py [/dev/ttyACM0]

Writes ../results/cycles_esp32c6.log (the board's raw output, untouched) and
../results/cycles_esp32c6.csv (parsed from that log, not retyped). Every number
is a cycle count read from the C6's own counter, best of 8 calls on the
4096-byte text at a fixed 160 MHz.
"""
import csv, os, re, sys, time
import serial

port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "results")
ALGS = "ascon sipcon64 tinyjambu xoodyak giftcofb grain sparkle elephant isap photonbeetle romulus".split()

s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 0.2
s.dtr = s.rts = False          # opening the port must not reset the chip
s.open()

def read_until(token, limit):
    end, out = time.time() + limit, ""
    while time.time() < end:
        out += s.read(4096).decode(errors="replace")
        if token in out:
            break
    return out

read_until("type help", 3)
raw = []
for a in ALGS:
    s.write(("stats %s\r" % a).encode())
    out = read_until("STATS", 120).replace("\r", "")
    raw += [l.lstrip("> ") for l in out.split("\n") if "STATS" in l or "ERROR" in l]
    time.sleep(0.3)
s.close()

with open(os.path.join(res, "cycles_esp32c6.log"), "w") as f:
    f.write("\n".join(raw) + "\n")

pat = re.compile(r"STATS (\S+)\s+best of (\d+), (\d+) B: enc (\d+) cycles = ([\d.]+) cyc/B\s+dec (\d+) cycles = ([\d.]+) cyc/B")
rows = [pat.match(l).groups() for l in raw if pat.match(l)]
with open(os.path.join(res, "cycles_esp32c6.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["algorithm", "best_of", "bytes", "enc_cycles", "enc_cyc_per_byte", "dec_cycles", "dec_cyc_per_byte"])
    w.writerows(rows)
print(f"{len(rows)}/{len(ALGS)} algorithms captured -> results/cycles_esp32c6.csv")
