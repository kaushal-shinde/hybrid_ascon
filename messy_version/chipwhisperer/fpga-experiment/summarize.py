"""Build the campaign table only from completed acquisition summaries/reports."""
import csv,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent

def write_table(out):
 rows=[]
 for p in sorted(out.glob('*/*/summary.json')):
  s=json.loads(p.read_text());name=s['algorithm'];build=BASE/'build'/name
  work=Path('/tmp/nexys-full-benchmark-build')/name
  util=(work/'utilization.rpt').read_text() if (work/'utilization.rpt').exists() else ''
  timing=(work/'critical-paths.rpt').read_text() if (work/'critical-paths.rpt').exists() else ''
  lut=re.search(r'\|\s*Slice LUTs\s*\|\s*(\d+)',util)
  delay=re.search(r'Data Path Delay:\s*([0-9.]+)ns',timing)
  row=dict(algorithm=name,mode=s['mode'],accepted=s['accepted'],message_bytes=64,ad_bytes=16,
   design_luts=int(lut[1]) if lut else '',critical_path_ns=delay[1] if delay else '',
   operating_clock_mhz=10,fmax_mhz='',mean_cycles=s['mean_cycles'],mean_duration_us=s['mean_duration_s']*1e6,
   duration_sd_us=s['duration_sd_s']*1e6,throughput_mbps=s['throughput_mbps'],
   mean_trace_ac_rms_relative=s.get('mean_trace_ac_rms_relative',''),
   board_power_w='',energy_j='',energy_per_bit_nj='')
  rows.append(row)
 if not rows:return
 fields=list(rows[0]);tmp=out/'results.csv.tmp'
 with tmp.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 tmp.replace(out/'results.csv')
 lines=['# Full-operation FPGA benchmark results','',
  '64-byte payload, 16-byte AD. Times cover the full adapter operation and exclude UART. Only completed modes appear.',
  '','| Algorithm | Mode | Captures | Design LUTs | Path ns | Clock MHz | Mean us | Mbit/s |',
  '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
 for r in rows:
  lines.append(f"| {r['algorithm']} | {r['mode']} | {r['accepted']} | {r['design_luts']} | {r['critical_path_ns']} | 10 | {r['mean_duration_us']:.3f} | {r['throughput_mbps']:.3f} |")
 lines+=['','LUT count and worst reported data-path delay include the benchmark wrapper. Maximum frequency requires a separate timing-closure search and is blank. Absolute power, energy and nJ/bit are unmeasured with CW-Lite. Relative trace RMS is dimensionless and is not power.','']
 (out/'results.md').write_text('\n'.join(lines))
