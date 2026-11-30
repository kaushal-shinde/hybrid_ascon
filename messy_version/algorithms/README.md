# Algorithm implementations

- `ascon-aead128/`: standardized Ascon C reference, with upstream license.
- `sipcon64/`: experimental Ascon/SipHash hybrid and its design notes.
- `siphash/`: upstream SipHash and HalfSipHash reference code and licenses.
- `lwc-finalists/`: reference C for the other nine NIST LWC finalists; see
  `lwc-finalists/PROVENANCE.md` for origins.

The native software benchmark and ESP32 firmware use these sources in place.
FPGA/ASIC implementations are in [hardware/rtl](../hardware/rtl/).
