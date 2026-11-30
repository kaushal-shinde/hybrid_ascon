# FPGA UART protocol, version 2

Physical link: 115200 baud, 8 data bits, no parity, one stop bit, no flow
control. The generated target clock is 10 MHz. UART divisor 87 yields about
114943 baud, within 0.3% of nominal. The FPGA synchronizes UART RX before
sampling; received stop bits must be high.

Each request is exactly 10 bytes:

| Offset | Size | Value |
| --- | ---: | --- |
| 0 | 1 | `0xA5` |
| 1 | 1 | Command |
| 2 | 2 | Address/sequence, little-endian |
| 4 | 4 | Payload word, little-endian |
| 8 | 2 | CRC over bytes 0..7, little-endian |

CRC is CRC-16/CCITT-FALSE: polynomial `0x1021`, initial state `0xFFFF`,
non-reflected input/output, no final XOR. A response uses the same format
with magic `0x5A` and status in byte 1: 0 success, 1 CRC failure, 2 busy,
3 invalid command/address. CRC or sequence errors stop collection; the host
does not retry RUN automatically. Reset after a desynchronized exchange.

| Command | Meaning |
| ---: | --- |
| 1 | Write request word at address 0..255; response echoes the word |
| 2 | RUN; address is the 16-bit operation sequence, payload unused; **no success response** |
| 3 | Read result word at address 0..127 |
| 4 | Read information register below |

RUN is accepted only when idle. It waits 64 clock cycles, then pulses adapter
start. No UART response is transmitted at completion. After ADC capture, the
host polls INFO busy, checks sequence/error/cycles, and reads the result.
Sequence is `trace_id mod 65536`; full trace IDs are stored in the dataset.
Only a single operation can be outstanding.

| INFO address | Payload |
| ---: | --- |
| 0 | `0x44530200 OR algorithm_id`, protocol version and algorithm identity |
| 1 | Pending/running flag |
| 2 | Operation cycle counter |
| 3 | Result word count |
| 4 | Last accepted RUN sequence |
| 5 | Adapter error: 0 success, 1 watchdog, 2 length/count, 3 output overflow, 4 authentication/status failure |
| 6 | Target clock nominal frequency, 10000000 Hz |
| 7 | Initialization marker duration, target clock cycles |
| 8 | Post-initialization hold duration, 65536 cycles |

## Request memory

Memory resets to zero. Input writes are prohibited while a RUN is pending
or active. Cores reset per operation, independent of the previous key/state.

### Ascon/SipCon64 block adapter

| Word addresses | Contents |
| --- | --- |
| 0 | Decrypt flag, bit 0 |
| 1 | AD length in bytes, 0..64 |
| 2 | Message/ciphertext length in bytes, 0..256 |
| 4..7 | Key, byte 0 at word 4 bits 7:0 |
| 8..11 | Nonce, same byte convention |
| 16..31 | AD bytes |
| 32..95 | Plaintext on ENC, ciphertext on DEC |
| 96..99 | Expected authentication tag on DEC |

Result bytes 0..message_length-1 contain ciphertext/plaintext. Result bytes
256..271 (words 64..67) contain the computed tag. The fixed result word count
is 68; unused bytes are zero. Decryption tag comparison is performed in the
adapter. Full blocks are followed by an explicit empty terminal block when
the custom interface requires padding.

### LWC stream adapter

| Word addresses | Contents |
| --- | --- |
| 0 | SDI word count, 2..16 |
| 1 | PDI word count, 2..224 |
| 16..31 | Preloaded SDI instruction/header/key words |
| 32..255 | Preloaded PDI instruction/header/nonce/AD/data/tag words |

SDI is replayed first, then PDI; DO is accepted throughout PDI replay. The
adapter respects ready/valid and records every output word until DO last.
Results are the raw output stream: data segment, optional ENC tag segment,
and success/failure status. The host parses lengths and verifies complete
outputs against C. These repository cores place data byte 0 in bits 7:0 of
a bus word; header fields keep the LWC instruction/segment bit positions.
Elephant's message buffering is limited to 64 bytes and is checked by the
host before hardware communication.

The 20,000,000-cycle watchdog bounds execution. Adapter error values and
output validity must be checked together; a failed operation's result buffer
must never be accepted as an authenticated record.

## Initialization observation and capture hold

JA1 follows the core's `init_trace` output. See `host/initialization.py` and the
README for per-core boundaries. `busy` remains asserted through the complete
operation, including the post-initialization pause; it is not the trigger.
The gate prevents AD/message handshakes until 65,536 cycles after marker fall.
All operations subsequently complete and their outputs are verified as before.
The host rejects version-1 bitstreams and never appends initialization records
to a whole-operation dataset. INIT duration is separate from total cycle count.
