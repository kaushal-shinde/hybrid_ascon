# Reports

- [hardware-results.md](hardware-results.md): FPGA/ASIC implementation results.
- [software-results.md](software-results.md): native software benchmark results.
- [hardware-analysis.xlsx](hardware-analysis.xlsx): existing hardware workbook.
- [software-analysis.xlsx](software-analysis.xlsx): existing software workbook.

The hybrid's statistical security report remains in
[security/SECURITY-RESULTS.md](../security/SECURITY-RESULTS.md), alongside its
experiment scripts and results. The LaTeX manuscript remains in `../paper/`.

Regenerate workbooks using `../hardware/flow/build_hw_xlsx.py` and
`../hardware/flow/build_sw_xlsx.py`; both require `openpyxl`.
