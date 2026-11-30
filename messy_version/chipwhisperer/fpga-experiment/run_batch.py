#!/usr/bin/env python3
"""Time 10000 local FPGA operations per row; no per-operation ADC capture."""
import argparse,sys,time,json,hashlib,datetime,csv,re
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS,Reference,inputs
from transport import Target

class BatchTarget(Target):
 def __init__(self,port,name):
  import serial
  self.serial=serial.Serial(port,115200,timeout=5,write_timeout=5)
  self.name=name;self.alg=ALGORITHMS[name]
  time.sleep(.1);self.serial.reset_input_buffer()
  if self.command(4,0)!=(0x42420100|self.alg.id):raise RuntimeError('Wrong batch bitstream')
  if self.command(4,6)!=10000000 or self.command(4,8):raise RuntimeError('Wrong clock or residual hold')

def execute(t,n,seq):
 start=time.monotonic();t.command(5,seq,n,reply=False)
 while t.command(4,12):
  if time.monotonic()-start>300:raise TimeoutError('Batch watchdog')
  time.sleep(.02)
 count=t.command(4,9);errors=t.command(4,13)
 summed=t.command(4,10)|(t.command(4,11)<<32)
 elapsed=t.command(4,14)|(t.command(4,15)<<32)
 if count!=n or errors:raise RuntimeError(f'Batch failed: completed {count}/{n}, errors {errors}')
 return dict(completed=count,error_count=errors,operation_cycle_sum=summed,batch_elapsed_cycles=elapsed,host_control_wall_s=time.monotonic()-start)

def write_table(out):
 rows=[]
 for p in sorted(out.glob('*/batch-results.json')):
  rows+=json.loads(p.read_text())['rows']
 if not rows:return
 fields=list(rows[0]);tmp=out/'run-log.csv.tmp'
 with tmp.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 tmp.replace(out/'run-log.csv')
 lines=['# FPGA batch run log','', 'Each row is 10,000 operations on 64-byte messages and 16-byte AD. No per-operation trace collection.', '', '| Algorithm | Mode | N | Batch time s | Mean time us | Mbit/s | Design LUTs | Core path ns |', '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
 for r in rows:lines.append(f"| {r['algorithm']} | {r['mode']} | {r['operations_N']} | {r['time_taken_s']:.6f} | {r['time_per_operation_us']:.3f} | {r['throughput_Mbps']:.3f} | {r['design_LUTs']} | {r['critical_path_ns']} |")
 lines+=['','Batch time uses the hardware timer at nominal 10 MHz, including local re-start gaps; UART polling time is recorded separately. Pure summed operation time is also in the CSV. Fixed identical inputs are repeated. Only preflight, short pilot and final batch outputs are checked against C; hardware completion/error counters cover each operation. Power, energy, nJ/bit and calibrated DC voltage/current are unmeasured. LUTs include the benchmark wrapper; delay is restricted to register data paths inside the cipher core. Maximum frequency is unmeasured until a separate timing-closure search.','']
 (out/'run-log.md').write_text('\n'.join(lines))

def main():
 p=argparse.ArgumentParser();p.add_argument('--algorithm',choices=ALGORITHMS,required=True);p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 name=a.algorithm;build=BASE/'batch/build'/name
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 m=json.loads((build/'built-sources.json').read_text())
 if m['protocol']!='BB-v1' or sha(build/'dataset.bit')!=(build/'bitstream.sha256').read_text().strip():raise RuntimeError('Build provenance mismatch')
 for path,h in m['sources'].items():
  if sha(ROOT/path)!=h:raise RuntimeError('Stale source: '+path)
 out=a.out/name;out.mkdir(parents=True,exist_ok=True)
 record=inputs(bytes.fromhex('82'*32),name,0,1,'fixed',64,16)
 expected=Reference(name).call('enc',record['key'],record['nonce'],record['ad'],record['plaintext'])
 ct,tag=expected[:-ALGORITHMS[name].tag],expected[-ALGORITHMS[name].tag:]
 measured_clock=None
 import chipwhisperer as cw
 scope=cw.scope()
 try:
  scope.clock.freq_ctr_src='extclk';time.sleep(.7);measured_clock=float(scope.clock.freq_ctr)
  if not 9.7e6<measured_clock<10.3e6:raise RuntimeError('Check 10 MHz JA2 reference: '+str(measured_clock))
 finally:scope.dis()
 t=BatchTarget(a.port,name);results={'manifest':m,'bitstream_sha256':sha(build/'dataset.bit'),'measured_reference_hz':measured_clock,'input_policy':'same key/nonce/plaintext/AD each operation; performance-only benchmark','rows':[],'batches':{}}
 try:
  for j,mode in enumerate(['enc','dec']):
   t.load(mode,record,ct,tag);t.run(100+j)
   def check(seq):
    data,actual_tag,cycles,init=t.result(mode,64,seq)
    if data!=(ct if mode=='enc' else record['plaintext']) or ((t.alg.block or mode=='enc') and actual_tag!=tag):raise RuntimeError('Reference mismatch')
    return cycles
   single=check(100+j)
   pilot=execute(t,10,200+j);check(200+j)
   if pilot['operation_cycle_sum']!=10*single:raise RuntimeError('Pilot cycle sum mismatch')
   batch=execute(t,10000,300+j);check(300+j)
   if batch['operation_cycle_sum']!=10000*single:raise RuntimeError('Batch cycle sum mismatch')
   seconds=batch['batch_elapsed_cycles']/1e7
   work=Path('/tmp/nexys-batch-build')/name
   util=(work/'utilization.rpt').read_text();timing=(work/'core-register-timing.rpt').read_text() if (work/'core-register-timing.rpt').exists() else ''
   lut=re.search(r'\|\s*Slice LUTs\s*\|\s*(\d+)',util);delay=re.search(r'Data Path Delay:\s*([0-9.]+)ns',timing)
   row=dict(algorithm=name,mode=mode,operations_N=10000,message_bytes=64,ad_bytes=16,time_taken_s=seconds,
    time_per_operation_us=seconds*1e6/10000,throughput_Mbps=10000*512/seconds/1e6,
    summed_operation_time_s=batch['operation_cycle_sum']/1e7,mean_operation_cycles=single,
    design_LUTs=int(lut[1]) if lut else '',critical_path_ns=delay[1] if delay else '',operating_clock_MHz=10,
    measured_clock_MHz=measured_clock/1e6,maximum_clock_MHz='',E_run_mWh='',V_max_V='',I_max_A='',P_max_W='',
    energy_per_operation_uJ='',energy_per_byte_nJ='',energy_per_bit_nJ='')
   results['rows'].append(row);results['batches'][mode]={'pilot':pilot,'measurement':batch,'final_output_verified':True}
   (out/'batch-results.json').write_text(json.dumps(results,indent=2)+'\n')
   write_table(a.out);print(json.dumps(row),flush=True)
 finally:t.close()
if __name__=='__main__':main()
