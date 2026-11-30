# Project directory guide

Paths in this guide are relative to the repository root. The workspace folder
remains `ascon hybrid`; scripts should derive its location rather than hardcode
an absolute path.

| Directory | Contents | Main entry point |
| --- | --- | --- |
| `algorithms/` | Reference C, the hybrid implementation, upstream licenses | Each implementation's README; `lwc-finalists/PROVENANCE.md` |
| `hardware/rtl/` | Eleven FPGA/ASIC cores | `hardware/rtl/README.md` |
| `hardware/flow/` | Synthesis/place-and-route scripts, KAT harness, raw sweep CSVs and logs | `run_vivado.sh`, `run_sky130.sh` |
| `hardware/graphs/` | Merged hardware data and report figures | `make_graphs.py` |
| `software/` | Native software benchmarking, CSVs and figures | `bench/run_all.sh` |
| `embedded/` | ESP32-C6 firmware, host tools and results | `README.md`, `idf/` |
| `chipwhisperer/` | ESP32-C6 capture scripts, trace archives and analyses | `README.md`, `bench/capture.py` |
| `security/` | Hybrid statistical experiments, harnesses, results and report | `README.md`, `run_all.sh` |
| `reports/` | Hardware/software Markdown reports and Excel workbooks | `hardware-results.md`, `software-results.md` |
| `paper/` | LaTeX paper and image assets | `main.tex` |
| `docs/` | Project navigation and migration records | This guide |

## Naming and preservation

Use lowercase names separated by hyphens for new documentation and project
folders. Keep source filenames, HDL module names, protocol identifiers, and
upstream package names intact. Preserve existing dataset/run names because
scripts and experiment records refer to them. For new capture runs, use an
explicit name such as `2026-11-05_nexys-a7_ascon_shunt_trial-01` and record
capture settings and input sizes in metadata.

The reorganization moved complete source and hardware directories, including
existing results. It retained the paths of ESP32 firmware, ChipWhisperer traces,
security experiments, native software results, and paper assets. No measurements
were recollected or relabeled. `directory-migration.json` records every moved
top-level entry. Older external commands using those paths need updating.

Historical log contents and generated build files can contain their original
paths. Reconfigure generated build directories before using them for a new
build; they are records or disposable build products, not path configuration.

## Commands from the repository root

```bash
# Compile all eleven native software implementations.
bash software/bench/build.sh

# Hardware flow results -> combined hardware CSV.
python3 hardware/flow/merge_results.py

# Regenerate the analysis workbooks.
python3 hardware/flow/build_hw_xlsx.py
python3 hardware/flow/build_sw_xlsx.py

# Hardware and native-software figures.
python3 hardware/graphs/make_graphs.py
python3 software/make_graphs.py
```

Dependencies and hardware/toolchain requirements remain documented in the
individual project READMEs. The existing ChipWhisperer setup documents ESP32-C6
measurements; the new initialization-focused Nexys workflow is documented in
`dataset-generation/README.md`.
