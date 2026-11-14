#!/usr/bin/env python3
"""Fill only unmeasured electrical cells, with explicit RMS-model headings."""
import csv,sys,shutil,math
from pathlib import Path
sys.path.insert(0,'/tmp/fpga-excel-tools')
import xlrd,xlwt
BASE=Path(__file__).resolve().parent
batch=BASE/'runs/batch64-ad16-N10000-20261110'
rms=BASE/'runs/paper-rms-64-ad16-10captures-20261111'
path=batch/'run-log.xls'
with (rms/'paper-method-estimates.csv').open(newline='') as f:est={(r['algorithm'],r['mode']):r for r in csv.DictReader(f)}
book=xlrd.open_workbook(path);sheet=book.sheet_by_name('Run log')
headers=sheet.row_values(0);rows=[sheet.row_values(i) for i in range(1,sheet.nrows)]
columns={x:i for i,x in enumerate(headers)}
# RMS voltage/current are AC-model amplitudes, not peak supply/DC readings.
mapping={
 'Run energy (mWh)':('model_energy_for_10000_calls_mWh','Model energy, N calls (mWh)'),
 'V-max (V)':('model_ac_voltage_rms_V_mean','Model AC voltage RMS (V)'),
 'I-max (A)':('model_ac_current_rms_A_mean','Model AC current RMS (A)'),
 'W-max (W)':('model_rms_power_W_mean','Model RMS power (W)'),
 'Energy / operation (uJ)':('model_energy_J_mean','Model energy / operation (uJ)'),
 'Energy / byte (nJ)':('model_energy_per_byte_nJ','Model energy / byte (nJ)'),
 'Energy / bit (nJ)':('model_energy_per_bit_nJ','Model energy / bit (nJ)')}
original=[r[:] for r in rows];filled=0
for row in rows:
 key=(row[columns['Algorithm']],row[columns['Mode']]);e=est[key]
 assert int(row[columns['Operations (N)']])==10000
 for header,(field,newheader) in mapping.items():
  j=columns[header]
  if row[j] not in ('','Unmeasured'):raise RuntimeError('Refusing to overwrite populated result: '+header)
  v=float(e[field])*(1e6 if field=='model_energy_J_mean' else 1)
  if not math.isfinite(v):raise RuntimeError('Invalid estimate')
  row[j]=v;filled+=1
for h,(_,new) in mapping.items():headers[columns[h]]=new
assert len(rows)==22 and filled==154
backup=path.with_name('run-log-before-rms.xls')
if not backup.exists():shutil.copy2(path,backup)
out=xlwt.Workbook();dest=out.add_sheet('Run log');dest.set_panes_frozen(True);dest.set_horz_split_pos(1);dest.set_vert_split_pos(2)
head=xlwt.easyxf('font: bold on, colour white; pattern: pattern solid, fore_colour dark_blue; align: wrap on, vert centre;')
modelhead=xlwt.easyxf('font: bold on; pattern: pattern solid, fore_colour light_orange; align: wrap on, vert centre;')
num=xlwt.easyxf(num_format_str='0.000000');model=xlwt.easyxf('pattern: pattern solid, fore_colour light_yellow;',num_format_str='0.000000')
missing=xlwt.easyxf('font: italic on, colour gray50;')
modelcols={columns[h] for h in mapping}
for j,h in enumerate(headers):dest.write(0,j,h,modelhead if j in modelcols else head);dest.col(j).width=6500 if j in modelcols else 5600
for i,row in enumerate(rows,1):
 for j,v in enumerate(row):dest.write(i,j,v,model if j in modelcols else (num if isinstance(v,(float,int)) else missing if v=='Unmeasured' else xlwt.Style.default_style))
dest.row(0).height=1100
notes=out.add_sheet('Notes');notes.col(0).width=30000
lines=['Yellow cells and orange headers are RMS-MODEL ESTIMATES, NOT measured absolute consumption.',
 'Only previously unmeasured electrical and energy cells were filled. All timing, LUT and path data remain unchanged.',
 'RMS estimates use 10 separate captures per direction; original operation timing batches contained 10,000 operations.',
 'AC voltage/current RMS replace V-max/I-max headings because the models do not measure supply/DC voltage/current or their maxima.',
 'RMS-model power replaces W-max; it is not peak or mean physical board power.',
 'Energy for N calls is 10,000 times model energy per operation, NOT a measured 10,000-call batch energy.',
 'Model energy uses adapter operation time and excludes local restart gaps. Batch time includes those gaps.',
 'Assumptions: ADC scale 1 V/normalized unit, external gain 10, shunt 0.1 ohm, supply 5 V; CW-Lite gain readback is used.',
 'DC current baseline, ADC calibration and physical trigger latency are unavailable.',
 'Maximum clock frequency remains unmeasured. No baseline energy subtraction was applied.',
 'Method: Khan et al., SECRYPT 2025, DOI 10.5220/0013560700003979, equations 1-4.',
 'Source estimates: '+str(rms/'paper-method-estimates.csv'),
 'Previous workbook: '+str(backup)]
for i,line in enumerate(lines):notes.write(i,0,line)
out.save(str(path))
check=xlrd.open_workbook(path).sheet_by_name('Run log')
for i,row in enumerate(original,1):
 for j,value in enumerate(row):
  if j not in modelcols:assert check.cell_value(i,j)==value
assert check.nrows==23
print(f'Filled {filled} model cells in 22 rows; all other result cells verified unchanged.')
print(path)
