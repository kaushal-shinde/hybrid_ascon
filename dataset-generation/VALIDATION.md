# Validation record — initialization capture v2

Date: 2026-11-05. Target: Nexys A7-100T (`xc7a100tcsg324-1`).

## Completed checks

- Independently compiled all eleven C-reference libraries with GCC.
- Six host tests passed (including the initialization registry): all-reference encrypt/decrypt and bad-tag rejection,
  deterministic input/key policies, protocol CRC/error handling, LWC word order
  and output parsing, and paired atomic chunk saving/resume.
- Initial core/adapter XSim integration: all eleven algorithms passed 20 cases
  each, including both directions, empty/partial/full inputs, and bad tags.
  Experiment-local Elephant and PHOTON-Beetle fixes were required and are
  described in the README and `host/patches.py`.
- Actual UART/control RTL simulation passed identity, word write/echo/readback,
  CRC rejection, silent RUN, stored sequence and idle transmitter checks.
- Synthetic collection completed both modes for all eleven algorithms: three
  records per mode, 66 explicitly synthetic records. A rerun of a completed
  Ascon set resumed without adding duplicate records.
- Streaming HDF5 export passed trace/metadata/count checks for a seven-row
  synthetic set and exported empty message/AD columns successfully.
- Python syntax checks passed for all project modules.

## Initialization-capture v2 checks

The new core markers define the phase independently of the full adapter busy
signal. The regression checks one pulse per operation, its nonzero measured
duration, its end at the pre-AD boundary, and that the core does not advance
into AD/message processing during the protected idle tail. It also retains
the independent C/RTL output and bad-tag checks.

Synthetic v2 acquisition and resume passed for both modes. HDF5 export
preserved `initialization_cycles` and the initialization capture manifest.
UART protocol v2 exposes initialization duration and the hold limit separately.

All 240 initialization/core regression cases passed: 22 per algorithm, except
Elephant with 20 cases due to its 64-byte message limit. The regression covered
both modes, empty/partial/full and maximum supported inputs, and invalid tags.
No completed routed bitstream is claimed by these functional simulations.
All eleven bitstreams must be rebuilt for protocol v2; generated sources and
manifests alone do not certify a completed or timing-verified FPGA build.

## Physical checks still required

No physical FPGA programming or analog waveform acquisition was performed in
these software tests. In particular, they do not establish shunt selection,
board-side voltage, CW501 null, gain/SNR, ADC clock lock on the actual wiring,
trigger alignment, or usable leakage through JP3's upstream-regulator path.

Follow the README's pilot steps before a 100,000-record run. Synthetic smoke
files were written under `/tmp`, not represented as measured datasets, and
are not experimental evidence. Successful functional tests are not side-channel
resistance tests or dedicated cryptanalysis of the experimental hybrid.

## Observed logical marker durations

| Algorithm | Initialization cycles at 10 MHz |
| --- | ---: |
| ascon | 14 |
| elephant | 82 |
| giftcofb | 42 |
| grain | 514 |
| isap | 14 |
| photonbeetle | 1 |
| romulus | 1 |
| sipcon64 | 12 |
| sparkle | 12 |
| tinyjambu | 99 |
| xoodyak | 2 |

## Tektronix MSO24 USB backend

The collector now defaults to `tek-mso24`, requests 500 MS/s / 6,000 points,
and defaults to initialization-prefix captures. The CW-Lite backend remains
available explicitly. Nine simulated-VISA tests cover USB resource selection,
MSO24 identity, actual setting readback/coercion, READY-before-RUN, signed binary
waveform scaling, short transfers, stale-data prevention, changed preambles,
SCPI errors and sample-grid mismatch. These tests do not connect to a scope.
The shared six host tests also passed (15 host tests in total).

No live MSO24 USB handshake, physical capture or completed FPGA bitstream is
claimed. Dependencies and live discovery/pilot steps are in `MSO24-USB.md`.

## Local tool installation and synthesis buffer changes

The project now has an isolated `.venv` with dependencies pinned in
`requirements-installed.txt`. `pip check`, all 15 host tests, library imports,
libusb initialization and the PyVISA `@py` runtime passed. Tool/package versions
are recorded in `build/tools-status.json`. Vivado 2026.1, XSim and GCC are
available locally.

To reduce synthesis complexity, UART request writes now use decoded word
registers and the block adapter uses individually enabled byte registers.
The host protocol, initialization boundaries and cryptographic cores are
unchanged. Ascon and SipCon64 passed 44 initialization/core cases after the
change; the UART/control regression passed as well.

## Completed Ascon FPGA build — 2026-11-06

The optimized initialization-v2 design completed synthesis, placement, routing
and bitstream generation for `xc7a100tcsg324-1`. Build exit status: 0.

- Bitstream: `build/fpga/ascon/dataset.bit` (compressed).
- Worst setup slack: +1.824 ns; worst hold slack: +0.030 ns.
- Zero failing setup, hold or pulse-width endpoints; all specified timing
  constraints met.
- Utilization: 6,755 LUTs and 8,345 flip-flops.
- DRC: zero errors; one CFGBVS-1 advisory because configuration-bank voltage
  properties are unspecified. No DRC checks were disabled or downgraded.
- SHA256, source manifest, expected Artix-7 part header and successful build
  exit status were checked after generation.
