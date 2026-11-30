from pathlib import Path
import csv,collections,statistics,json,os
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
OUT=Path(__file__).resolve().parent
FIELDS=['algorithm','mode','operation_index','clock_frequency_MHz','message_bytes','ad_bytes','operation_time_us','cycles_from_gate','timer_cycles_including_gate_overhead','cycles_per_byte','throughput_Mbps','target_voltage_V','estimated_current_mean_A','estimated_power_mean_W','estimated_energy_uJ','estimated_energy_per_bit_nJ','flash_bytes_including_harness','static_ram_bytes_including_harness','peak_stack_bytes_including_harness','correctness']
def export():
 sums=collections.defaultdict(lambda:collections.defaultdict(float));counts=collections.Counter();stackmax=collections.defaultdict(int);last=collections.defaultdict(int);tmp=OUT/'per-operation-results.csv.tmp'
 with tmp.open('w') as dst:
  writer=csv.DictWriter(dst,fieldnames=FIELDS);writer.writeheader()
  for f in sorted(OUT.glob('*/*/per-operation-results.csv')):
   expected=0
   with f.open() as src:
    for r in csv.DictReader(src):
     try:
      if None in r or any(v is None for v in r.values()):break
      if int(r['operation_index'])!=expected:raise RuntimeError(f'Duplicate/missing index in {f}')
      vals={k:float(r[k]) for k in FIELDS if k not in ['algorithm','mode','correctness']}
     except (ValueError,TypeError):break
     key=(r['algorithm'],r['mode']);counts[key]+=1;last[key]=expected;expected+=1;writer.writerow(r)
     for k,v in vals.items():sums[key][k]+=v
     stackmax[key]=max(stackmax[key],int(r['peak_stack_bytes_including_harness']))
 os.replace(tmp,OUT/'per-operation-results.csv')
 headers=['algorithm','mode','accepted_operations','target_operations','operation_index_range']+[f for f in FIELDS if f not in ['algorithm','mode','operation_index','correctness']]+['maximum_peak_stack_bytes','phase_status','phase_elapsed_seconds','phase_limit_seconds','correctness']
 rows=[]
 for key,n in sorted(counts.items()):
  d=dict(algorithm=key[0],mode=key[1],accepted_operations=n,target_operations=1000,operation_index_range=f'0–{last[key]}',maximum_peak_stack_bytes=stackmax[key],correctness='reference_hash_pass');d.update({k:v/n for k,v in sums[key].items() if k!='operation_index'});budget_file=OUT/key[0]/key[1]/'phase-budget.json';budget=json.loads(budget_file.read_text()) if budget_file.exists() else {};d.update(phase_status=budget.get('state','before_budget_policy'),phase_elapsed_seconds=budget.get('elapsed_active_seconds'),phase_limit_seconds=18000);rows.append([d[k] for k in headers])
 wb=Workbook();ws=wb.active;ws.title='Summary';ws.append(headers)
 for r in rows:ws.append(r)
 ws.freeze_panes='C2';ws.auto_filter.ref=ws.dimensions
 for c in ws[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='17365D');c.alignment=Alignment(wrap_text=True)
 ws.row_dimensions[1].height=60
 for i,h in enumerate(headers,1):ws.column_dimensions[get_column_letter(i)].width=min(30,max(14,len(h)*.8))
 for row in ws.iter_rows(min_row=2):
  for c in row:
   if isinstance(c.value,float):c.number_format='0.000000'
 notes=wb.create_sheet('Configuration and notes');notes.append(['Parameter','Value'])
 config=json.loads((OUT/'configuration.json').read_text())
 for k,v in config.items():notes.append([k,json.dumps(v) if isinstance(v,(list,dict)) else v])
 for k,v in [('Summary values','Means of accepted operations available at export time; not necessarily 10000 yet.'),('Peak stack','Mean per-operation watermark plus separate maximum; includes harness and sentinel/guard limitations described in README.'),('Electrical quantities','Estimated using nominal 51-ohm shunt, 10x CW501 gain and assumed zero offset.'),('Raw data','All individual accepted rows are in per-operation-results.csv, not copied to this summary workbook.'),('Correctness','Full ciphertext/tag preflight; lengths/status/FNV-1a checksum comparison per counted output.'),('Memory','Flash/static RAM include test harness; static RAM excludes stack.'),('Timing','UART and verification outside GPIO gate. Scope sample resolution varies by operation duration.')]:notes.append([k,v])
 notes.column_dimensions['A'].width=32;notes.column_dimensions['B'].width=105
 for row in notes.iter_rows():
  for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
  notes.row_dimensions[row[0].row].height=30
 tmpxlsx=OUT/'summary.tmp.xlsx';wb.save(tmpxlsx);os.replace(tmpxlsx,OUT/'summary.xlsx')
 print('Exported',sum(counts.values()),'accepted operations',flush=True)
if __name__=='__main__':export()
