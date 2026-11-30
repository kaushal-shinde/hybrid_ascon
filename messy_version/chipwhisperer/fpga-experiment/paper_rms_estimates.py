#!/usr/bin/env python3
"""Reproduce Khan et al. equations 1-4 as explicitly assumption-based estimates."""
import argparse,csv,json,sys,time,math,hashlib,datetime,subprocess
from pathlib import Path
from types import SimpleNamespace
import numpy as np
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS,Reference,inputs
from capture import scope_setup
from run_batch import BatchTarget

SOURCE='https://doi.org/10.5220/0013560700003979'

def estimate(traces,cycles,clock_hz,gain_db,adc_scale=1.,probe_gain=10.,shunt=.1,supply=5.):
 gain=10**(gain_db/20)*probe_gain
 v=np.asarray(traces,dtype=float)*adc_scale/gain
 current=v/shunt;power=current*supply
 rms=lambda x:np.sqrt(np.mean(x*x,axis=1))
 times=np.asarray(cycles,dtype=float)/clock_hz
 return dict(model_ac_voltage_rms_V=rms(v),model_ac_current_rms_A=rms(current),model_rms_power_W=rms(power),model_energy_J=rms(power)*times,
             model_ac_voltage_peak_abs_V=np.max(abs(v),axis=1),model_ac_current_peak_abs_A=np.max(abs(current),axis=1))

