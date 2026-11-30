# Nexys A7 physical FPGA benchmark

Target: Nexys A7-100T, `xc7a100tcsg324-1`.
Algorithms: Ascon, SipCon64, TinyJAMBU, Xoodyak, GIFT-COFB, Grain-128AEAD,
SPARKLE, Elephant, ISAP, PHOTON-Beetle and Romulus.

The user selected physical board power/energy measurements and energy per bit
(nJ/bit). Prior ESP32 measurements remain in their existing directories.
The initialization-trace campaign is stopped and is not this benchmark.

## Selected repetitions and averaging

Run 10,000 successful encryptions and 10,000 successful decryptions per
algorithm: 220,000 operations across eleven algorithms, with 64-byte
messages and 16-byte AD. Produce 22 rows, one per algorithm and direction.
Verify outputs against the C reference and use valid authentication tags for
decryption. Record actual completed operation counts and failures separately.

For each row report mean operation duration, mean board input power, mean
energy per operation and energy per payload bit, together with duration/energy
standard deviations when per-operation measurements are available. For a
batch power measurement, report batch energy divided by the actual operation
count and label it as a batch-derived mean; do not invent per-operation
standard deviations. Compute aggregate throughput as total successful payload
bits divided by total corresponding operation time. Keep idle power and
idle-subtracted energy separate from total board input energy.

LUT count and critical path are implementation properties, not averages over
10,000 calls. Operating clock is common to the timed workload; report any
frequency measurements separately from the timing-closure maximum.

## Implementation and acquisition

`run_all.py` runs reference compilation, a C/RTL full-operation regression,
new routed bitstream generation, programming, ten pilot captures per mode,
and 10,000 verified captures per mode. All builds live under this directory;
initialization dataset bitstreams remain untouched. The benchmark exports
adapter-busy on JA1 and bypasses the initialization hold. Clock remains 10 MHz.
`capture_full.py` loads a fixed input once per mode, then verifies every output
against the C reference. Identical key/nonce/payload repetition is for controlled
performance measurement, not a varying-input side-channel security dataset.
It adjusts record length/decimation from measured full-operation cycles to fit
the CW-Lite buffer. Each record covers the entire busy interval plus margin.
Captures run at the verified host/instrument rate; 500 captures/s is not assumed.

Power, energy and nJ/bit are unmeasured with the selected CW-Lite-only circuit.
A successful RTL timing check is not an independent measurement of maximum
operating frequency. Preserve timing and hierarchical utilization reports for
implementation metrics.

## Metrics

| Metric | Unit | Source / definition |
| --- | --- | --- |
| Slice LUT count | LUTs | Routed Vivado utilization on the exact target part |
| Critical data-path delay | ns | Routed timing report; report clock domain and path endpoints |
| Operating clock | MHz | Actual configured target clock, checked at JA2 |
| Maximum supported clock | MHz | Separate timing-closure search on the same target; not inferred from operating clock |
| Full-operation duration | s | Hardware interval covering initialization, AD, message processing and finalization |
| Throughput | Mbit/s | `8 * plaintext_bytes / duration_s / 1e6` |
| Active board input power | W | Average measured `Vinput(t) * Iinput(t)` over the operation interval |
| Idle board input power | W | Separate measurement with same clocks, supply and measurement settings |
| Operation energy | J | Integral of board input power over the operation interval |
| Energy per bit | nJ/bit | `operation_energy_J * 1e9 / (8 * plaintext_bytes)` |
| Energy above idle | J | Optional separate result: `operation_energy_J - idle_power_W * duration_s` |

Payload bits exclude nonce, associated data and tag. Report their lengths
separately. Zero-length messages have no defined throughput-normalized energy
per payload bit. Keep encryption and decryption as separate measurements.

## Physical measurement boundary

