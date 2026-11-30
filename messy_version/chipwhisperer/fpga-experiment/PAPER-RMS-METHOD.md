# Reproduction of the published RMS calculation

Source: Khan, Dagenborg and Johansen, SECRYPT 2025, DOI
https://doi.org/10.5220/0013560700003979, equations 1–4.
The equations scale normalized samples by ADC reference and gain, apply shunt
and supply factors, take an RMS, then multiply by execution duration.

Our FPGA application uses 64-byte messages, 16-byte AD and ten verified captures
per direction. Existing autonomous-batch bitstreams also support single RUNs,
so neither new synthesis nor 10,000 trace captures are needed. Every captured
operation is checked against the C reference.

Explicit model assumptions: ADC scale 1 V per normalized unit, external probe
gain 10, nominal shunt 0.1 ohm, supply 5 V. CW-Lite gain is read back in dB and
converted to a linear amplitude factor with 10^(gain_dB/20). The active window
starts at the first captured sample and spans the expected operation duration;
physical trigger latency is uncalibrated. Full-record RMS is also saved to
expose the effect of the idle margin. Ten-trace sample standard deviations are
not calibration uncertainty.

These outputs are paper-method model estimates, not calibrated DC readings or
measured consumption. RMS removes the sign but cannot restore the missing DC
current. Do not put the AC-model peaks into board supply V-max/I-max columns.
The existing batch run-log and its physical electrical fields remain unchanged.

Runner: paper_rms_estimates.py. A new run contains raw captures, settings and
assumptions per mode, plus paper-method-estimates.csv, .md and .xls.
