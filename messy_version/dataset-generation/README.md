> **Current campaign override:** nine algorithms (excluding Elephant and PHOTON-Beetle),
> **100,000 fixed-key-only initialization traces per algorithm**, 900,000 total.
> No random-key traces are collected. This differs from the website two-group counts.
> Current runner: `host/start_large_campaign.py`; output: `runs/final-cwlite-nine-fixed100k-20261108`.
> Historical two-group reference settings below describe the original experiment.

# Nexys A7-100T initialization-focused dataset generation

**Current acquisition hardware: ChipWhisperer-Lite CW1173, with Nexys A7-100T,
CW501 and CW503.** Follow [current circuit and pilot steps](CW-LITE-CIRCUIT.md).
The default capture backend is `cw-lite`: synchronous 40 MS/s from the FPGA's
10 MHz reference, 6,000 samples, and initial capture gain 0 dB. Gain must be
checked on a small physical pilot before a campaign. The initialization marker
and existing Ascon bitstream are unchanged.

The MSO24 backend remains available explicitly with `--backend tek-mso24`.
Its previous datasets are preserved. See [Ethernet setup](MSO24-ETHERNET.md)
and [USB setup](MSO24-USB.md) for that separate acquisition path.

Collect **200,000 accepted encryption-initialization traces per algorithm**:
100,000 random-key traces followed by 100,000 fixed-key traces. Across eleven
algorithms this is **2,200,000 accepted encryption traces**. Decryption remains
available as an optional extension and reference correctness check; it is not
part of the default website-matched campaign.

The user-selected numeric baseline remains the website's **unprotected hardware** dataset,
`ascon_hw_unprotected.h5`: **4-byte plaintext, 4-byte associated data, 16-byte
key, 16-byte Ascon nonce, 16-byte Ascon tag, 6,000 samples per trace, and
100,000 traces in each key group**. All algorithms use 4-byte plaintext and AD;
nonce/tag sizes remain algorithm-native as listed below. The website's protected
hardware profile is a different masked experiment and is not implemented here.

The website samples at 500 MS/s using a LeCroy scope. The current CW-Lite backend
retains synchronous **40 MS/s** acquisition from the FPGA's 10 MHz clock.
The MSO24 backend now requests the operator-approved native **625 MS/s**
and checks its actual readback. With 6,000 samples, this is **9.6 us**.
The website's 500 MS/s reference rate remains recorded separately.
Matching 6,000 samples therefore gives a **150 us** record, versus **12 us**
at 500 MS/s. Matching sample count does not match duration, bandwidth, or
analog transfer characteristics. Dataset labels remain our documented schema.