- The routed checkpoint, log and timing/utilization/DRC reports are copied
  beside the bitstream. `build-state.json` records the completed build.

This supersedes earlier statements that no completed bitstream was available.
Only Ascon was built; no FPGA programming or physical dataset capture was
performed. The installed environment is `dataset-generation/.venv`; its runtime
imports, libusb/PyVISA initialization, 15 host tests and `pip check` passed.

## Ethernet support

The MSO24 driver now accepts TCPIP VISA resources and `--scope-ip` / `--ip`
for explicit VXI-11 connections. Two additional tests cover IPv4 validation
and Ethernet acquisition through a mocked VISA session without discovery.
All 17 host tests passed. The initial live attempt to 192.168.0.103 was refused;
a live identity query and physical capture remain unverified until the scope's
VXI-11 service is reachable. No acquisition settings were changed by the
read-only identity attempt. See `MSO24-ETHERNET.md`.

## Live MSO24 VXI-11 identity check

The read-only `*IDN?` query over `TCPIP0::192.168.0.103::inst0::INSTR`
succeeded: Tektronix MSO24, serial SGVJ012690, firmware 2.14.3.2448.
No acquisition settings were changed and no capture was started. This verifies
LAN instrument communication, not waveform acquisition or the physical
measurement chain. Connection details are saved in `build/mso24-connection.json`.

## Live programming and MSO24 timebase investigation — 2026-11-06

The vendor Xilinx/Digilent cable rules were installed with administrator
authentication. After J6 USB reconnection, Vivado detected Digilent cable
210292B9D180A and programmed xc7a100t successfully (startup status HIGH).
The FPGA UART identity and reported 10 MHz clock were verified.

Live firmware 2.14.3.2448 does not answer `CHx:PROBE:GAIN?`; the driver now
uses the supported `CHx:PROBEFUNC:EXTATTEN?` fields. Each configuration command
checks ESR, and both channel clipping flags are checked before accepting a
waveform. All 18 host tests passed after these changes. Scope output values
are labeled scope-reported volts because channel attenuation affects scaling.

The 500 MS/s / 6,000-point pilot stopped during configuration: the MSO24
returned 625 MS/s. The operator explicitly required retaining 500 MS/s and
did not authorize a 625 MS/s pilot. Investigation with acquisition stopped
covered manual configuration variants, CH1 only, CH1+CH2, CH1+CH3, the legacy
sample-rate command, an explicit 12 us record duration, and automatic mode.
No tested case achieved 500 MS/s. The 12 us manual record returned 7,500 points
at 625 MS/s. Original channel/timebase settings were restored, acquisition
was left stopped, and no FPGA RUN/capture was issued by this investigation.

Full results: `build/mso24-timebase-investigation.json`. Zero physical pilot
traces have been accepted. There has been no resampling or silent substitution
of 625 MS/s for the requested 500 MS/s. Native 500 MS/s support must be resolved
(or the experiment requirement explicitly changed) before this pilot can run.

## First native-625 MS/s pilot attempts

The operator subsequently approved 625 MS/s. The FPGA was programmed and a
physical encryption result matched the C reference; initialization duration
was 14 cycles and full adapter duration 65,578 cycles. Scope configuration
accepted native 625 MS/s and 6,000 points. Firmware arming required waiting
through SAVE -> ARMED -> READY (~0.4 s); the collector now handles this while
still issuing RUN only in READY/single-sequence mode.

The physical waveform was rejected: CH1 clipped while CH2's clipping flag was
clear. At 2 V/div, all 6,000 CH1 samples were code 127. The operator reported
a 1-ohm shunt, compared with the planned 0.05 ohm. Correction of the shunt bank
and CW501 null is pending; no physical traces have been accepted. The rejected
attempts and diagnostic report remain separate from valid datasets. Default
MSO24 sampling is now 625 MS/s; 500 MS/s remains the published reference only.

## First completed physical Ascon pilot — 2026-11-06

`runs/ascon-lan-625msps-0p1ohm-pilot-03` completed with 10 accepted physical
encryption-initialization records: 5 random-key and 5 fixed-key traces, each
6,000 samples at native 625 MS/s (9.6 us), 4-byte plaintext and 4-byte AD.
Nominal shunt: ten parallel 1-ohm resistors, 0.1 ohm (uncalibrated).
Initialization marker: 14 cycles at 10 MHz.

All ciphertext/tag values passed the collector and a separate C-reference
recheck. IDs, input sizes, key classes and sample intervals were validated.
No scope clipping or rail-code samples were accepted. Each record used
13..22 distinct ADC codes at the diagnostic 5 V/div scale; CW501 null and
sensitivity are not optimized for a large side-channel study. Per-trigger
subsample timing origins are preserved without resampling. The driver now
allows bounded XZERO/PT_OFF phase variation while retaining rate, length,
vertical calibration, units and start-window checks. All 20 host tests passed.

A prior partial attempt retained one valid row; it was not overwritten. The
completed pilot has its own NPZ chunks, manifest, session log, HDF5 export,
summary and preview. `pilot-summary.json` records limitations. The scope's
10x external attenuation affects reported volts; values are not calibrated
current, power or energy. This pilot verifies acquisition and functional
pairing, not exploitable leakage, protection strength, or an exact reproduction
of the website's different hardware and 500 MS/s experiment.
