# Hybrid Ascon / SipCon64 experiments

Source code, thesis material, FPGA evaluation and XMEGA software measurements.

- [Final FPGA and software results](final_runs/README.md)
- [FPGA file guide](final_runs/FILE_GUIDE.md)
- [XMEGA software campaign](<final_runs/software run/all11-xmega-10MHz-800B-ad16-N1000-20261125/README.md>)
- [XMEGA software summary workbook](<final_runs/software run/all11-xmega-10MHz-800B-ad16-N1000-20261125/summary.xlsx>)
- [Earlier project sources and thesis](messy_version/README.md)

SipCon64 uses 8 outer rounds and 4 inner rounds in the latest final-run implementations.

The final FPGA campaign contains 10,000 encryptions and 10,000 decryptions per algorithm, for 11 algorithms, using 800-byte messages and 16-byte associated data. The XMEGA campaign uses the same message/AD sizes at 10 MHz with a revised target of 1,000 operations per direction and a five-hour limit per direction. Elephant reached that limit at 330 encryptions and 330 decryptions. Earlier extra Ascon software readings are retained with their actual sample counts.

Electrical current, power and energy columns retain their documented nominal probe/shunt/offset assumptions. Read each campaign README before interpreting or comparing results.

Raw captured waveforms, local measurement archives, Python environments and large generated binaries stay local and are excluded from Git. Published CSVs, summaries, conversion metadata, source files and validation/timing reports support review of the recorded results. Historical absolute paths in logs describe the acquisition machine.
