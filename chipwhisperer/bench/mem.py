#!/usr/bin/env python3
"""ROM / RAM per algorithm for the ESP32-C6 build, following Khan et al. (arXiv 2508.07840):

    ROM = .text + .rodata          (from the linker map)
    RAM = .data + .bss + .su       (.su = compiler stack-usage files, -fstack-usage)

Build first with:  idf.py -B <dir> -DCMAKE_C_FLAGS="-fstack-usage" build
Then:  python3 -I bench/mem.py <dir> [out.csv]

Sizes are what the linker kept for each algorithm's library (libalg_<name>.a),
which includes the shared wrapper. The .su figure is the SUM of the per-function
frames, as in the paper; it is not the real peak stack depth and overstates it.
"""
import csv
import re
import sys
from pathlib import Path

ALGOS = ["ascon", "sipcon64", "tinyjambu", "xoodyak", "giftcofb", "grain",
         "sparkle", "elephant", "isap", "photonbeetle", "romulus"]

build = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "results" / "memory_esp32c6.csv"

# --- linker map: input sections kept in the final image, per library ---------
text = (build / "aead_meter.map").read_text(errors="replace").splitlines()
start = next(i for i, l in enumerate(text) if l.startswith("Linker script and memory map"))
sec = re.compile(r"^\s+(\.\S+)\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+(\S+)")
sec_name_only = re.compile(r"^\s(\.\S+)\s*$")
sec_cont = re.compile(r"^\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+(\S+)")
sizes = {a: dict(text=0, rodata=0, data=0, bss=0) for a in ALGOS}


def add(name, size, obj):
    m = re.search(r"libalg_(\w+)\.a\(", obj)
    if not m or m.group(1) not in sizes:
        return
    a = m.group(1)
    for key, prefixes in (("text", (".text",)),
                          ("rodata", (".rodata", ".srodata")),
                          ("data", (".data", ".sdata")),
                          ("bss", (".bss", ".sbss"))):
        if name.startswith(prefixes):
            sizes[a][key] += size
            return


pending = None
for line in text[start:]:
    m = sec.match(line)
    if m:
        add(m.group(1), int(m.group(3), 16), m.group(4))
        pending = None
        continue
    m = sec_name_only.match(line)
    if m:
        pending = m.group(1)
        continue
    m = sec_cont.match(line)
    if m and pending:
        add(pending, int(m.group(2), 16), m.group(3))
        pending = None

# --- stack usage: unique (file:line:function) entries per library -------------
su_sum, su_max = {}, {}
for a in ALGOS:
    seen = {}
    for f in (build / "esp-idf" / f"alg_{a}").rglob("*.su"):
        for l in f.read_text(errors="replace").splitlines():
            p = l.split("\t")
            if len(p) >= 2 and p[1].isdigit():
                seen[p[0]] = int(p[1])
    su_sum[a] = sum(seen.values())
    su_max[a] = max(seen.values(), default=0)

rows = []
for a in ALGOS:
    s = sizes[a]
    rows.append(dict(algo=a, text=s["text"], rodata=s["rodata"], data=s["data"], bss=s["bss"],
                     su_sum=su_sum[a], su_max=su_max[a],
                     ROM=s["text"] + s["rodata"],
                     RAM=s["data"] + s["bss"] + su_sum[a]))
out.parent.mkdir(exist_ok=True)
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print(f"{'algo':13s}{'ROM':>8s}{'RAM':>8s}{'.text':>8s}{'.rodata':>9s}{'.data':>7s}{'.bss':>6s}{'su_sum':>8s}{'su_max':>8s}")
for r in rows:
    print(f"{r['algo']:13s}{r['ROM']:8d}{r['RAM']:8d}{r['text']:8d}{r['rodata']:9d}{r['data']:7d}{r['bss']:6d}{r['su_sum']:8d}{r['su_max']:8d}")
print("wrote", out)
