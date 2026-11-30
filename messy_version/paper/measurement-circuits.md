# Measurement circuits and connections

This file consolidates the measurement wiring documented in this repository.
Diagrams show functional connections rather than physical connector orientation.
Connection tables give the pin assignments. Run manifests take precedence over
older README defaults when identifying the setup used for a particular reading.

## Setup index

| Setup | Target and instrument | Evidence available |
| --- | --- | --- |
| 1. Embedded power traces | ESP32-C6 + ChipWhisperer-Lite | Recorded enc/dec traces for eleven algorithms in `chipwhisperer/results_10000_1500B/` |
| 2. FPGA input-shunt traces | Nexys A7-100T + CW501 + CW-Lite | Ascon manifests, sessions and trace chunks in the two `final-cwlite-nine*20261108` run directories |
| 3. FPGA electromagnetic traces | Nexys A7-100T + CW505 + CW502 + CW-Lite | Ascon exploratory captures and a 1,000-trace run in `em-dataset-generation/runs/` |
| 4. Oscilloscope alternative | Nexys A7-100T + CW501 + Tektronix MSO24 | Wiring and USB/LAN procedures documented; completed dataset not found in the available run directories |
| 5. USB input-power meter | ESP32-C6 + inline USB meter | Wiring procedure documented; stored meter-reading sheet has no numerical readings |

A campaign name or requested trace count does not establish that all algorithms
or traces were collected. These diagrams do not imply that the different setups
were connected simultaneously.

## 1. ESP32-C6 power-trace circuit

The ESP32-C6 runs the eleven AEAD implementations. A nominal 1-ohm resistor is
placed across the opened J5 supply connection. CW-Lite measures the module-side
supply relative to ground; this is not a differential measurement across J5.

```text
PC USB ----------------------> ESP32-C6-DevKitC-1 USB
                                     |
                              board 3.3 V supply
                                     |
                                J5 pin A
                                     |
                               [ 1 ohm shunt ]
                                     |
                                J5 pin B ---------> ESP32-C6 module supply
                                     |
                                     +------------> CW-Lite MEASURE SMA centre

ESP32-C6 GND -------------------------------------> MEASURE SMA shield
       +------------------------------------------> CW-Lite 20-pin GND (pin 2)
ESP32-C6 GPIO2 ------------------------------------> CW-Lite TIO4 (pin 16)
PC USB -------------------------------------------> CW-Lite USB
```

| From | To | Purpose |
| --- | --- | --- |
| J5 pin A | J5 pin B through nominal 1 ohm | Series supply shunt |
| J5 pin B, module side | CW-Lite MEASURE SMA centre | Supply fluctuation signal |
| ESP32-C6 GND | MEASURE SMA shield | Analog reference |
| ESP32-C6 GND | CW-Lite header pin 2; documented alternatives 17/19 | Digital reference |
| GPIO2 | CW-Lite header pin 16, TIO4 | Trigger around each encryption/decryption call |
| ESP32 USB port | PC USB | Target supply and command/data connection |
| CW-Lite USB | PC USB | Capture control and trace transfer |

CW-Lite header +3.3 V pins 3/18 are unconnected. The target is powered by its
own USB connection. No CW501 or CW502 is specified for this setup. The capture
script does not configure an external target-clock connection; do not copy the
Nexys JA2-to-HS1 connection into this circuit.

**Recorded readings:** `chipwhisperer/results_10000_1500B/summary.csv` records
10,000 traces per algorithm/direction with 1,500-byte messages. Raw traces are
stored in the adjacent NPZ files. Values are relative ADC samples, not calibrated
current, watts or joules. CPU cycle counts come from the target firmware.

Sources: [ESP32 capture wiring](../chipwhisperer/README.md),
[capture script](../chipwhisperer/bench/capture.py),
[recorded summary](../chipwhisperer/results_10000_1500B/summary.csv).

## 2. Nexys A7 input-shunt circuit with CW-Lite

A nominal 0.1-ohm shunt replaces the WALL-to-CENTRE jumper at JP3. The documented
resistor bank consists of ten 1-ohm resistors in parallel. CW501 senses the
voltage difference across the shunt; CW-Lite digitizes its amplified output.

```text
Regulated 5 V (+) ---> Nexys J13 ---> JP3 WALL (A)
                                          |
                                    [ 0.1 ohm nominal ]
                                          |
                                    JP3 CENTRE (B) ---> regulators ---> FPGA

JP3 WALL (A) ----------------------> CW501 IN+
JP3 CENTRE (B) --------------------> CW501 IN-
CW503 +/-8 V probe supply ---------> CW501 power connector
CW501 OUTPUT -------- SMA ---------> CW-Lite MEASURE SMA

Nexys JA1 / FPGA C17 --------------> CW-Lite TIO4, header pin 16
Nexys JA2 / FPGA D18 --------------> CW-Lite HS1, header pin 4
Nexys J12 GND ---------------------> CW-Lite GND, header pin 2
Nexys J6 PROG/UART ---- USB --------> PC
CW-Lite USB ----------------------> PC
Regulated supply return ----------> Nexys power return via J13
```

