# SP 800-22: all fifteen test families

Source: existing per-subtest results, repository implementation. Cells are failed/total subtests.

| Test | Ciphertext | Tags | p10 | p6 | Rate p6 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequency (monobit) | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Block frequency | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Runs | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Longest run of ones | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Binary matrix rank | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| DFT (spectral) | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Non-overlapping template | 3/148 | 1/148 | 0/148 | 1/148 | 3/148 |
| Overlapping template | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Universal | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Linear complexity | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Serial | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| Approximate entropy | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Cumulative sums | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| Random excursions | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Random excursions variant | 0/18 | 0/18 | 0/18 | 1/18 | 0/18 |

Uniformity p-values and passing proportions for all five streams are in sts_test_families.csv. A failed subtest is shown explicitly even when the separate local aggregate diagnostic accepts the stream.
