# FPGA batch run log

64-byte messages, 16-byte AD; one row per 10,000-operation batch. “Unmeasured” is not zero.

| Algorithm | Mode | Operations (N) | Batch time (s) | Run energy (mWh) | V-max (V) | I-max (A) | W-max (W) | Energy / operation (uJ) | Energy / byte (nJ) | Energy / bit (nJ) | Time / operation (us) | Throughput (Mbit/s) | Design LUTs | Core path (ns) | Operating clock (MHz) | Measured clock (MHz) | Maximum clock (MHz) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ascon | enc | 10000 | 0.088006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 8.801 | 58.178 | 7024 | 6.434 | 10.000 | 10.000 | Unmeasured |
| ascon | dec | 10000 | 0.088006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 8.801 | 58.178 | 7024 | 6.434 | 10.000 | 10.000 | Unmeasured |
| elephant | enc | 10000 | 0.976006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 97.601 | 5.246 | 16605 | 23.709 | 10.000 | 10.000 | Unmeasured |
| elephant | dec | 10000 | 0.976006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 97.601 | 5.246 | 16605 | 23.709 | 10.000 | 10.000 | Unmeasured |
| giftcofb | enc | 10000 | 0.333006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 33.301 | 15.375 | 13102 | 14.707 | 10.000 | 10.000 | Unmeasured |
| giftcofb | dec | 10000 | 0.338006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 33.801 | 15.148 | 13102 | 14.707 | 10.000 | 10.000 | Unmeasured |
| grain | enc | 10000 | 1.931006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 193.101 | 2.651 | 12239 | 6.986 | 10.000 | 10.000 | Unmeasured |
| grain | dec | 10000 | 1.934006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 193.401 | 2.647 | 12239 | 6.986 | 10.000 | 10.000 | Unmeasured |
| isap | enc | 10000 | 0.758006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 75.801 | 6.755 | 14154 | 13.158 | 10.000 | 10.000 | Unmeasured |
| isap | dec | 10000 | 0.758006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 75.801 | 6.755 | 14154 | 13.158 | 10.000 | 10.000 | Unmeasured |
| photonbeetle | enc | 10000 | 0.146006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 14.601 | 35.067 | 13674 | 12.201 | 10.000 | 10.000 | Unmeasured |
| photonbeetle | dec | 10000 | 0.146006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 14.601 | 35.067 | 13674 | 12.201 | 10.000 | 10.000 | Unmeasured |
| romulus | enc | 10000 | 0.282006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 28.201 | 18.156 | 13311 | 10.719 | 10.000 | 10.000 | Unmeasured |
| romulus | dec | 10000 | 0.282006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 28.201 | 18.156 | 13311 | 10.719 | 10.000 | 10.000 | Unmeasured |
| sipcon64 | enc | 10000 | 0.107006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 10.701 | 47.848 | 6560 | 9.609 | 10.000 | 10.000 | Unmeasured |
| sipcon64 | dec | 10000 | 0.107006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 10.701 | 47.848 | 6560 | 9.609 | 10.000 | 10.000 | Unmeasured |
| sparkle | enc | 10000 | 0.110006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 11.001 | 46.543 | 14166 | 18.771 | 10.000 | 10.000 | Unmeasured |
| sparkle | dec | 10000 | 0.110006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 11.001 | 46.543 | 14166 | 18.771 | 10.000 | 10.000 | Unmeasured |
| tinyjambu | enc | 10000 | 0.845006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 84.501 | 6.059 | 12163 | 5.894 | 10.000 | 10.000 | Unmeasured |
| tinyjambu | dec | 10000 | 0.845006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 84.501 | 6.059 | 12163 | 5.894 | 10.000 | 10.000 | Unmeasured |
| xoodyak | enc | 10000 | 0.156006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 15.601 | 32.819 | 13346 | 12.011 | 10.000 | 10.000 | Unmeasured |
| xoodyak | dec | 10000 | 0.161006 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | 16.101 | 31.800 | 13346 | 12.011 | 10.000 | 10.000 | Unmeasured |

Voltage and current columns are peak-reading placeholders. Absolute voltage/current, power and energy were not acquired with CW-Lite. They remain blank in the CSV and marked Unmeasured in this table and workbook.

Core path is the data-path delay of the worst-slack register-to-register setup path with both endpoints inside core/, extracted from each existing routed checkpoint. It excludes the shared forwarded-clock output and asynchronous reset/recovery paths. Endpoint names are in the CSV; per-core reports are beside it. These are paths in designs implemented at 10 MHz, not a maximum-frequency search.

Correction: the original 4.028 ns value was the shared clock_forward/C to reference_clk output path. It is retained under clock_forward_path_ns in the CSV and is not cipher delay.

Design LUTs include the complete benchmark wrapper. Batch time includes local restart gaps and excludes UART. Power, energy, nJ/bit and maximum frequency are unmeasured.