This directory is a new experiment. Existing ESP32-C6 measurements in
`../chipwhisperer/` are separate and are not used as FPGA traces. No physical
capture is performed by installing, building, testing, or generating files.
See `VALIDATION.md` for the checks performed and remaining hardware checks.
See [website number comparison](CW-LITE-CIRCUIT.md#website-numbers-selected-for-this-circuit)
for exact matches and unavoidable acquisition differences.

## Relationship to the linked dataset

Reference: [Ascon SCA software and hardware databases, Zenodo
10229484](https://zenodo.org/records/10229484).

That record contains protected/unprotected **Ascon**, using STM32F4/CW-Lite for
software and SAKURA-G/Spartan-6 with a LeCroy WaveRunner 610Zi at 500 MS/s for
hardware. It is not an eleven-algorithm Nexys dataset. Its downloaded
`collect_lecroy.py` supplies useful patterns: arm before execution, store inputs
and outputs with each trace, and use random keys followed by a fixed key.

This project implements those collection principles with different hardware
and protocols. It uses the repository's standardized Ascon-AEAD128, hybrid,
and finalist implementations, not the linked archive's older Ascon-128
implementation. Byte conventions, intermediate-value labels, protection level,
FPGA placement, and analog transfer characteristics differ. HDF5 export is
available, but the schema is **not a drop-in replacement** for that archive's
attack-label schema. No intermediate leakage labels are fabricated.

## Components and their functions

| Component | Function |
| --- | --- |
| Nexys A7-100T, `xc7a100tcsg324-1` | Executes one selected hardware core and the dataset controller |
| Regulated 5 V centre-positive supply | Powers the Nexys through J13 |
| JP3 | Accessible input-power selection point; the WALL jumper is replaced by the shunt |
| Nominal 0.1 ohm shunt (ten 1-ohm resistors in parallel) | Converts board input current into differential voltage, `Vshunt = I × R` |
| CW501 differential probe | Senses the small difference across the shunt while both terminals are near 5 V |
| CW503 probe supply | Supplies the CW501's positive and negative power rails |
| CW-Lite MEASURE ADC | Digitizes the conditioned analog waveform; normal captures are relative and AC-coupled |
| SMA coax | Carries the probe output to the capture input |
| JA1 trigger wire | Marks only the core initialization/state-setup phase |
| JA2 reference-clock wire | Supplies 10 MHz to CW-Lite HS1 for a synchronous 40 MHz ADC clock |
| Nexys J6 USB programming/UART connection | Programs the FPGA and transports input/output packets outside the captured interval |
| PC | Generates inputs, computes independent C references, controls acquisition and stores paired records |

The board's regulators and capacitors are between this input shunt and the
FPGA rails. JP3 captures **whole-board input-current fluctuations**, not an
isolated FPGA-core supply. The waveform is suitable for leakage experiments
only after signal quality has been established. It does not directly give
watts, amperes, or joules. `shunt_ohms` and `probe_gain` are experimental
metadata, not a calibration of the AC-coupled measurement chain.

A 0.05-ohm shunt is an example, not a verified component choice for your exact
board load. Confirm resistance, wattage (`I²R`), connector current rating and
acceptable board-side voltage drop under load.

## Wiring for this implementation

Disconnect all supplies and USB cables before changing wiring. Identify JP3
by board labels/continuity, rather than assuming a left/right orientation.

```text
Regulated 5 V -> J13 -> JP3 WALL pin A --[ shunt ]-- B JP3 CENTRE -> regulators -> FPGA
                                      |             |
                                  CW501 IN+     CW501 IN-
                                         \       /
                                         CW501
                                           |
                                      SMA output
                                           |
                                      CW-Lite MEASURE

CW503 probe-power output ---- supplied 6-pin power cable ---- CW501 power input
Nexys J12 GND ---------------------------------------------- CW-Lite header pin 2 GND
Nexys JA1 / C17 / trigger_out ------------------------------- CW-Lite pin 16 TIO4
Nexys JA2 / D18 / reference_clk ----------------------------- CW-Lite pin 4 HS1
PC USB ---------------------------------------------------- CW-Lite USB
PC USB ---------------------------------------------------- Nexys J6 PROG/UART USB
```

- Remove JP3's jumper cap. The shunt replaces the **WALL-to-centre** connection.
  Do not reinstall the cap in parallel with the resistor.
- Leave JP3's USB-source pin unconnected. Verify with continuity, unpowered,
  that the WALL pin leads to J13's centre contact.
- CW501 **IN− goes to B**, not to J12/GND. Use short sensing connections directly
  at the shunt ends, separate from its current-carrying leads where possible.
- Connect grounds as shown; confirm J12 connects to the barrel jack sleeve.
- Power CW503 using its documented input. Its probe-power connector is not
  either differential measurement terminal. Null the CW501 according to its
  manual and check that its output stays within the capture input range.
- Leave CW-Lite **3.3 V target-power pins and GLITCH connector disconnected**.
  The host disables target power and glitch outputs, and does not drive HS2.
- JA2 -> HS1 is **required** by this project. A missing clock causes acquisition
  to stop with an ADC-lock error. All Pmod/header signals here are 3.3 V logic.
- J6's UART uses FPGA input C4 and output D4 through the board USB interface;
  do not add a connection to CW-Lite TIO1/TIO2.

The XDC uses Digilent's Nexys A7-100T pin definitions. It is not a constraint
file for a different board or FPGA package.

### Optional CW505 electromagnetic captures

Keep the FPGA trigger, clock and host workflow. Replace the analog path with
`CW505 -> optional powered CW502 LNA -> CW-Lite MEASURE`, and hold the probe
at a documented fixed position/orientation near the FPGA. Use
`--measurement cw505-em --notes 'position, orientation, height, LNA settings'`
and a **separate output directory**. CW505 does not connect to JP3. A single
CW-Lite cannot acquire the shunt and EM signals simultaneously. Neither EM
amplitude nor the normal CW-Lite shunt trace is an absolute energy reading.

## Algorithms and supported inputs

All keys are 16 bytes. Input limits are message **0..256 bytes**, AD **0..64
bytes**, with Elephant additionally limited to **64 message bytes** by its
existing buffered architecture. The initial campaign uses 4-byte messages
and 4-byte AD. Nonces and tags retain each implementation's native size.

| CLI algorithm | FPGA core | Nonce bytes | Tag bytes |
| --- | --- | ---: | ---: |
| `ascon` | Ascon-AEAD128, SP 800-232 | 16 | 16 |
| `sipcon64` | Experimental SipCon64 hybrid | 16 | 16 |
| `tinyjambu` | TinyJAMBU-128 | 12 | 8 |
| `xoodyak` | Xoodyak AEAD | 16 | 16 |
| `giftcofb` | GIFT-COFB | 16 | 16 |
| `grain` | Grain-128AEAD | 12 | 8 |
| `sparkle` | SCHWAEMM256-128 / SPARKLE | 32 | 16 |
| `elephant` | Dumbo / Spongent-160 | 12 | 8 |
| `isap` | ISAP-A-128A | 16 | 16 |
| `photonbeetle` | PHOTON-Beetle-AEAD, 128-bit rate | 16 | 16 |
| `romulus` | Romulus-N | 16 | 16 |

These are unmasked functional implementations. The Zenodo protected variant's
masked shares/randomness protocol is not implemented here. SipCon64 remains
an experimental construction; a successful dataset run does not establish
cryptographic security.

The experiment generates its own cipher copies under `build/fpga/`. Elephant
has a narrow experiment-local fix in `host/patches.py`: evaluate AD lookahead
when it is consumed, with a staging cycle before applying its mask, instead
of relying on a continuous function call with hidden memory dependencies.
This addresses a C/RTL discrepancy found by the new empty-message/nonempty-AD
test. The original `../hardware/rtl/` files and historical hardware reports
are left unchanged; Elephant's experiment implementation therefore differs
from the historical measured core. Its generated source and patch are hashed
in the acquisition manifest.
PHOTON-Beetle also receives an experiment-local fix: apply the AD domain
constant only after the message header supplies its length. Previously, AD
processing selected that constant while `pt_len` still held its reset value;
nonempty AD plus nonempty message could therefore disagree with the C oracle.
Both fixes are validated by the new cross-interface simulation tests.

## Directory contents

```text
host/common.py             registry, deterministic vectors, C oracle, core protocols
host/build_references.py   compile independent C-reference shared libraries
host/prepare_fpga.py       generate selected core copy and Nexys top module
host/patches.py            checked experiment-local RTL fixes
host/initialization.py     per-core initialization boundary definitions
host/transport.py          CRC UART protocol and FPGA result decoding
host/capture.py            acquisition, verification, stopping and resume
host/store.py              atomic chunk writer and manifest checks
host/run_campaign.py       sequential build/program/capture of all eleven cores
host/inspect_dataset.py    validate committed row pairing/counts
host/export_hdf5.py        streaming NPZ -> HDF5 conversion
fpga/rtl/                  UART, initialization capture gate, block and LWC adapters
fpga/constraints/          Nexys A7-100T pin constraints
fpga/build.tcl             synthesize, implement, check timing, write bitstream
fpga/program.tcl           program exactly one detected A7-100T device
config/campaign.json       documented initial settings; not automatically loaded
tests/                     host tests and XSim integration checks
build/                     generated sources, C libraries and bitstreams (ignored)
runs/                      local acquisition outputs, if used (ignored)
```

## Initialization capture method (protocol/schema v2)

The trigger comes from a dedicated observation output inside each generated
cipher, not from the adapter's whole-operation busy signal. It rises for the
accepted state-start/last-nonce handoff and falls when the core first reaches
its pre-AD waiting state. Key loading over SDI and UART request transfers are
outside this window. The last nonce word handoff is included for LWC cores.

Each operation still completes after acquisition, so its ciphertext/tag or
authenticated plaintext can be checked against the independent C reference.
`enc` and `dec` label the operation containing the captured initialization;
they no longer mean the waveform spans all of encryption or decryption.

After initialization, the adapter pauses AD/message handshakes for 65,536
clock cycles (6.5536 ms at 10 MHz). A fixed-length ADC record therefore contains
initialization followed by an idle tail, without later AD/message computation.
The ADC does not stop at trigger fall. Stored `initialization_cycles` identifies
the logical marker duration; characterize the physical trigger latency before
trimming samples or targeting a particular internal round.

Full-window mode requires `(initialization_cycles + 16) * 4 <= samples * decimate`.
The host also requires `samples * decimate <= 65536 * 4` to keep the ADC window
inside the protected capture interval. `--window prefix` deliberately permits
partial initialization records; it does not remove the latter protection.
The CW-Lite backend captures 6,000 samples at 40 MS/s, approximately 150 us.
The default MSO24 backend captures 6,000 samples at 500 MS/s, approximately
12 us, and defaults to `--window prefix`. `full` requires enough record length
for that algorithm's initialization; see the MSO24 guide.

| Algorithm | Exact selected phase |
| --- | --- |
| `ascon` | State load, p12, and initial key injection; before any AD/message block |
| `sipcon64` | State load, p10, and initial key injection; before any AD/message block |
| `tinyjambu` | Last nonce word, key mixing, and three nonce-absorption iterations |
| `xoodyak` | Last nonce word and initial Down(K || nonce || IDLen); no Xoodoo permutation in this setup phase |
| `giftcofb` | Last nonce word, initial GIFT encryption and offset setup |
| `grain` | Last nonce word, state setup, initialization, key injection, accumulator and shift-register fill |
| `sparkle` | Last nonce word and initial eleven-step SPARKLE permutation |
| `elephant` | Last nonce word, expanded-key Spongent permutation and initial mask setup |
| `isap` | Last nonce word and initial nonce-based MAC-state permutation; excludes later key-dependent rekeying |
| `photonbeetle` | Last nonce handoff and nonce/key state concatenation; no PHOTON permutation before AD in this core |
| `romulus` | Last nonce handoff, zero-state and counter setup; excludes later AD-dependent SKINNY calls |

These are algorithm-specific phases, not equivalent numbers of rounds or
identical leakage models. Xoodyak, PHOTON-Beetle and Romulus have short setup
windows before AD; ISAP's selected MAC initialization is nonce-based and
excludes later key-dependent rekeying. This follows the linked dataset's
initialization-focused principle, but does not reproduce its Ascon first-round
attack target, labels, analog hardware, or protected implementation.

For each indexed record:

1. Derive reproducible inputs and compute a C encryption/decryption reference.
2. Load the complete FPGA request with CRC-protected, echoed UART words.
3. Arm CW-Lite, then send one RUN command. The core emits its initialization trigger.
4. Record initialization and idle tail while subsequent payload processing is paused.
5. After acquisition, wait for the full operation and check status, sequence,
   initialization duration, authentication and the cryptographic output.
6. Reject errors, clipping, lost lock or insufficient initialization coverage;
   save only verified trace/metadata pairs in atomic chunks.

Rebuild every bitstream for v2. UART identity changed to `0x44530200 | algorithm_id`
and datasets use `nexys-a7-initialization-v2`. Old whole-operation bitstreams
are rejected; use a new output directory instead of resuming a v1 dataset.

## Installation and local verification

Run commands from the **repository root**. Vivado is required for XSim and
bitstream builds; GCC is required for C references. USB access to the two
boards must work from your user account. The scripts do not install USB rules.

```bash
python3 -m venv dataset-generation/.venv
dataset-generation/.venv/bin/python -m pip install -r dataset-generation/requirements.txt
source /home/2026.1/Vivado/settings64.sh

dataset-generation/.venv/bin/python dataset-generation/host/build_references.py
dataset-generation/.venv/bin/python -m unittest discover -s dataset-generation/tests -p 'test_*.py' -v
dataset-generation/.venv/bin/python dataset-generation/tests/simulate.py
dataset-generation/.venv/bin/python dataset-generation/tests/simulate_uart.py
```

Change the Vivado settings path if installed elsewhere. XSim/Vivado may need
an unrestricted terminal to initialize licensing/runtime facilities; a
sandbox initialization failure is not evidence of an RTL functional failure.

A tiny **synthetic pipeline test**, with no FPGA/probe attached:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py --backend cw-lite \
  --synthetic --algorithm ascon --traces 10 --samples 512 --chunk-size 3 \
  --out /tmp/nexys-dataset-synthetic
```

Synthetic files are explicitly marked `synthetic: true`. They contain noise
and C-generated metadata, not measured power/EM leakage. Never include them
in experimental results.

## Build and program the first bitstream

```bash
dataset-generation/.venv/bin/python dataset-generation/host/prepare_fpga.py --algorithms ascon
vivado -mode batch -nojournal -nolog \
  -source dataset-generation/fpga/build.tcl \
  -tclargs ascon /tmp/nexys-dataset-vivado/ascon

vivado -mode batch -nojournal -nolog \
  -source dataset-generation/fpga/program.tcl \
  -tclargs 'dataset-generation/build/fpga/ascon/dataset.bit'
```

The build's work directory must have **no spaces**. The repository may contain
spaces; source paths are passed as Tcl lists. The bitstream is copied back to
`build/fpga/ascon/` after routing and setup/hold timing checks. Keep
`built-sources.json` and `bitstream.sha256` beside it. Generated-source manifests
alone do not certify that a bitstream was built. Changing a hashed source
requires rebuilding. Program the artifact you will identify in the dataset
manifest; the UART identity validates algorithm/protocol, not a readback hash
of the physical configuration memory.

Use a local hardware server with one Nexys A7-100T attached. The program
script refuses an ambiguous device selection. It programs volatile FPGA
configuration, not flash. Reset/reprogram before resuming after a protocol
failure. The physical CPU reset button resets the dataset controller.

## Pilot acquisition before a large run

Connect the circuit, power it, program Ascon, identify the Nexys UART port
(e.g. `python -m serial.tools.list_ports -v`), and verify JA2/JA1 with a scope
or logic analyzer if available. Run a small pilot in its own directory:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py --backend cw-lite \
  --algorithm ascon --port /dev/ttyUSB1 --mode enc --traces 100 \
  --message-bytes 4 --ad-bytes 4 --samples 6000 --decimate 1 --gain-db 15 \
  --out dataset-generation/runs/pilot-ascon \
  --notes 'Record board revision, supply, measured shunt value and CW501 setup here'
```

The UART path is an example, not a detected device. Prefer its persistent
`/dev/serial/by-id/...` name. Check waveform amplitude, clipping, repetition
alignment and whether activity is visible above the input-regulator noise.
Adjust CW501 null and capture gain for each algorithm using separate pilots.
Do not assume the example 15 dB is appropriate for every design.

With 10 MHz target clock, `extclk_x4` gives nominally 40 MS/s. The default
6,000-sample record spans about **150 microseconds**. Confirm that each
initialization marker fits and the desired activity is visible in a physical
pilot. A shorter algorithm can use fewer samples, with a separate dataset and
documented settings. Decimation trades temporal resolution for record duration;
it is not an anti-alias filter. It must remain inside the capture-hold limit.

Use equal clock/input sizes and a documented window policy for comparisons.
A common full-window decimation may be necessary for the slowest algorithm.
Using different gains or decimation across algorithms must be recorded and
accounted for in analysis; raw amplitudes are not directly comparable power.

## Collect 100,000 random-key and 100,000 fixed-key encryption records

For a programmed single algorithm:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py --backend cw-lite \
  --algorithm ascon --port /dev/ttyUSB1 --mode enc --traces 200000 \
  --message-bytes 4 --ad-bytes 4 --samples 6000 --gain-db 15 \
  --out dataset-generation/runs/campaign-01
```

For all eleven, sequentially build/program/capture encryption initialization:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/run_campaign.py \
  --build --port /dev/ttyUSB1 --traces 200000 \
  --out dataset-generation/runs/campaign-01 \
  --capture-args --backend cw-lite --message-bytes 4 --ad-bytes 4 --samples 6000 --decimate 1 --gain-db 15
```

Run small pilots for **all** algorithms before using these large counts. If
all bitstreams have already been built, omit `--build`. Pass `--algorithms
ascon sipcon64` to limit a campaign. For algorithms needing different analog
settings, use individual capture commands after programming each bitstream,
with their validated settings and a suitable separate run root.

`--key-policy split` uses random keys for the first half and one fixed key
for the second half, following the downloaded collector's pattern. Nonces,
plaintext and AD continue varying in both halves. `--key-policy random` uses
a different deterministic key for every indexed operation; `fixed` holds the
key for the whole set. This split is a **key-policy label**, not a standard
fixed-versus-random TVLA input classification. Consecutive halves are also
susceptible to acquisition drift. Choose a statistical protocol explicitly
before interpreting leakage tests.

A campaign seed is generated and saved in `seed.hex`; optionally set it with
`--seed` and 64 hex digits. The seed and saved keys are research metadata and
make the input sequence reproducible.

## Dataset files and metadata

```text
runs/campaign-01/
  seed.hex
  ascon/
    enc/
      manifest.json
      sessions.jsonl
      chunk-000000000.npz
      chunk-000000100.npz
      ...
      failures.jsonl        only if an acquisition error occurred
    dec/...                 optional extension only
  sipcon64/...
  ...
```

Each NPZ is loaded with `numpy.load(path, allow_pickle=False)`. Its arrays
share a row dimension:

| Array | Meaning |
| --- | --- |
| `traces` | `float32 [rows, samples]`: MSO24 scope-reported volts, or normalized ADC values for CW-Lite; see manifest `sample_units` |
| `sample_interval_s`, `sample_start_s` | Stored sample grid relative to the scope trigger |
| `vertical_multiplier`, `vertical_offset_codes`, `vertical_zero_volts` | MSO24 transfer scale factors; placeholders for CW-Lite/synthetic records |
| `trace_id` | Zero-based indexed operation within this algorithm/mode |
| `key`, `nonce` | Exact input bytes, `uint8` |
| `plaintext`, `associated_data` | Original input bytes, including valid zero-length columns |
| `ciphertext`, `tag` | C-verified cryptographic output bytes |
| `key_class` | 0 = random-key half/policy; 1 = fixed key |
| `cycles` | Complete adapter operation cycles, including the intentional capture pause |
| `initialization_cycles` | Core initialization marker duration in 10 MHz clock cycles |
| `timestamp_ns` | Host wall-clock completion timestamp, not a sample timestamp |
| `verified`, `auth_ok` | 1 for every accepted row |

`manifest.json` records the schema, algorithm/mode/counts, input sizes, key
policy, seed, requested scope settings, measurement type, shunt/probe metadata,
bitstream digest, RTL/source hashes, C reference provenance, collector hashes,
and library versions. `sessions.jsonl` records actual scope configuration,
serial number, measured clock estimate and resume position for each session.

Validate a set and optionally export to HDF5:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/inspect_dataset.py \
  dataset-generation/runs/campaign-01/ascon/enc

dataset-generation/.venv/bin/python dataset-generation/host/export_hdf5.py \
  dataset-generation/runs/campaign-01/ascon/enc \
  dataset-generation/runs/campaign-01/ascon-enc.h5
```

HDF5 stores `/traces` and `/metadata/<field>`, plus the acquisition manifest.
Export streams one chunk at a time and refuses to overwrite an existing file.
It does not invent the Zenodo archive's 64-byte intermediate-value labels.

## Resume, failures and resource planning

Rerun the **same command** after restoring a healthy programmed target and
capture setup. The writer checks configuration/provenance, contiguous trace
IDs and paired arrays, then resumes after the last committed chunk. Do not
change the requested total, seed, input lengths, gain, window or source files
within a dataset. For changed settings, use a new run directory.

A lock prevents two collectors writing the same set. A partial `.tmp` chunk
is never considered committed. Caught failures flush earlier verified rows
and log the failed trace ID. A forced process termination can lose the last
uncommitted chunk, so its operations may be repeated on resume. Consequently
100,000 means **100,000 accepted records**, not a guarantee that exactly
100,000 physical operations occurred across failures and restarts.

At the default 6,000 float32 samples, raw waveform arrays require about
**2.4 GB per 100,000-trace group**, **4.8 GB per algorithm**, or **52.8 GB
for the complete campaign**, before metadata and compression. HDF5 export
needs additional space. Noise may compress poorly. Default 100-row chunks
keep pending waveform memory near 2.4 MB; resumes verify existing chunks and
can take time on a large dataset.

For the default 200,000-record split, indices 0..99,999 use varying keys and
100,000..199,999 use one fixed key. `--traces` counts both groups together.
Small pilot counts deliberately reduce both groups. Use a new run directory
when changing these settings; prior 16-byte or encryption/decryption datasets
will not resume into this profile.

The per-word UART acknowledgments prioritize integrity over throughput.
Host USB latency, C-reference execution, and disk compression add overhead.
Use the pilot's measured accepted traces/second to estimate total runtime;
2.2 million traces can require multiple days. Do not assume the UART baud
rate or FPGA clock alone determines acquisition rate.

## References

- [Zenodo dataset and original collection files](https://zenodo.org/records/10229484)
- [Digilent Nexys A7 reference manual](https://digilent.com/reference/programmable-logic/nexys-a7/reference-manual)
- [Digilent A7-100T master constraints](https://github.com/Digilent/digilent-xdc/blob/master/Nexys-A7-100T-Master.xdc)
- [CW501 differential probe](https://chipwhisperer.readthedocs.io/en/latest/Tools/CW501%20Differential%20Probe.html)
- [CW503 probe power supply](https://chipwhisperer.readthedocs.io/en/latest/Tools/CW503%20Probe%20Power%20Supply.html)
- [CW505 EM probe usage](https://chipwhisperer.readthedocs.io/en/latest/cw_tips_tricks/common_questions/em_probe.html)
- [ChipWhisperer scope API](https://chipwhisperer.readthedocs.io/en/latest/scope-api.html)
- [ChipWhisperer measurement units and AC coupling](https://chipwhisperer.readthedocs.io/en/latest/cw_tips_tricks/common_questions/power_measurement_units.html)
