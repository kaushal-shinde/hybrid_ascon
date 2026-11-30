# CW505 electromagnetic dataset experiment

Separate EM readings from the JP3-shunt/CW501 power experiment in
`../dataset-generation`. No physical EM capture has been performed by creating
this folder. Never change the measurement path while the existing capture is
running. Stop or finish that capture, power off and disconnect USB before rewiring.

## Files and dependencies

- `host/capture_em.py`: EM-only entry point, fixed-key initialization captures.
- `config/setup.json`: reference settings, not automatically loaded.
- `runs/`: EM data only; use a new subdirectory for each gain/position configuration.
- Reuses `../dataset-generation/.venv`, C references, verified bitstreams and
  collector. It does not copy or alter those files. No bitstream rebuild is
  required just to change from shunt sensing to EM sensing.

## Circuit and component functions

| From | To | Function |
| --- | --- | --- |
| CW505 SMA | CW502 INPUT | Passive magnetic-field sensing loop output |
| CW502 OUTPUT | CW-Lite MEASURE SMA | Amplified analog signal |
| CW503 appropriate 3.3 V output | CW502 power, matching polarity | Amplifier supply; never use +/-8 V |
| Nexys JA1 | CW-Lite TIO4, header pin 16 | Initialization trigger |
| Nexys JA2 | CW-Lite HS1, header pin 4 | 10 MHz reference clock |
| Nexys J12 GND | CW-Lite GND, header pin 2 | Shared digital reference |
| Nexys J6 PROG/UART | PC USB | Programming and UART commands |
| CW-Lite USB | PC USB | Capture control and trace transfer |
| Regulated 5 V supply | Nexys J13 | Board power |
| CW505 sensing loop | Above Artix-7 package, no electrical contact | Local magnetic pickup |

Disconnect CW501 from the analog path. The CW505 itself is passive; only CW502
requires power (3.0–3.6 V). For EM-only operation, remove the resistor bank with
all power disconnected and restore JP3's original WALL jumper position. Do not
leave JP3 open. Leave CW-Lite HS2, power outputs and GLITCH SMA unconnected.
Use header pin-1 markings to determine orientation.

```text
FPGA magnetic field -> CW505 -> CW502 IN -> CW502 OUT -> CW-Lite MEASURE
CW503 3.3 V --------------------> CW502 power
Nexys JA1 ----------------------> TIO4 trigger
Nexys JA2 ----------------------> HS1 reference
Nexys GND ----------------------> GND
```

## Placement and settings

Secure the loop near the package with a nonconductive holder. Scan position,
height and angle using separate pilots; keep away from trigger/clock cables and
regulator inductors initially. Record a repeatable location and orientation.
A large clock signal does not establish cryptographic leakage. Inspect signal
range, clipping and differences between active initialization and idle before
long collection. Keep position fixed throughout a dataset.

Clock: 10 MHz target, synchronous nominal 40 MS/s ADC, 6,000 samples (150 us).
Start CW-Lite gain at 0 dB; CW502 contributes nominal 20 dB. These are separate
stages. No automatic gain/position changes occur mid-run. Plaintext and AD are
4 bytes each. The key is fixed per algorithm; nonce, plaintext and AD vary.
The small default is 10 traces. Full per-algorithm target is 100,000 fixed-key
traces, only when explicitly launched with that count.

## Program and capture

First program the selected verified bitstream using
`../dataset-generation/fpga/program.tcl` in Vivado. The wrapper does not program
hardware automatically. Both boards and the amplifier must be powered for capture.
Run these commands from the repository root:

```bash
dataset-generation/.venv/bin/python em-dataset-generation/host/capture_em.py \
  --algorithm ascon --traces 10 --gain-db 0 \
  --position 'REPLACE: package location, height, loop angle and holder reference' \
  --out em-dataset-generation/runs/ascon-position-01

python3 dataset-generation/host/preview_dataset.py \
  em-dataset-generation/runs/ascon-position-01/ascon/enc \
  em-dataset-generation/runs/ascon-position-01/trace-preview.png
```

If CW502 is unavailable, `--amplifier none` describes CW505 directly connected
to MEASURE. Sensitivity may be insufficient; do not describe that as the amplified
setup. Gain selection still needs a physical pilot.

## Data and export

Committed NPZ chunks retain samples and paired metadata, verification flags,
bitstream provenance, timing and acquisition configuration. `em-setup.json`
records EM-specific amplifier and position details; the same details enter the
collector manifest notes. `measurement=cw505-em` distinguishes these records.
The shared collector's shunt resistance field is inapplicable to this setup;
`probe_gain=1` is a placeholder, not an EM calibration. Signal values are normalized
ADC units, not amperes, watts, calibrated volts or field strength.

Export after collection completes:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/export_grouped_hdf5.py \
  em-dataset-generation/runs/ascon-position-01/ascon/enc \
  em-dataset-generation/runs/ascon-position-01/ascon_em_fixed.h5
```

The export uses website-style fixed/random-key groups and structured metadata.
No legacy Zenodo intermediate-value labels are fabricated. This is a separate
EM experiment with different transfer characteristics, not a reproduction of
the website's power measurement. Do not combine its rows with shunt traces.

Manufacturer references:
- https://chipwhisperer.readthedocs.io/en/latest/Tools/CW505%20Planar%20H-Field%20Probe.html
- https://chipwhisperer.readthedocs.io/en/latest/Tools/CW502%20Low%20Noise%20Amplifier.html
