# MSO24 Ethernet through the router

Connect PC and scope to LAN ports of the same router. Keep the existing WAN
connection unchanged. At setup, the PC is `192.168.0.102/24`, the router is
`192.168.0.1`, and the scope address supplied by the operator is `192.168.0.103`.
DHCP can change these addresses; always check the scope's current LAN display.

On the MSO24, select Utility -> I/O -> LAN, use Auto/DHCP and apply changes.
For firmware without a VXI-11 panel, enable **Socket Server**, select
**Protocol None**, and choose port **4000** in Utility -> I/O. If a VXI-11
Server panel is available, it is an alternative connection method. PC and scope must be allowed to
communicate on the local LAN (guest/client isolation can prevent this).
No router WAN port forwarding is needed.

## Read-only identity check

From the repository root:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/tek_mso24.py \
  --ip 192.168.0.103 --socket-port 4000
```

This reads `*IDN?`; it does not configure acquisition or start an FPGA operation.
It should print `TEKTRONIX,MSO24,...`. The corresponding VISA resource is:

```text
TCPIP0::192.168.0.103::4000::SOCKET
```

If the connection is refused, confirm Socket Server is enabled on the configured port, Protocol is None,
and the IP is correct. For VXI-11, enable its server and omit --socket-port. If it times out, also check LAN reachability, local firewall and router
client isolation. A successful ping or web page does not prove the instrument-control service works.
An explicit IP connection avoids USB enumeration and network discovery.

## Pilot after identity succeeds

Use the same analog wiring as the USB guide: CW501 output -> CH1, Nexys JA1
initialization trigger -> CH2, probe ground -> board ground. The Nexys still
needs its own J6 USB connection for FPGA programming and UART communication.
Only the oscilloscope-PC transport changes to Ethernet.

After programming the verified Ascon initialization-v2 bitstream, replace the
example UART port and choose an unused pilot output directory:

```bash
dataset-generation/.venv/bin/python dataset-generation/host/capture.py \
  --backend tek-mso24 --scope-ip 192.168.0.103 --scope-socket-port 4000 \
  --algorithm ascon --port /dev/ttyUSB1 --traces 20 \
  --message-bytes 4 --ad-bytes 4 --sample-rate 500000000 \
  --samples 6000 --window prefix --volts-per-div 0.02 \
  --out dataset-generation/runs/mso24-ethernet-pilot-01
```

The 20 mV/div setting is only a starting point. Check gain, CW501 null, clipping,
trigger alignment and leakage visibility before a large run. Dataset manifests
record the acquisition backend and sessions record the actual VISA resource,
transport and instrument identity. Use a separate run directory for this LAN
experiment rather than resuming an existing USB experiment.

For the campaign runner, pass `--scope-ip 192.168.0.103 --scope-socket-port 4000` after `--capture-args`.
The remaining capture settings, verification, atomic chunking and resume rules
are unchanged. See `MSO24-USB.md` for acquisition details and limitations.

Ethernet support and resource syntax are documented by Tektronix:
[Instrument control with VISA](https://download.tek.com/document/Control_Instruments_VISA_AN_61W-74019-0.pdf)
and [2 Series MSO Help](https://download.tek.com/manual/2-Series-MSO_Help-077171607.pdf).

For VXI-11-capable firmware, omit the socket-port option to use
`TCPIP0::192.168.0.103::inst0::INSTR`. No socket port is assumed automatically;
use the exact port enabled on the scope. The identity check does not configure
or start acquisition.
