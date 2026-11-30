# chipwhisperer

Power traces of the 11 AEAD algorithms on an ESP32-C6, recorded with a
ChipWhisperer-Lite as the oscilloscope. The firmware is in `../embedded/idf`;
this folder holds only the capture side.

## Wiring (ESP32-C6-DevKitC-1 -> ChipWhisperer-Lite)

| From | To | Purpose |
|---|---|---|
| J5 pin A <-> J5 pin B through 1 ohm | - | shunt in the 3.3 V line to the module |
| J5 pin B (module side) | MEASURE SMA centre | module-side supply voltage |
| GND | SMA shield, 20-pin pin 2 (or 17/19) | common ground |
| GPIO2 | 20-pin pin 16 (TIO4) | trigger, high during each enc/dec call |
| - | 20-pin pin 3/18 (+3.3 V) | not connected; ESP32 powered by its own USB |

## Run

1. Build the firmware with the trigger enabled: add `-DCW_TRIGGER_GPIO=2` to the
   ESP-IDF compile options, flash it.
2. `python3 bench/capture.py --esp-port /dev/ttyACM0`
   (needs `chipwhisperer`, `pyserial`, `numpy`).

Results go to `results/`.

## Notes

- Cycle counts come from the ESP32 firmware (`stats`), not from the Lite.
- Scope values are relative; they are not comparable with the USB-meter Wh numbers.
