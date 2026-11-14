#!/usr/bin/env bash
# 10,000 fixed-key initialization traces per algorithm; preserve prior datasets.
set -euo pipefail
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$(cd -- "$script_dir/.." && pwd)"
repo_dir="$(cd -- "$project_dir/.." && pwd)"
port="${1:?Pass the Nexys J6 UART /dev/serial/by-id path as argument 1}"
run_dir="${2:-$project_dir/runs/all11-cwlite-fixed10k-20261110}"
if [[ ! -e "$port" ]]; then
  echo "Nexys UART is unavailable: $port" >&2
  exit 1
fi
source /home/2026.1/Vivado/settings64.sh
cd -- "$repo_dir"
mkdir -p -- "$run_dir"
python_bin="$project_dir/.venv/bin/python"
algorithms=(ascon sipcon64 tinyjambu xoodyak giftcofb grain sparkle elephant isap photonbeetle romulus)
settings=(--backend cw-lite --samples 6000 --decimate 1 --gain-db 0
  --window full --key-policy fixed --chunk-size 100
  --message-bytes 4 --ad-bytes 4 --shunt-ohms 0.1 --probe-gain 10
  --notes 'All-eleven fixed-key initialization campaign; CW501 to CW-Lite MEASURE; JA1 TIO4; JA2 HS1; nominal uncalibrated 0.1 ohm shunt; 10 MHz target and synchronous 40 MS/s ADC.')
for algorithm in "${algorithms[@]}"; do
  echo "$(date -Is) $algorithm: 10-trace pilot" | tee -a "$run_dir/progress.log"
  "$python_bin" "$script_dir/run_campaign.py" --algorithms "$algorithm" \
    --port "$port" --out "$run_dir/pilots" --traces 10 \
    --capture-args "${settings[@]}" 2>&1 | tee -a "$run_dir/$algorithm-pilot.log"
  echo "$(date -Is) $algorithm: collecting 10000 traces" | tee -a "$run_dir/progress.log"
  "$python_bin" "$script_dir/run_campaign.py" --algorithms "$algorithm" \
    --port "$port" --out "$run_dir" --traces 10000 \
    --capture-args "${settings[@]}" 2>&1 | tee -a "$run_dir/$algorithm.log"
  "$python_bin" "$script_dir/export_grouped_hdf5.py" \
    "$run_dir/$algorithm/enc" "$run_dir/${algorithm}_hw_unprotected.h5" \
    2>&1 | tee -a "$run_dir/$algorithm.log"
  echo "$(date -Is) $algorithm: complete" | tee -a "$run_dir/progress.log"
done
