# Paper-method RMS estimates — not measured consumption

64-byte payload; 16-byte AD. Ten separately triggered captures per direction. These are RMS-based calculations using assumed ADC scale, gain, shunt and supply values. DC supply/current and total energy have not been measured.

| Algorithm | Mode | Traces | Model AC voltage RMS (mV) | Model AC current RMS (mA) | Model RMS power (mW) | Model energy / call (nJ) | Model nJ/bit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ascon | dec | 10 | 1.41963 | 14.19633 | 70.98164 | 603.34397 | 1.17841 |
| ascon | enc | 10 | 1.73893 | 17.38929 | 86.94647 | 739.04497 | 1.44345 |
| elephant | dec | 10 | 1.64757 | 16.47568 | 82.37840 | 8015.41812 | 15.65511 |
| elephant | enc | 10 | 1.64709 | 16.47085 | 82.35427 | 8013.07062 | 15.65053 |
| giftcofb | dec | 10 | 1.68747 | 16.87467 | 84.37333 | 2826.50661 | 5.52052 |
| giftcofb | enc | 10 | 1.79017 | 17.90166 | 89.50828 | 2953.77319 | 5.76909 |
| grain | dec | 10 | 1.68612 | 16.86125 | 84.30625 | 16279.53614 | 31.79597 |
| grain | enc | 10 | 1.68632 | 16.86321 | 84.31604 | 16256.13299 | 31.75026 |
| isap | dec | 10 | 1.70010 | 17.00101 | 85.00504 | 6417.88086 | 12.53492 |
| isap | enc | 10 | 1.57711 | 15.77110 | 78.85552 | 5953.59168 | 11.62811 |
| photonbeetle | dec | 10 | 1.46162 | 14.61619 | 73.08096 | 1045.05779 | 2.04113 |
| photonbeetle | enc | 10 | 1.78823 | 17.88225 | 89.41126 | 1278.58097 | 2.49723 |
| romulus | dec | 10 | 1.45794 | 14.57944 | 72.89721 | 2033.83206 | 3.97233 |
| romulus | enc | 10 | 1.69830 | 16.98296 | 84.91482 | 2369.12338 | 4.62719 |
| sipcon64 | dec | 10 | 1.66647 | 16.66468 | 83.32342 | 866.56362 | 1.69251 |
| sipcon64 | enc | 10 | 1.60466 | 16.04664 | 80.23321 | 834.42540 | 1.62974 |
| sparkle | dec | 10 | 1.95343 | 19.53433 | 97.67164 | 1045.08655 | 2.04118 |
| sparkle | enc | 10 | 1.34829 | 13.48286 | 67.41429 | 721.33289 | 1.40885 |
| tinyjambu | dec | 10 | 1.77022 | 17.70218 | 88.51090 | 7452.61748 | 14.55589 |
| tinyjambu | enc | 10 | 1.64446 | 16.44457 | 82.22284 | 6923.16351 | 13.52180 |
| xoodyak | dec | 10 | 1.65419 | 16.54187 | 82.70935 | 1306.80775 | 2.55236 |
| xoodyak | enc | 10 | 1.51227 | 15.12275 | 75.61374 | 1156.89023 | 2.25955 |

Voltage/current are model-scaled AC components, not board supply voltage or DC current. The energy value follows the cited RMS-times-duration equation and is not integrated measured board input energy. Do not move these into the measured V-max/I-max/power/energy fields of the batch run log.

Source method: https://doi.org/10.5220/0013560700003979, equations 1–4.
