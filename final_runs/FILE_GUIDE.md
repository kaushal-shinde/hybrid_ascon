# File guide

`fpga run/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/` is the only retained run. The date in its name is the campaign start date; acquisition finished on 24 November.

| Path inside the run | Contents |
| --- | --- |
| `per-operation-results.csv` | All 220,000 accepted operation records, including voltage, estimated current/power/energy, performance and Vivado metrics |
| `<algorithm>/enc/readings.csv` | 10,000 encryption records for that algorithm |
| `<algorithm>/dec/readings.csv` | 10,000 decryption records for that algorithm |
| `<algorithm>/<mode>/calculation-inputs.csv` | Per-operation quantities used in electrical calculations |
| `<algorithm>/<mode>/block-*.json` | Capture settings, scale factors and batch verification metadata |
| `<algorithm>/<mode>/checkpoint.json` | Final committed row count |
| `configuration.json` | Workload, instrument and conversion assumptions |
| `build/<algorithm>/` | Implemented RTL, bitstream, source manifests, utilization and timing reports |
| `references/` | Frozen C references used for output verification |
| `validation/` | RTL/reference validation records |
| `acquisition.log`, `logs/` | Capture, programming and recovery history |
| `status.json`, `supervisor.json` | Completed acquisition and monitor state |

At the top level, `measurement/` holds acquisition/build scripts, `hardware/` holds the updated SipCon64 RTL, and `algorithms/` holds its C implementation. These are supporting source files, not additional runs.

Electrical results retain their original nominal gain, offset and shunt assumptions; cleanup does not change measurements. CH2 range changed during acquisition, as recorded in the run README and block metadata.
