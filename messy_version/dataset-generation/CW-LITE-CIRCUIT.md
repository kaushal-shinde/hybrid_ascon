# Current circuit: CW-Lite capture and Nexys A7-100T target

This setup uses the CW1173 ChipWhisperer-Lite as the digitizer, CW501 as the
differential amplifier, CW503 as its supply, and Nexys as the independently
powered FPGA target. Confirm the capture-board model before using this pinout.
Power off and disconnect USB before rewiring. No oscilloscope connection is needed.

```text
Regulated 5 V -> Nexys J13
JP3 WALL ---- nominal 0.1 ohm shunt ---- JP3 CENTRE -> board
     |                                      |
 CW501 IN+                              CW501 IN-
               CW503 +/-8 V -> CW501 power
CW501 OUTPUT -- SMA cable --> CW-Lite MEASURE SMA
Nexys JA1 ------------------> CW-Lite TIO4, header pin 16 (trigger)
Nexys JA2 ------------------> CW-Lite HS1,  header pin 4  (10 MHz clock)
Nexys J12 GND --------------> CW-Lite GND,  header pin 2
Nexys J6 PROG/UART -- USB --> PC
CW-Lite USB --------------- > PC
```

Remove the JP3 jumper cap; only WALL and CENTRE are bridged by the shunt.
The third JP3 terminal remains unused. The installed shunt is nominally ten
1-ohm resistors in parallel; its resistance and high-frequency response are
not calibrated. Keep leads short. Neither shunt terminal is a ground connection.

Use the header's pin-1 marking to establish orientation. Leave CW-Lite HS2,
VREF, power outputs, and unused digital signals disconnected. Do not connect
CW-Lite power outputs to the externally powered Nexys. Use MEASURE, not GLITCH.
The existing bitstream drives JA1 initialization trigger and JA2 reference clock;
CW-Lite must not drive these FPGA outputs. FPGA UART remains through J6, not TIO1/2.

## Acquisition behavior

The core runs at 10 MHz. `extclk_x4` locks the ADC to JA2 at approximately
40 MS/s (25 ns/sample). Six thousand samples span 150 us; Ascon's 14-cycle
initialization spans about 1.4 us, or 56 samples. The remainder is the held idle
tail, not additional initialization. The default CW-Lite window requires the
whole initialization plus margin; longer algorithms may need more samples or
an explicitly documented `--window prefix` experiment.

CW-Lite returns normalized ADC values, not calibrated shunt volts or watts.
Its AC-coupled input removes the DC component; it does not cure amplifier
saturation or measurement pickup. CW501 has nominal 10x gain. Preserve that as
provenance, not as an absolute current calibration. Start at 0 dB capture gain,
inspect the raw range and only then raise gain. Clock lock, frequency, clipping,
output correctness, and initialization coverage are checked by the collector.
No automatic gain changes occur within a dataset.

## Ten-trace pilot

Run from the repository root with the target powered and programmed with
`build/fpga/ascon/dataset.bit`. If it has lost power, reload via `fpga/program.tcl`
using Vivado before capture. The current Ascon bitstream needs no circuit-specific rebuild.

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py \
  --backend cw-lite --algorithm ascon \
  --port /dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0 \
  --mode enc --traces 10 --chunk-size 2 --message-bytes 4 --ad-bytes 4 \
  --samples 6000 --decimate 1 --gain-db 0 --window full \
  --shunt-ohms 0.1 --probe-gain 10 \
  --notes 'CW501 output to MEASURE; JA1 to TIO4; JA2 to HS1; nominal uncalibrated 0.1 ohm shunt' \
  --out dataset-generation/runs/ascon-cwlite-pilot-01

python3 dataset-generation/host/preview_dataset.py \
  dataset-generation/runs/ascon-cwlite-pilot-01/ascon/enc \
  dataset-generation/runs/ascon-cwlite-pilot-01/trace-preview.png
```

Choose a new output folder when changing gain, wiring, or collector code.
Keep the previous MSO24 datasets intact. This pilot does not start the full
2.2-million-trace campaign. Only Ascon currently has a completed bitstream;
other algorithms still need builds and physical pilots. `config/campaign.json`
is a reference profile, not automatically loaded by the CLI; its full window requires initialization coverage for each algorithm.

Manufacturer references:
- [CW-Lite specifications](https://chipwhisperer.readthedocs.io/en/v6.0.0b/Capture/ChipWhisperer-Lite.html)
- [20-pin connector](https://chipwhisperer.readthedocs.io/en/v6.0.0b/Capture/20-pin-connector.html)
- [CW501 differential probe](https://chipwhisperer.readthedocs.io/en/latest/Tools/CW501%20Differential%20Probe.html)

## Website numbers selected for this circuit

The user selected the **unprotected FPGA reference**, `ascon_hw_unprotected.h5`,
not the STM32F4/CW-Lite reference (772 samples). Source:
https://zenodo.org/records/10229484

| Parameter | Website unprotected FPGA | Current Nexys/CW-Lite |
| --- | --- | --- |
| Plaintext / associated data | 4 / 4 bytes | 4 / 4 bytes |
| Ascon key / nonce / tag | 16 / 16 / 16 bytes | 16 / 16 / 16 bytes |
| Ciphertext | 4 bytes | 4 bytes |
| Random-key traces | 100,000 | 100,000 per algorithm |
| Fixed-key traces | 100,000 | 100,000 per algorithm |
| Samples per trace | 6,000 | 6,000 |
| ADC sampling | 500 MS/s | 40 MS/s, synchronous |
| Record duration | 12 us | 150 us |
| Target | SAKURA-G Spartan-6 | Nexys A7 Artix-7 |
| Capture device | LeCroy WaveRunner 610Zi | ChipWhisperer-Lite |

The CLI already defaults to 4-byte plaintext/AD, 6,000 samples, split key groups
and 200,000 total traces per algorithm. A 10-trace pilot instead has five random
and five fixed-key rows. No full campaign starts by updating configuration.
Only Ascon matches these native key/nonce/tag sizes; other algorithms retain
their specified native lengths. The website does not describe an eleven-cipher
campaign. Its original Ascon version, first-round leakage labels, FPGA layout
and analog response are not reproduced by these numeric settings. No upsampling
is used to claim 500 MS/s equivalence. A 150-us record includes held idle time;
it does not mean initialization takes 150 us.
