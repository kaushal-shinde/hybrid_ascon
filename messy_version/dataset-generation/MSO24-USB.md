# Tektronix MSO24 over USB

This is the current acquisition setup. The default collector uses an MSO24
with USB VISA control, while the FPGA runs on the Nexys A7-100T. CW-Lite remains
available using `--backend cw-lite`; it is not needed for MSO24 captures.

## Connections

Keep the JP3 shunt, external 5 V supply, CW501 and CW503 wiring described in
the main README. For this backend:

| From | To |
| --- | --- |
| CW501 analog output | MSO24 CH1 via suitable SMA-to-BNC connection |
| Nexys JA1/C17 initialization trigger | MSO24 CH2 via a suitable voltage probe |
| CH2 probe ground | Nexys J12/GND |
| MSO24 USB **device** port | PC USB port, using the USB-C-to-A data cable |
| Nexys J6 PROG/UART USB | PC, separately |
| CW503 supply | CW501 power connector, unchanged |

The scope's USB host ports are for peripherals; use its device port for PC
control. Probe ground connects to board ground, never either 5 V shunt terminal.
Set the CH2 probe attenuation in the scope to match the physical probe (for
example 10x). Check CH1 termination and CW501 loading against the probe manual;
the script records the input termination and probe factors but does not change
them. Adjust CW501 null before acquisition.

JA2 -> CW-Lite HS1 is unnecessary for the MSO24's internal sampling. The FPGA
can continue exporting JA2 without connecting it to the scope. The MSO24 samples
with its own timebase; it is not phase-locked to the FPGA by this driver.

## Acquisition profile

- Encryption only by default; 200,000 accepted records per algorithm.
- First 100,000 use varying keys; last 100,000 use one fixed key.
- Plaintext and AD: 4 bytes each. Algorithm-native nonce/tag sizes are retained.
- Requested sample rate: **500,000,000 samples/s**.
- Requested record length: **6,000 samples**, approximately **12 us**.
- CH1 is the recorded leakage channel, DC coupling, Sample acquisition mode.
- CH2 rising edge at **1.65 V** (probe-tip units) is the hardware trigger.
- Trigger position is zero; no averaging, force trigger or automatic trigger.
- Data is transferred as signed 8-bit binary, without transfer resampling.
- Requested CH1 scale: **20 mV/div**, offset 0 V; this is a pilot starting value.

The driver verifies the actual sample rate and record length. It refuses
silently coerced settings. If your scope does not accept exactly 500 MS/s or
6,000 points, select supported values explicitly and document that departure
from the website. It does not interpolate data to pretend the settings match.

