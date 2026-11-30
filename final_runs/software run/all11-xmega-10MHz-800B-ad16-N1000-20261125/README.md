# All-eleven XMEGA software campaign — 800 bytes, 10 MHz

Requested workload: **1,000 encryptions and 1,000 decryptions for each of 11 algorithms** (22,000 target records). Message 800 bytes, AD 16 bytes. CW308T-XMEGA on CW308 UFO, with CW-Lite generating a configured 10 MHz clock and providing PDI/UART. SipCon64 uses the frozen latest C implementation: outer 8, inner 4 rounds. Native nonce/tag lengths are retained for the other algorithms.

## Results and status

- `status.json`: live state and accepted count. `preflight` is validation, not counted acquisition.
- `<algorithm>/<enc|dec>/per-operation-results.csv`: every accepted operation, including one midpoint voltage sample per operation; no averaging across operations.
- `<algorithm>/<enc|dec>/capture-metadata.jsonl`: scope preambles, scaling and integration moments for each accepted operation.
- `build-summary.json`, `build/<algorithm>/`: measured build-section sizes, firmware HEX/ELF, compiler commands, stack-usage diagnostics and logs.
- `references/`, `source-hashes.json`: frozen C sources and host oracles. TinyJAMBU's intended 32-bit unsigned state words explicitly use uint32_t for AVR portability. Grain message bits are packed into msg_len+1 bytes instead of 8*msg_len+1 bytes so the 800-byte workload fits SRAM. Original-vs-packed host equivalence was verified for seven lengths, including 800 bytes; see grain-packing-validation.json. Host reference outputs are regenerated from the same corrected sources.
- `preflight/`: target correctness and memory-fit checks per firmware. All eleven must pass before counted measurements begin.
- `acquisition.log`: programming verification, progress and failures.

Each firmware is programmed and verified by flash readback. Preflight compares a full 800-byte ciphertext plus native tag with the host C oracle, then checks encryption/decryption output lengths and 32-bit FNV-1a hashes. Every counted output is checked by length, return status and FNV-1a hash against the reference; this is a checksum comparison, not a byte-for-byte readback of every intermediate result. Preflight operations, boot-time encryption, serial transfers, stack painting/scanning and hashing are excluded from the requested counts and operation gate. Fixed key/nonce/message/AD inputs are repeated for performance testing only.

## Timing, memory and electrical interpretation

MSO24 CH3 measures the complete crypto-function GPIO interval, including crypto initialization/finalization. A cascaded hardware timer provides an independent interval consistency check, with small harness overhead. Cycles are derived from GPIO duration and the configured 10 MHz clock; this is not an independent clock-frequency measurement. The scope uses up to 1 MS/s and 2 million samples/channel, adapting downward in sample rate for long operations; actual per-capture intervals are preserved. This captures DC consumption and operation envelopes; it does not resolve all instruction-level current transients. ADC timing resolution and channel quantization constrain precision.

CH1 is DC-configured CW501 output; CH2 is target-side supply; CH3 is trigger. All are DC coupled and 1 Mohm. CH1 external attenuation 1; CH2/3 passive probes must be physically set to 10x. CH1/2 use 20 MHz bandwidth limit. Current, power and energy are **estimates**, using nominal target shunt 51 ohm, nominal CW501 gain 10 and assumed zero output offset. Actual resistance, gain, offset, probe linearity and channel deskew have not been independently characterized. CH1 uses 2 V/div (80 mV ADC steps), CH2 1 V/div (40 mV steps). Electrical values describe the monitored target supply path, not total USB/UFO input power. Power is mean simultaneous V(t)*I(t); energy is integrated over each operation gate.

Flash and static RAM include the UART/timer harness and test buffers. Static RAM excludes stack. Runtime stack watermark fills the reserved upper 2 KiB stack region with 0xA7, excluding a 32-byte live-stack guard; the AVR allocator is bounded below that 2 KiB region, then scans after the crypto call; the reported high-water footprint includes the harness and has the usual sentinel-collision limitation. Static compiler .su sizes are separate diagnostics. A 128-byte RAM margin is required during preflight. Heap usage is not included in the static-RAM or stack columns. Grain dynamically allocates message/work buffers within the bounded heap; report static RAM, stack and dynamic allocation separately when discussing memory.

