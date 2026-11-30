# Final FPGA measurement results

This folder contains FPGA and XMEGA software measurement campaigns and their supporting source files.

**11 algorithms · 800-byte messages · 16-byte AD · 10,000 encryptions and 10,000 decryptions each · 220,000 records.** SipCon64 uses outer 8 / inner 4 rounds. Acquisition completed on 24 November 2026.

- [Per-operation results](<fpga run/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/per-operation-results.csv>): the complete table, one operation per row.
- [Run details and measurement assumptions](<fpga run/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/README.md>).
- [File guide](FILE_GUIDE.md): where to find the supporting data and reports.

Earlier pilot files and temporary artifacts are outside this folder in `../messy_version/final-runs-cleanup-2026-11-25/`.

[Software benchmarks](<software run/README.md>): clean destination for the upcoming full XMEGA campaign.
