# SipCon64 hybrid AEAD

An experimental AEAD construction built from Ascon's duplex mode with
SipHash's SIPROUND substituted for Ascon's S-box/linear-diffusion round
function. **No dedicated cryptanalysis of this construction has been
performed.** Its security rationale rests on the maturity of the two
components it combines — Ascon's mode and SipHash's round — as argued in
`../../paper/related-work.tex`; analysis of the combination itself is future work.

Statistical analysis of this construction — round-wise avalanche, the strict
avalanche criterion, word-level diffusion and NIST SP 800-22 — is in
`../../security/`. It finds no statistical defect: avalanche reaches the ideal 50%
at 4 rounds and the permutation is statistically saturated by 5, so the deployed
p^6 and p^10 both clear it, and every SP 800-22 stream passes. That is not
cryptanalysis, so the sentence above still stands unchanged.

`sipcon64.c` / `.h` shares Ascon-AEAD128's 256-bit state (`x0..x3`, 64
bits each) and the same duplex sponge structure, but replaces Ascon's round
function with SipHash's SIPROUND. Its round schedule is `p^10` for
init/finalisation and `p^6` per data block (`SIPCON64_PA_ROUNDS` /
`SIPCON64_PB_ROUNDS`), reduced from 12/8 on 2026-09-08. Its rate/capacity split is
64/192 bits (rate = `x0`; capacity = `x1`, `x2`, `x3`) — chosen
specifically so the hybrid matches Ascon-AEAD128's own 192-bit capacity,
rather than the 128-bit capacity a naive equal-rate substitution would
give it (see `../../reports/hardware-results.md`).

Round function: each round applies Ascon's round-constant addition (same
constant schedule as Ascon-AEAD128) to the state, then runs SIPROUND (from
`../siphash/siphash.c`) in place of Ascon's substitution + linear-diffusion
layers.

Key = 16 bytes, Npub = 16 bytes, tag = 16 bytes — same sizes as
Ascon-AEAD128, following the same eBACS `crypto_aead_encrypt`/`_decrypt`
interface as `../ascon-aead128/`.

Hardware implementation: `../../hardware/rtl/sipcon64_aead.v` — see
`../../hardware/rtl/README.md`.