`--window prefix` is the MSO24 default: record the start of initialization.
Grain's 514-cycle initialization takes 51.4 us at 10 MHz, so 12 us cannot cover
all of it. Other cores have their own durations in `VALIDATION.md`. For a full
Grain initialization, for example, request at least 26,500 points at 500 MS/s
(including the collector's 16-cycle margin), using a record length accepted
by your instrument, and pass `--window full`. That changes the website's
6,000-point profile. A first-round/initialization-prefix study should retain
an explicitly documented prefix window.

After initialization, the FPGA pauses payload handshakes for 65,536 target
cycles. The collector rejects record durations extending beyond this protected
interval. Later AD/message processing resumes so the complete cryptographic
output can be verified. Each accepted record includes initialization duration.

## Software installation and USB discovery

Commands are from the repository root, on the computer physically connected
to the instrument:

```bash
python3 -m venv dataset-generation/.venv
dataset-generation/.venv/bin/python -m pip install -r dataset-generation/requirements.txt

dataset-generation/.venv/bin/python dataset-generation/host/tek_mso24.py --list
dataset-generation/.venv/bin/python dataset-generation/host/tek_mso24.py
```

The last command reads `*IDN?` only and should identify `TEKTRONIX,MSO24,...`.
`--list` shows VISA resource strings. The collector automatically selects a
single Tektronix USB instrument; if several are present, pass its exact string:

```text
--visa-resource 'USB0::0x0699::PRODUCT_ID::SERIAL::INSTR'
```

That string is a template, not a discovered address. PyVISA uses the `@py`
backend with PyUSB/libusb. On Linux, ensure libusb is available and the user
has access to the USBTMC device through the normal instrument USB permissions.
If enumeration/access fails, fix the USB backend, cable/device-port selection,
or permissions before capturing. Do not launch a large run to diagnose USB.

This development session has not established a live USB connection to your
scope. Protocol tests use a simulated VISA instrument; passing them is not
physical instrument validation.

## FPGA build and first pilot

The initialization-v2 bitstream is required, together with its completed-build
manifest and digest. Generated Verilog alone is insufficient. Follow the main
README to build/program the desired algorithm. No completed bitstream or
successful hardware programming is claimed by the driver tests.

Then identify the Nexys UART port (`python -m serial.tools.list_ports -v`) and
run a small pilot, replacing the example port:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py \
  --backend tek-mso24 --algorithm ascon --port /dev/ttyUSB1 \
  --traces 20 --message-bytes 4 --ad-bytes 4 \
  --samples 6000 --sample-rate 500000000 --window prefix \
  --volts-per-div 0.02 --trigger-level 1.65 \
  --out dataset-generation/runs/mso24-pilot-01 \
  --notes 'Record enabled bandwidth, shunt value, CW501 null/setup and probe attenuation'
```

The collector changes acquisition/trigger/CH1 scale settings but does not issue
`*RST`, preserving probe configuration. It waits for **READY** before sending
FPGA RUN, then waits for the single acquisition to stop. It checks SCPI errors,
preamble/grid, transfer length and clipping before accepting a waveform.
Premature triggers, timeouts and inconsistent outputs stop the run.

If clipping occurs, increase `--volts-per-div` or adjust the CW501 null. If the
signal is too small, use an appropriate smaller supported scale. Use a new
output directory for changed acquisition settings. Inspect actual traces and
trigger alignment before a large run; 100 ns setup pulses must trigger reliably.
The pilot must also establish whether the JP3 upstream-regulator measurement
has enough useful leakage for your analysis.

A matched-size full collection for one programmed algorithm:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py \
  --backend tek-mso24 --algorithm ascon --port /dev/ttyUSB1 \
  --traces 200000 --out dataset-generation/runs/mso24-campaign-01 \
  --sample-rate 500000000 --samples 6000 --window prefix
```

All eleven, with sequential build/program/capture:

```bash
source /home/2026.1/Vivado/settings64.sh
dataset-generation/.venv/bin/python dataset-generation/host/run_campaign.py \
  --build --port /dev/ttyUSB1 --traces 200000 \
  --out dataset-generation/runs/mso24-campaign-01 \
  --capture-args --backend tek-mso24 --sample-rate 500000000 \
  --samples 6000 --window prefix --volts-per-div 0.02
```

Run individual pilots for all algorithms and establish useful analog settings
before invoking that campaign. Do not assume 20 mV/div works for all cores.
Collection time must be estimated from actual accepted traces per second,
including USB waveform transfer, UART load/verification and disk writing.

## Data units and provenance

MSO24 `traces` contain float32 **scope-reported volts**, converted using
`(code - YOFF) * YMULT + YZERO`. They are not directly shunt voltage, current,
or energy; the CW501 transfer function and physical loading remain relevant.
CW-Lite traces use different normalized units and must not share a dataset.

Rows include `sample_interval_s`, `sample_start_s`, `vertical_multiplier`,
`vertical_offset_codes` and `vertical_zero_volts`, plus cryptographic metadata,
initialization cycles and full-operation cycles. Sample start is derived from
`XZERO - PT_OFF * XINCR`; characterize physical trigger latency separately.
The manifest records backend, requested rate, scale, trigger level and window;
sessions record instrument identity/resource and actual configuration. A
preamble change during a set causes the collector to stop.

Use `inspect_dataset.py` and `export_hdf5.py` as described in the main README.
A new output directory is required for a switch from CW-Lite or changed settings.

Reference: [Tektronix 2 Series MSO Programmer Manual, 077177603](https://download.tek.com/manual/2SeriesMSO-Programmer-077177603.pdf).

### Observed firmware compatibility and sampling limitation

On the connected MSO24 (serial SGVJ012690, firmware 2.14.3.2448), requesting
500 MS/s returns 625 MS/s in the tested configurations. The driver rejects
that mismatch. An explicit 12 us manual window returned 7,500 points at
625 MS/s, not 6,000 at 500 MS/s. See `build/mso24-timebase-investigation.json`.
The operator has retained the 500 MS/s requirement; no 625 MS/s pilot has
been performed or authorized. Do not interpret the examples' requested rate
as evidence this instrument realizes it natively.

Probe metadata is read using `CHx:PROBEFUNC:EXTATTEN?`. Waveforms are labeled
scope-reported volts: the scope's channel attenuation setting participates in
its reported scale, so these equal connector-input volts only when that
setting and the physical connection justify it. Clipping flags for both CH1
and CH2 are checked after a fresh acquisition, in addition to raw-code limits.