def summarize(out):
 rows=[]
 for p in sorted(out.glob('*/*/summary.json')):rows.append(json.loads(p.read_text()))
 if not rows:return
 keys=list(rows[0]);dest=out/'paper-method-estimates.csv'
 with dest.open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
 lines=['# Paper-method RMS estimates — not measured consumption','',
 '64-byte payload; 16-byte AD. Ten separately triggered captures per direction. These are RMS-based calculations using assumed ADC scale, gain, shunt and supply values. DC supply/current and total energy have not been measured.','',
 '| Algorithm | Mode | Traces | Model AC voltage RMS (mV) | Model AC current RMS (mA) | Model RMS power (mW) | Model energy / call (nJ) | Model nJ/bit |',
 '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
 for r in rows:
  lines.append(f"| {r['algorithm']} | {r['mode']} | {r['traces']} | {r['model_ac_voltage_rms_V_mean']*1e3:.5f} | {r['model_ac_current_rms_A_mean']*1e3:.5f} | {r['model_rms_power_W_mean']*1e3:.5f} | {r['model_energy_J_mean']*1e9:.5f} | {r['model_energy_per_bit_nJ']:.5f} |")
 lines+=['','Voltage/current are model-scaled AC components, not board supply voltage or DC current. The energy value follows the cited RMS-times-duration equation and is not integrated measured board input energy. Do not move these into the measured V-max/I-max/power/energy fields of the batch run log.','',f'Source method: {SOURCE}, equations 1–4.','']
 (out/'paper-method-estimates.md').write_text('\n'.join(lines))
 try:
  sys.path.insert(0,'/tmp/fpga-excel-tools');import xlwt
 except ImportError:return
 book=xlwt.Workbook();sheet=book.add_sheet('Model estimates')
 header=xlwt.easyxf('font: bold on; align: wrap on;');style=xlwt.easyxf(num_format_str='0.000000000')
 for j,k in enumerate(keys):sheet.write(0,j,k,header);sheet.col(j).width=6500
 sheet.row(0).height=1000
 for i,r in enumerate(rows,1):
  for j,k in enumerate(keys):sheet.write(i,j,r[k],style if isinstance(r[k],(int,float)) else xlwt.Style.default_style)
 notes=book.add_sheet('Read first');notes.col(0).width=28000
 for i,t in enumerate(['ASSUMPTION-BASED RMS MODEL; NOT MEASURED POWER OR ENERGY.', 'CW-Lite AC coupling removes DC current. ADC-to-voltage scale is assumed, not calibrated.', 'Nominal ADC scale 1 V/unit, external gain 10, shunt 0.1 ohm, supply 5 V.', 'Active window assumes first captured sample corresponds to trigger; latency uncalibrated.', SOURCE,'Original measured batch table is unchanged.']):notes.write(i,0,t)
 book.save(str(out/'paper-method-estimates.xls'))

def capture(name,port,out):
 build=BASE/'batch/build'/name;sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 manifest=json.loads((build/'built-sources.json').read_text())
 if manifest['protocol']!='BB-v1' or sha(build/'dataset.bit')!=(build/'bitstream.sha256').read_text().strip():raise RuntimeError('Unexpected bitstream')
 for path,digest in manifest['sources'].items():
  if sha(ROOT/path)!=digest:raise RuntimeError('Stale build source '+path)
 target=BatchTarget(port,name);scope=None
 record=inputs(bytes.fromhex('82'*32),name,0,1,'fixed',64,16)
 enc=Reference(name).call('enc',record['key'],record['nonce'],record['ad'],record['plaintext']);ct,tag=enc[:-ALGORITHMS[name].tag],enc[-ALGORITHMS[name].tag:]
 try:
  for mode in ['enc','dec']:
   dest=out/name/mode;dest.mkdir(parents=True,exist_ok=True)
   if (dest/'summary.json').exists():continue
   target.load(mode,record,ct,tag);target.run(65535)
   def verify(seq):
    data,t,cycles,init=target.result(mode,64,seq)
    if data!=(ct if mode=='enc' else record['plaintext']) or ((target.alg.block or mode=='enc') and t!=tag):raise RuntimeError('Output verification failed')
    return cycles
   baseline_cycles=verify(65535)
   decimate=max(1,math.ceil((baseline_cycles+64)*4/24000))
   samples=max(128,math.ceil((baseline_cycles+64)*4/decimate))
   active_samples=math.ceil(baseline_cycles*4/decimate)
   scope,actual=scope_setup(SimpleNamespace(backend='cw-lite',samples=samples,decimate=decimate,gain_db=0,adc_phase=0))
   traces=[];cycles=[]
   for i in range(10):
    scope.arm();target.run(i)
    if scope.capture():raise TimeoutError('Capture timeout')
    tr=scope.get_last_trace().astype(np.float32);n=verify(i)
    if len(tr)!=samples or not np.isfinite(tr).all() or np.any(abs(tr)>=.49):raise RuntimeError('Invalid/clipped waveform')
    if n!=baseline_cycles:raise RuntimeError('Cycle variation')
    traces.append(tr);cycles.append(n)
   traces=np.asarray(traces);v=estimate(traces[:,:active_samples],cycles,1e7,actual['gain_db'])
   full=estimate(traces,cycles,1e7,actual['gain_db'])
   np.savez_compressed(dest/'captures.npz',traces=traces,cycles=np.asarray(cycles),output_verified=np.ones(10,dtype=bool))
   md={'algorithm':name,'mode':mode,'phase':'full-operation','samples':samples,'active_window_samples':active_samples,
       'scope':actual,'clock_hz':10000000,'message_bytes':64,'ad_bytes':16,'traces':10,
       'assumed_adc_scale_V_per_normalized_unit':1.,'nominal_external_gain':10.,'nominal_shunt_ohms':.1,'nominal_supply_V':5.,
       'calibration':'none; ADC scale, external response and trigger latency not calibrated; DC baseline absent',
       'source':SOURCE,'equations':'1-4','bitstream_sha256':sha(build/'dataset.bit'),
       'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
   (dest/'manifest.json').write_text(json.dumps(md,indent=2)+'\n')
   row={'algorithm':name,'mode':mode,'traces':10,'message_bytes':64,'ad_bytes':16,'cycles_per_operation':baseline_cycles,'duration_per_operation_s':baseline_cycles/1e7}
   for key,values in v.items():row[key+'_mean']=float(np.mean(values));row[key+'_sample_sd']=float(np.std(values,ddof=1))
   row['model_energy_per_byte_nJ']=row['model_energy_J_mean']*1e9/64
   row['model_energy_per_bit_nJ']=row['model_energy_J_mean']*1e9/512
   row['model_energy_for_10000_calls_mWh']=row['model_energy_J_mean']*10000/3.6
   row['model_full_record_rms_power_W_mean']=float(np.mean(full['model_rms_power_W']))
   row['status']='RMS-model estimate; not measured consumption'
   (dest/'summary.json').write_text(json.dumps(row,indent=2)+'\n');summarize(out)
   scope.dis();scope=None;print(name,mode,'10 captures verified; estimates saved',flush=True)
 finally:
  if scope is not None:scope.dis()
  target.close()

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=True);status={}
 for name in ALGORITHMS:
  try:
   status[name]='programming';(a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
   with (a.out/f'{name}.log').open('a') as log:
    subprocess.run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(ROOT/'dataset-generation/fpga/program.tcl'),'-tclargs',str(BASE/'batch/build'/name/'dataset.bit')],cwd='/tmp',stdout=log,stderr=subprocess.STDOUT,check=True)
   status[name]='capturing';(a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
   capture(name,a.port,a.out);status[name]='complete'
   (a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
  except BaseException as e:
   status[name]='failed: '+str(e);(a.out/'status.json').write_text(json.dumps(status,indent=2)+'\n');raise
if __name__=='__main__':main()
