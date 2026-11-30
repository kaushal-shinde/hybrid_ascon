#!/usr/bin/env python3
"""Replace shared clock-output delay with evidenced core-register setup paths."""
import csv,json,sys,shutil
from pathlib import Path

def main():
 out=Path(sys.argv[1]);timing={r['algorithm']:r for r in csv.DictReader((out/'core-timing.csv').open())}
 if len(timing)!=11:raise RuntimeError('Core timing extraction is incomplete')
 for t in timing.values():
  if not t['startpoint'].startswith('core/') or not t['endpoint'].startswith('core/'):raise RuntimeError('Non-core endpoint')
  if float(t['core_register_path_ns'])<=0:raise RuntimeError('Invalid delay')
 src=out/'run-log.csv'
 backup=out/'run-log-before-timing-correction.csv'
 if not backup.exists():shutil.copy2(src,backup)
 with src.open(newline='') as f:r=csv.DictReader(f);fields=list(r.fieldnames);rows=list(r)
 for k in ['clock_forward_path_ns','core_path_startpoint','core_path_endpoint']:
  if k not in fields:fields.append(k)
 for r in rows:
  t=timing[r['algorithm']];r['clock_forward_path_ns']='4.028';r['critical_path_ns']=t['core_register_path_ns'];r['core_path_startpoint']=t['startpoint'];r['core_path_endpoint']=t['endpoint']
 with src.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 for f in out.glob('*/batch-results.json'):
  d=json.loads(f.read_text())
  for r in d['rows']:
   t=timing[r['algorithm']];r.update(critical_path_ns=t['core_register_path_ns'],clock_forward_path_ns='4.028',core_path_startpoint=t['startpoint'],core_path_endpoint=t['endpoint'])
  f.write_text(json.dumps(d,indent=2)+'\n')
 lines=['# FPGA batch run log','','Each row is 10,000 operations on 64-byte messages with 16-byte AD. No per-operation trace collection.','', '| Algorithm | Mode | N | Batch time s | Mean time us | Mbit/s | Design LUTs | Core path ns |','| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
 for r in rows:lines.append(f"| {r['algorithm']} | {r['mode']} | {r['operations_N']} | {float(r['time_taken_s']):.6f} | {float(r['time_per_operation_us']):.3f} | {float(r['throughput_Mbps']):.3f} | {r['design_LUTs']} | {r['critical_path_ns']} |")
 lines+=['','Core path is the data-path delay of the worst-slack register-to-register setup path with both endpoints inside core/, extracted from each existing routed checkpoint. It excludes the shared forwarded-clock output and asynchronous reset/recovery paths. Endpoint names are in the CSV; per-core reports are beside it. These are paths in designs implemented at 10 MHz, not a maximum-frequency search.','', 'Correction: the original 4.028 ns value was the shared clock_forward/C to reference_clk output path. It is retained under clock_forward_path_ns in the CSV and is not cipher delay.','', 'Design LUTs include the complete benchmark wrapper. Batch time includes local restart gaps and excludes UART. Power, energy, nJ/bit and maximum frequency are unmeasured.','']
 (out/'run-log.md').write_text('\n'.join(lines))
 sys.path.insert(0,'/tmp/fpga-excel-tools');import xlwt,xlrd
 book=xlwt.Workbook();sheet=book.add_sheet('Run log');sheet.set_panes_frozen(True);sheet.set_horz_split_pos(1);sheet.set_vert_split_pos(2)
 head=xlwt.easyxf('font: bold on, colour white; pattern: pattern solid, fore_colour dark_blue; align: wrap on;')
 num=xlwt.easyxf(num_format_str='0.000000')
 for j,k in enumerate(fields):sheet.write(0,j,k.replace('_',' '),head);sheet.col(j).width=6000
 sheet.row(0).height=650
 for i,r in enumerate(rows,1):
  for j,k in enumerate(fields):
   v=r[k]
   if v=='':continue
   try:sheet.write(i,j,float(v),num)
   except ValueError:sheet.write(i,j,v)
 notes=book.add_sheet('Notes');notes.col(0).width=25000
 for i,line in enumerate(lines[-7:]):notes.write(i,0,line)
 book.save(str(out/'run-log.xls'))
 check=xlrd.open_workbook(out/'run-log.xls').sheet_by_index(0)
 assert check.nrows==23
 print('Corrected CSV, Markdown, XLS and per-algorithm JSON for all 22 rows.')
 print([(n,t['core_register_path_ns']) for n,t in timing.items()])
if __name__=='__main__':main()
