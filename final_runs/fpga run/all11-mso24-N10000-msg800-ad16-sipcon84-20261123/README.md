# 800-byte FPGA campaign — all eleven algorithms

Workload: **800-byte messages, 16-byte associated data, 10,000 encryptions
and 10,000 decryptions per algorithm**, nominal 10 MHz. The campaign completed
220,000 accepted per-operation records on 24 November 2026. SipCon64 uses the new 8/4 schedule
in both C and RTL. Other algorithms retain their native nonce/tag sizes.

## Output

`per-operation-results.csv` holds the same metric columns as the previous campaign, with
one operation per row and an operation index. `board_voltage_V` is a single
CH2 sample at the midpoint of that operation's trigger pulse, not an average
across the operation or the campaign. Per-algorithm/direction files are
`<algorithm>/<enc|dec>/readings.csv`.

Current and power are estimates averaged within each individual operation;
energy is integrated over that operation. They assume CW501 gain 10, zero
probe output offset and nominal shunt resistance 0.1 ohm. Gain, zero offset,
resistance and channel delay have not been independently characterized.
The electrical quantities describe whole-board input consumption, not an
isolated FPGA core rail. Conversion assumptions remain in configuration.json.

The scope reads CH1=CW501 output, CH2=board-side supply, CH3=operation gate,
CH4=forwarded clock. All are DC-coupled; CH2/3/4 expect 10× passive probes.
The scope connects through SCPI TCP port 4000 at 192.168.0.100. Requested
sampling is 125 MS/s; actual settings and channel scaling are saved per block.
CH1/CH2 use a 20 MHz bandwidth limit. Batch size is capped at 100 and reduced
for longer operations to stay within the scope's record capacity. No UART
polling occurs while operations are being captured.

## Changes required for 800-byte payloads

The old bitstreams are not used. The frozen 800-byte builds have:

- 1 KiB input and output vectors with up to 256 output words.
- Widened block-adapter positions for message bytes beyond offsets 255/511.
- Input authentication tag at word 240 and output tag at word 200, so tags
  cannot overwrite the 800-byte block payload.
- A distinct BB-v3-800 UART identity to reject old bitstreams.
- An Elephant output-lookback buffer expanded to 1024 bytes and 10-bit
  addressing. Its AD buffer remains 64 bytes; the tested AD size is 16 bytes.

Fresh Vivado reports accompany each newly built bitstream. Resource counts
cover the complete benchmark wrapper and core. Critical path/setup slack are
restricted to synchronous register data paths within the cipher. They do not
constitute a maximum-frequency search. These resource figures should not be
mixed with the old 64-byte wrapper's reports.

## Validation and progress

Before data capture, each core+adapter is simulated against the frozen C
reference for 800-byte encryption, decryption and modified-tag rejection.
The tested-source fingerprint must equal the implemented-source fingerprint.
Hardware setup calls and the last output of every counted batch are checked
against C. Intermediate ciphertexts are not individually read. Every recorded
operation is separately checked for pulse width; batch pulse/completion counts
and summed cycle counters must agree. Scope overloads reject the batch.
Fixed inputs are repeated for performance, not as a nonce-use recommendation.

`status.json` reports acquisition progress; `build/<algorithm>/status.json`
and `validation/<algorithm>/status.json` report preparation progress. Logs and
Vivado reports are retained. `calculation-inputs.csv` preserves per-operation
moments for later scalar gain/offset corrections. Successful full waveforms
are discarded because the requested output is one voltage sample per operation;
raw scout/failure frames were moved to the cleanup archive under messy_version.

Checkpoints support controlled restart without duplicating committed rows.
Rejected or interrupted operations and setup calls are excluded from the
10,000 accepted-record target and logged separately. Put a file named `STOP`
in this campaign directory to stop between batches/builds. Only resume by
explicitly removing that file and restarting the runner.

## Automatic communication recovery

The acquisition process first makes up to three checkpoint-based reconnect
attempts after VISA errors. A separate supervisor watches the process and,
if those attempts are exhausted by a communication timeout/connection loss,
restarts it from committed checkpoints. The first supervisor restart is
immediate after detection (checked every 30 minutes); repeated failures
without progress back off up to 30 seconds. FPGA programming and preflight
checks still take time before acquisition resumes. Recovery events are
recorded in logs/recovery.jsonl and supervision status in supervisor.json.

STOP or DISABLE_AUTO_RESUME prevents supervisor restarts. Correctness,
clipping, missing-trigger, timing or other validation failures require
attention and are not retried by the supervisor. Completed rows are never
counted twice; an interrupted batch may be discarded and repeated.

## Acquisition-size adjustment

After 42,204 accepted records, the scope did not finish an acquisition within
the original six-second deadline on a 7,887,000-point record. The FPGA counters
confirmed all 76 requested operations completed with zero errors. Trigger
settings remained correct; the exact scope-side cause is unconfirmed. The
frame cap was reduced to 2,500,000 points and the completion deadline increased
to 60 seconds (arming: 15 seconds). Batch sizes adapt to the smaller record.
Sampling rate, cipher workload and CSV definitions remain unchanged. The
interrupted transaction is excluded and preserved separately on restart.

## Range-headroom adjustment

After 109,084 accepted records, Grain encryption paused on a scope clipping
flag. No saved channel had ADC-rail samples, and subsequent live flags were
clear; the originating channel and cause remain unconfirmed. The failed
batch stays excluded. On reviewed restart, minimum CH1 scale increases from
0.1 to 0.2 V/div and CH3/CH4 use 2 V/div; CH2 scaling is unchanged. All values
use the per-capture scale factors. New failure metadata preserves individual
channel flags and scope settings to improve diagnosis.

After 131,900 accepted records, SPARKLE decryption paused on a CH2 clipping flag. Saved samples were not at ADC rails; the cause remains unconfirmed. The failed batch is excluded. CH2 range was widened from 0.2 to 0.5 V/div, changing voltage resolution from 8 to 20 mV per ADC step. Existing accepted rows are retained; each capture uses its own scale factors.

## Cleaned final delivery

The combined result file is `per-operation-results.csv` (previously `results.csv`); its contents are unchanged. Pilot data, test scripts, Python caches, obsolete locks/PIDs, interrupted transaction files and raw scout/failed captures were moved outside final_runs to `messy_version/final-runs-cleanup-2026-11-25`. Acquisition and recovery logs, per-block metadata, validation records and Vivado reports are retained for provenance. Historical paths inside logs/manifests record the original capture environment.
