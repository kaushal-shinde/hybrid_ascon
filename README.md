# Ascon-AEAD128, an SipCon64 hybrid, and the NIST LWC finalists

Ascon-AEAD128 (NIST SP 800-232) implemented from the official C reference,
one experimental Ascon/SipHash hybrid AEAD construction, and — for
comparison — C and Verilog implementations of all nine algorithms that lost
to Ascon in the final round of NIST's Lightweight Cryptography competition.
Everything here is either vendored official source or a from-scratch Verilog
transliteration of one; nothing is a new cipher design except the hybrid,
which has had no dedicated cryptanalysis of its own — see
`algorithms/sipcon64/README.md`. All eleven
hardware cores — Ascon, the hybrid, and the nine finalists — live together
in one directory and are measured together in one report, because that is
what they are: Ascon and the field it beat, not two separate projects.

## Layout

```text
algorithms/                 C implementations and upstream licenses
  ascon-aead128/            standardized Ascon reference
  sipcon64/                 experimental hybrid
  siphash/                  SipHash reference
  lwc-finalists/            other nine NIST LWC finalists
hardware/
  rtl/                      eleven Verilog cores and verification notes
  flow/                     Vivado/OpenROAD flows, KAT harness, flow results
  graphs/                   hardware charts and combined results CSV
software/                   native software benchmark scripts, results, charts
embedded/                   ESP32-C6 firmware, tools, and measurements
chipwhisperer/              capture scripts, recorded traces, analyses, charts
security/                   hybrid security experiments, results, report
reports/                    hardware/software reports and analysis workbooks
paper/                      LaTeX manuscript and figures
docs/                       directory guide and old-to-new path map
dataset-generation/         Nexys A7-100T FPGA side-channel acquisition project
```

See [the directory guide](docs/directory-structure.md) for entry points and naming
conventions. Existing ChipWhisperer datasets retain their original paths.


Each vendored C directory (`algorithms/ascon-aead128/`, `algorithms/siphash/`, `algorithms/lwc-finalists/*/`)
keeps its own upstream README/license; `algorithms/lwc-finalists/PROVENANCE.md` records
exactly what was fetched from where. `algorithms/sipcon64/` and `hardware/rtl/` are
this project's own work and each has a README explaining what's inside and
how thoroughly each core has actually been checked.

## What's verified vs. what's a transliteration

Of the eleven cores in `hardware/rtl/`, two (Ascon-AEAD128 and the hybrid)
are functionally verified via Vivado `xsim` against the C reference; the
other nine (`tinyjambu_lwc.v`, `xoodyak_lwc.v`, `giftcofb_lwc.v`,
`grain128aead_lwc.v`, `romulus_n_lwc.v`, `sparkle_lwc.v`, `photonbeetle_lwc.v`,
`elephant_lwc.v`, `isap_lwc.v`) are all verified against the official NIST
KAT vectors — every core in this directory now has an actual simulation
result behind it, not just a lint pass; `hardware/rtl/README.md` has the full
per-file breakdown, including the 42 real RTL bugs the KAT runs found and
fixed along the way. Ascon-AEAD128 and the hybrid additionally each have a
KAT-style run of their own (official for Ascon-AEAD128, self-generated for
the hybrid, since no official suite exists for it — `reports/hardware-results.md` §1.1).
`reports/hardware-results.md` reports
Vivado/OpenROAD hardware numbers for all eleven together, with the depth of
measurement (and hence how much to trust each number) called out per design
throughout — read its §1 and §8 before treating any figure as a performance
or security recommendation.

## Interfaces

The eleven cores in `hardware/rtl/` do not all share one port convention, and
being in one directory doesn't change that: `ascon_aead128.v` and
`sipcon64_aead.v` implement a custom block-oriented
interface (128-bit or 64-bit wide `din`/`dout`, explicit `din_ad`/
`din_last`), documented at the top of `ascon_aead128.v`; the other nine
implement the NIST LWC Hardware API (GMU CERG PDI/SDI/DO word-stream
protocol) instead. The two are not port-compatible — see `hardware/rtl/README.md`
for which is which and why — but they are still one comparison at the
algorithm level, which is what `reports/hardware-results.md` measures.

## Security analysis

`security/` adds a third study, and unlike the other two it covers the hybrid
alone, scored against absolute references rather than against another cipher:
round-wise avalanche (plus the strict avalanche criterion and word-level
diffusion behind it) and the full NIST SP 800-22 randomness suite.
`security/SECURITY-RESULTS.md` reports it.

The hybrid passes everything there, but **this is not cryptanalysis and does not
change the "no dedicated cryptanalysis" status** recorded in `algorithms/sipcon64/README.md`
and `reports/hardware-results.md` §8.3 — every serious cipher passes these tests, including ones
later broken. What it does establish is that the permutation reaches ideal 50%
avalanche at 4 rounds and is statistically saturated by 5, which puts a number
on what the 2026-09-08 reduction to p^10/p^6 cost: p^6 now runs one round above
saturation. It also locates where the last reduced-round bias sits — 87.5% of it
on paths into or out of the rate word x0, the one an attacker reads and writes.

## Hardware vs. software

`reports/hardware-results.md` measures the eleven Verilog cores; `reports/software-results.md`
measures the same eleven algorithms' **official reference C**, compiled
natively (no embedded cross-compiler on this machine — see its §1). The two
studies genuinely disagree in places, on purpose: Elephant and PHOTON-Beetle
are unremarkable in hardware but three to four orders of magnitude slower
than everything else in reference software, because both use bit/nibble-
serial operations hardware is good at and a CPU is bad at
(`reports/software-results.md` §4.1). Read them side by side, not as two votes for
the same answer.

Nexys dataset collection: [setup, wiring and acquisition steps](dataset-generation/README.md).

Raw traces and large measurement files are kept in the ignored local folder
`local-measurement-archive/`. See the [archive guide](docs/local-measurement-archive.md)
and [file manifest](docs/local-measurement-archive-manifest.json) for their
locations and checksums. Raw recordings are not included in GitHub clones.