Measure at the Nexys external 5 V input, across the JP3 series shunt, so the
reported quantity includes regulators and other board loads. This is board
input power, not isolated FPGA-core power. Record actual supply voltage,
measured shunt resistance, amplifier gain/offset, instrument scaling and loading.
A nominal resistor-bank value alone is not a current calibration.

For a calibrated DC-coupled differential waveform:

`Iinput(t) = (Vamplifier(t) - Voffset) / (gain * Rshunt)`

Integrate `Vinput(t) * Iinput(t)` over the measured full-operation interval.
CW501 nulling/offset removal must be characterized: a nulled output does not
preserve the DC baseline unless the removed offset is recorded and restored
in the calculation. Use a DC-capable input-power measurement path.

The existing CW-Lite MEASURE acquisition is AC-coupled and supplies normalized
relative samples. Its RMS amplitude cannot replace mean current or be reported
as absolute watts/joules. A DC-capable scope, power analyzer, or calibrated
voltage/current meter is required. A slow meter needs a sustained repeated-workload
measurement with measured operation count and elapsed time, not a single short
operation. Include repetition overhead in the measurement boundary.

## Workload and implementation requirements

Use matching message/AD lengths and input policies for all eleven algorithms,
while retaining native nonce/tag sizes. Selected workload: 64-byte messages and 16-byte associated data. CW-Lite is the selected capture instrument; absolute power/energy remain unmeasured. Benchmark full AEAD calls rather than initialization
alone. The existing dataset firmware deliberately holds for 65,536 cycles after
initialization; remove that experiment-only hold in a separate benchmark build
before using its elapsed time as cipher throughput. Exclude UART input/output
from the hardware operation interval and state that boundary explicitly.

Report core and complete-design LUT counts separately where possible: UART,
control, buffering and clocking contribute substantial overhead. LUTs from the
complete dataset wrapper cannot be labelled cipher-core LUTs. Reuse verified
cryptographic cores, with a distinct full-operation trigger and correctness
checks. Preserve the dataset bitstreams and manifests.

Existing `hardware/flow/vivado_results.csv` targets `xc7a12ticsg325-1L` and must
not be relabelled as results for this Nexys. Maximum clock frequency requires
new implementation evidence on `xc7a100tcsg324-1`.

## Output

`results-template.csv` defines the intended result fields. Blank cells represent
uncollected values, not zeros. Keep raw instrument data, calibration records,
workload counts, timing/utilization reports and build hashes with each run.
Do not fill physical power fields from Vivado estimates.

## Batch run log matching the supplied table

`run-log.csv` is the selected reporting layout: one baseline row and 22 test
rows, each test containing 10,000 operations. This supersedes the earlier
10,000-traces-per-mode acquisition plan. No large capture campaign should be
restarted under that interpretation. The stopped acquisition data are retained.
The new batch-execution firmware remains to be implemented and validated.

For each row with N operations, elapsed time t seconds and 64 payload bytes:

- Mean time per operation (microseconds): `t * 1e6 / N`.
- Throughput (Mbit/s): `N * 64 * 8 / t / 1e6`.
- If calibrated batch energy E in mWh is available, gross energy per operation
  (microjoules): `E * 3.6e6 / N`.
- If a matching measured baseline has energy E0 and duration t0, its scaled
  energy is `E0 * t / t0`. Net energy is `E - E0 * t / t0`.
- Net energy per operation (microjoules): `net_E_mWh * 3.6e6 / N`.
- Net energy per byte (nJ): `net_E_mWh * 3.6e9 / (N * 64)`.
- Net energy per bit (nJ): `net_E_mWh * 3.6e9 / (N * 64 * 8)`.

Retain gross and net energy separately. Negative net estimates indicate
measurement/baseline uncertainty and must not be silently clamped. V-max,
I-max and P-max are peak readings; their product or multiplication by batch
time is not a measurement of integrated batch energy. Missing readings stay
blank, not zero. With CW-Lite only, absolute electrical/energy fields stay
unmeasured. LUT count and timing/frequency implementation results are recorded
once per design and associated with both direction rows.
