# Selected experiment: autonomous FPGA batches

For each of eleven algorithms run 10,000 encryptions and 10,000 decryptions
locally on the Nexys A7-100T. Payload is 64 bytes, AD is 16 bytes. Produce 22
batch rows, not 220,000 trace records. No ADC trace acquisition is required.
CW-Lite reads the exported target-clock reference. Absolute power, voltage,
current and energy remain unmeasured.

`prepare_batch.py` generates a separate zero-hold, full-operation design under
`batch/build/`. UART opcode 5 accepts the operation count; the FPGA repeats the
loaded request without host communication between operations. Protocol BB-v1
is distinct from initialization and full-operation capture firmware. The
controller counts completed operations and errors, sums adapter-operation
cycles in 64 bits, and measures total batch cycles including local re-start
gaps. It aborts on an operation error. UART polling is outside those timings.

`test_batch.py` tests exact 10,000-start behavior, cycle sums, error abort,
zero-count rejection and CRC responses using the real controller/UART RTL.
`simulate_full.py` cross-checks each core/adapter with the C reference including
encryption, decryption, 64-byte payload/16-byte AD, other boundary lengths and
bad tags. `run_batch_all.py` performs those regressions, builds/programs each
batch design, and invokes `run_batch.py`.

For each direction the hardware run verifies a single operation against C,
then a ten-operation batch, then a 10,000-operation batch. The batch count must
be exactly 10,000, errors zero, and summed operation cycles must equal 10,000
times the preflight cycle count. Final ciphertext/plaintext and applicable tag
are checked against C. Intermediate outputs are not read back; each completion
and core error is counted in hardware. All operations use the same inputs as
a deterministic performance workload, not as secure nonce usage or a new
side-channel dataset.

`run-log.csv` and `run-log.md` in the campaign directory are updated after each
completed direction. Time taken is hardware batch cycles / nominal 10 MHz;
pure summed operation time is recorded separately. Average time is batch time
/ N, throughput is N * 512 / batch time, converted to Mbit/s. Frequency-counter
readback is also saved. A nominal clock is not a measured maximum frequency.

Routed LUT count describes the complete benchmark wrapper. The corrected
critical-path column reports the worst-slack register-to-register setup
path inside the cipher core, excluding the clock output and reset paths. Hierarchical utilization and timing
reports remain in the build directory. Maximum operating frequency needs a
separate timing-closure search and stays blank until then. Energy fields stay
blank, not zero. A baseline busy-loop measurement is not yet implemented or
claimed; no baseline subtraction is performed without measured energy.