| From | To | Purpose |
| --- | --- | --- |
| Regulated 5 V supply | Nexys J13 | Independent board power |
| JP3 WALL | JP3 CENTRE through nominal 0.1 ohm | Board input-current sensing |
| JP3 WALL, supply side | CW501 IN+ | Positive differential sense |
| JP3 CENTRE, board side | CW501 IN− | Negative differential sense |
| CW503 ±8 V output | CW501 power connector | Differential amplifier supply |
| CW501 output | CW-Lite MEASURE SMA | Amplified leakage waveform |
| JA1 / C17 | TIO4 / pin 16 | Initialization trigger |
| JA2 / D18 | HS1 / pin 4 | Exported 10 MHz target reference |
| J12 GND | CW-Lite GND / pin 2 | Shared digital reference |
| J6 PROG/UART | PC USB | Programming and UART communication |
| CW-Lite USB | PC USB | Capture control and data |

JP3's USB-source terminal is unused. CW501 IN− connects to the board side of
the shunt, not to ground. Both shunt terminals are on the positive supply path.
CW-Lite HS2, VREF, target power outputs, GLITCH and unused TIO signals remain
unconnected. JA1 and JA2 are FPGA outputs; the capture device must not drive them.

**Recorded configuration:** the fixed-key Ascon manifest specifies 10 MHz target
clock, nominal 40 MS/s synchronous sampling (`extclk_x4`), 6,000 samples,
initialization capture, 4-byte message and AD, nominal CW501 gain 10, and
requested capture gain 0 dB. One recorded session reports 40,001,667 samples/s
and −0.0546875 dB actual capture gain. A nominal record spans 150 microseconds.
The manifest requests 100,000 fixed-key traces; it does not by itself certify
completion of that count.

The shunt precedes the regulators, so this measures whole-board input-current
fluctuations. CW-Lite samples are normalized relative ADC values; shunt
resistance, amplifier response and absolute current/energy are not calibrated.

Sources: [circuit notes](../dataset-generation/CW-LITE-CIRCUIT.md),
[FPGA pin constraints](../dataset-generation/fpga/constraints/nexys-a7-100t.xdc),
[fixed-key Ascon manifest](../dataset-generation/runs/final-cwlite-nine-fixed100k-20261108/ascon/enc/manifest.json),
[session records](../dataset-generation/runs/final-cwlite-nine-fixed100k-20261108/ascon/enc/sessions.jsonl).

## 3. Nexys A7 electromagnetic circuit with CW505 and CW502

This uses magnetic pickup above the FPGA instead of sensing across the JP3
shunt. The run setup records CW505 through a powered CW502 into MEASURE.

```text
Regulated 5 V ---> Nexys J13 ---> JP3 WALL jumper ---> board ---> Artix-7
                                                                    ))
                                                            magnetic field
                                                                    ))
                                                              CW505 loop
                                                                    |
                                                                   SMA
                                                                    |
                                                               CW502 INPUT
CW503 3.3 V supply ------------------------------------------> CW502 power
                                                               CW502 OUTPUT
                                                                    |
                                                                   SMA
                                                                    |
                                                            CW-Lite MEASURE

Nexys JA1 / C17 ---------------------------------------------> TIO4 / pin 16
Nexys JA2 / D18 ---------------------------------------------> HS1 / pin 4
Nexys J12 GND -----------------------------------------------> GND / pin 2
Nexys J6 USB ------------------------------------------------> PC USB
CW-Lite USB -------------------------------------------------> PC USB
```

| From | To | Purpose |
| --- | --- | --- |
| CW505 sensing loop | Above Artix-7 package, without electrical contact | Magnetic pickup |
| CW505 SMA | CW502 INPUT | Probe signal |
| CW502 OUTPUT | CW-Lite MEASURE SMA | Amplified EM waveform |
| CW503 3.3 V output | CW502 power connector, matching polarity | Amplifier supply |
| JA1 / C17 | CW-Lite TIO4 / pin 16 | Initialization trigger |
| JA2 / D18 | CW-Lite HS1 / pin 4 | 10 MHz clock reference |
| J12 GND | CW-Lite GND / pin 2 | Digital reference |
| Nexys J6 and CW-Lite USB | Separate PC USB connections | Commands and trace transfer |
| Regulated 5 V | Nexys J13 | Target power |

For the documented EM-only arrangement, restore the original JP3 WALL jumper
and remove the shunt bank with power disconnected. CW501 is outside this
analog path. CW505 is passive; CW502 takes 3.0–3.6 V, not CW501's ±8 V supply.
Leave HS2, capture-board power outputs and GLITCH unconnected.