## Recovery and control

Place `STOP` in this directory to stop between operations. Successful CSV rows are fsynced and retained on restart; failed operations are excluded. Network/VISA and scope-readiness timeout errors reconnect and reprogram from saved row counts after 30 seconds. Correctness, voltage, clipping, trigger or clock validation failures stop for diagnosis rather than accepting invalid data. Full waveforms are retained for operations acquired after waveform storage was enabled; earlier operations only have compact scalars and scope metadata. This is a long software campaign; do not infer its duration from FPGA timing.

## Timing preflight completed

All eleven 800-byte encrypt/decrypt preflights passed on the target. `timing-estimates.csv` extrapolates one validated timer sample per direction to 10,000 operations each; these are crypto-only estimates, excluding scope/UART/verification overhead. The total lower-bound execution estimate is approximately 319.94 hours (13.33 days). Counted acquisition began with Ascon. Its initial recorded wall rate was about 2 seconds per operation, substantially longer than its 0.138-second crypto gate.

## Five-hour limit per direction

As authorized on 25 November 2026, each algorithm gets a separate **five-hour active collection budget for encryption and five hours for decryption**, stopping earlier at 1,000 accepted operations. Budgets start after programming/preflight, persist across checkpoint restarts, and exclude user-paused time and reconnect setup. An operation already in flight may finish slightly beyond the deadline; its valid reading is saved before advancing. A time-limited phase stays terminal on subsequent restarts. The campaign can finish below 22,000 target records, with state `complete_with_time_limits`; these partial counts must be retained in summaries. `phase-budget.json` in each mode folder records elapsed active seconds and completion reason. The 45 earlier Ascon encryption readings are retained; the new five-hour budget starts on this resume, since earlier phase time was not checkpointed.

## Background monitoring

The independent monitor checks process health and refreshes the combined CSV/summary workbook every 30 minutes. Known network/VISA/scope readiness failures and unexpected process exits are restarted from durable CSV rows when the process is dead. The runner itself retries communication failures after 30 seconds. STOP/DISABLE_AUTO_RESUME prevents restarts. Correctness, voltage, clipping, trigger and clock validation failures require diagnosis and are never bypassed. `monitor.json` records health-check time and `recovery-events.jsonl` records monitor restarts. Five-hour direction budgets remain persistent across recovery.

## Operation target reduced to 1,000 per direction

At the user's request on 25 November 2026, acquisition paused cleanly and the target changed from 10,000 to 1,000 operations per direction. The five-hour limit per direction and all hardware/workload settings remain. Ascon already had 8,802 encryption and 4,532 decryption rows; all are preserved, and both Ascon phases now meet the reduced target and will be skipped. Other directions aim for 1,000 records or their five-hour limit. Status `accepted_total` counts every retained row, while `accepted_toward_target` caps each direction at 1,000 to show progress toward the new 22,000 target. Ascon summary means still use all retained rows, with actual sample counts displayed; use the first 1,000 rows per direction for an equal-size comparison. Earlier timing text describes the former 10,000-per-direction request.

## Full waveform storage enabled

On user request, full successful captures are now saved under `<algorithm>/<mode>/traces/trace-<operation_index:06d>.npz`. Each file preserves all samples from CH1, CH2 and CH3 as signed 8-bit raw ADC arrays plus `metadata_json` with channel preambles and operation/gate details. Voltage reconstruction: `(raw-yoff)*ymult+yzero`. Time reconstruction: `xzero+(sample_index-ptoff)*dt`. Compressed storage is lossless. Files are written atomically and fsynced before committing the accepted CSV row. Capture metadata links each retained trace. Earlier Ascon and initial SipCon64 captures were discarded and cannot be recovered; the exact start counts are in configuration.json.

On 26 November, capture sizing was corrected after GIFT-COFB setup was rejected before issuing an operation. MSO24 had quantized the requested rate to 250 kS/s, giving only 8 seconds for an approximately 8.37-second required record. The runner now uses actual rate readback to choose record size, adds a 10% point margin and tries a lower rate if the quantized span is insufficient. The complete-span check remains enabled.