**Recorded readings:** `ascon-em-single-01` through `-05` contain exploratory
Ascon captures; `ascon-em-fixed-1000-01` contains ten NPZ chunks. Its setup
requests 1,000 fixed-key captures at 10 MHz, nominal 40 MS/s, 6,000 samples,
0 dB capture gain and nominal 20 dB CW502 gain. Exact probe location, height
and orientation are explicitly unspecified in the setup records. The diagram
therefore does not establish a reproducible probe position. Values are relative
ADC units, not calibrated magnetic-field strength or power.

Sources: [EM wiring notes](../em-dataset-generation/README.md),
[recorded EM setup](../em-dataset-generation/runs/ascon-em-fixed-1000-01/em-setup.json),
[EM manifest](../em-dataset-generation/runs/ascon-em-fixed-1000-01/ascon/enc/manifest.json).

## 4. Nexys A7 shunt circuit with Tektronix MSO24

The positive-supply shunt and CW501 connections are the same as setup 2.
The MSO24 replaces CW-Lite as digitizer and uses its own sampling timebase.

```text
5 V ---> J13 ---> JP3 WALL ---[ nominal 0.1 ohm ]--- JP3 CENTRE ---> board
                     |                                  |
                 CW501 IN+                          CW501 IN-
                     +-------------- CW501 -------------+
CW503 +/-8 V -----------------------> CW501 power
CW501 OUTPUT ---- SMA-to-BNC -------> MSO24 CH1 (leakage)
Nexys JA1 / C17 ---- voltage probe -> MSO24 CH2 (trigger)
Nexys J12 GND ----------------------> CH2 probe ground
Nexys J6 USB ----------------------> PC USB

Instrument-control alternatives:
  MSO24 USB DEVICE port -----------> PC USB
  OR
  MSO24 LAN ---- router LAN -------- PC LAN
```

| From | To | Purpose |
| --- | --- | --- |
| Shunt supply/board ends | CW501 IN+ / IN− | Differential sense, as in setup 2 |
| CW503 ±8 V | CW501 power | Probe supply |
| CW501 output | MSO24 CH1, SMA-to-BNC | Leakage input |
| JA1 / C17 | MSO24 CH2 voltage probe | Rising-edge trigger |
| J12 GND | CH2 probe ground | Trigger reference |
| Nexys J6 USB | PC USB | FPGA programming/UART |
| MSO24 device USB, or LAN through router | PC | Instrument control and waveform transfer |

JA2 is not needed for this internally clocked acquisition. The documented LAN
example uses scope `192.168.0.103`, PC `192.168.0.102`, router `192.168.0.1`
and TCP socket port 4000; these are historical settings, not fixed addresses.
CH2 attenuation must match the attached probe. CH1 termination and physical
loading must follow the actual CW501 setup.

**Acquisition evidence:** older procedures request 500 MS/s and 6,000 points,
but the USB guide records that the tested firmware returned 625 MS/s and
7,500 points for a 12-microsecond window. These are different profiles. No
MSO24 dataset is present in the available run directories, so this file does
not assign either profile to a completed experiment. A pilot name visible in
an IDE tab alone is insufficient to establish its settings or readings.

Sources: [USB wiring and sampling observations](../dataset-generation/MSO24-USB.md),
[Ethernet transport](../dataset-generation/MSO24-ETHERNET.md).

## 5. ESP32-C6 USB-meter circuit

```text
PC USB ---> inline USB power meter ---> ESP32-C6 port marked USB
              |                               |
              +--- displayed V, A, W           +--- benchmark firmware

USB data must pass through the meter so PC commands still reach the target.
```

| From | To | Purpose |
| --- | --- | --- |
| PC USB | Meter upstream/input | Supply and USB data |
| Meter downstream/output | ESP32-C6 USB port | Board input power and command connection |
| Meter display | Manually entered reading sheet | Idle, busy, encryption and decryption readings |

This measures board USB input power, including board overhead. It is separate
from the high-bandwidth J5 trace circuit and does not require CW-Lite. Meter
model and resolution are not specified in the available wiring notes. The
stored `meter_readings.csv` has blank voltage/current/power cells; do not
report its template rows as measurements. The populated cycle-count results
are target timer readings, not meter measurements.

Sources: [meter procedure](../embedded/README.md),
[reading sheet](../embedded/results/meter_readings.csv),
[cycle readings](../embedded/results/cycles_esp32c6.csv).

## Connection conventions

Identify physical headers from their pin-1 marking rather than from the order
shown in these drawings. Disconnect supplies and USB before changing shunts or
power wiring. In the Nexys high-side circuits, neither shunt terminal is ground;
probe ground goes to board ground. Keep the three amplifier paths distinct:
CW501 uses its ±8 V probe supply, CW502 uses approximately 3.3 V, and CW505 is
passive. All diagrams above document separate measurement configurations.

FPGA/ASIC synthesis power reports and native software profiling require no
additional laboratory measurement circuit; their results come from the tool
flows documented in `hardware/` and `software/`.
