#!/usr/bin/env python3
"""Full-operation repeated-workload benchmark, independently checked per record."""
import sys,time,json,hashlib,math,argparse,datetime,csv
from pathlib import Path
from types import SimpleNamespace
import numpy as np
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS,Reference,inputs
from transport import Target
from capture import scope_setup

class BenchTarget(Target):
 def __init__(self,port,name):
  import serial
  self.serial=serial.Serial(port,115200,timeout=5,write_timeout=5)
  self.name=name;self.alg=ALGORITHMS[name]
  time.sleep(.1);self.serial.reset_input_buffer()
  if self.command(4,0)!=(0x46420100|self.alg.id):raise RuntimeError('Expected full-operation benchmark firmware')
  if self.command(4,6)!=10000000 or self.command(4,8)!=0:raise RuntimeError('Unexpected clock/hold')

def verify(target,mode,ct,tag,plaintext,sequence):
 data,t,cycles,init=target.result(mode,len(plaintext),sequence)
 if data!=(ct if mode=='enc' else plaintext) or (mode=='enc' and t!=tag):raise RuntimeError('C/RTL output mismatch')
 return cycles,init

def main():
 p=argparse.ArgumentParser();p.add_argument('--algorithm',choices=ALGORITHMS,required=True)
 p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--traces',type=int,default=10000);p.add_argument('--pilot',type=int,default=10)
 a=p.parse_args();name=a.algorithm;d=BASE/'build'/name
 if a.traces<1 or a.pilot<1:raise SystemExit('Counts must be positive')
 m=json.loads((d/'built-sources.json').read_text())
 if m['capture_phase']!='full-operation':raise RuntimeError('Wrong build phase')
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 if sha(d/'dataset.bit')!=(d/'bitstream.sha256').read_text().strip():raise RuntimeError('Bitstream digest mismatch')
 for path,h in m['sources'].items():
  if sha(ROOT/path)!=h:raise RuntimeError('Source changed: '+path)
 target=BenchTarget(a.port,name);scope=None
 record=inputs(bytes.fromhex('82'*32),name,0,1,'fixed',64,16)
 expected=Reference(name).call('enc',record['key'],record['nonce'],record['ad'],record['plaintext'])
 ct,tag=expected[:-ALGORITHMS[name].tag],expected[-ALGORITHMS[name].tag:]
 try:
  for mode in ['enc','dec']:
   out=a.out/name/mode;out.mkdir(parents=True,exist_ok=True)
   target.load(mode,record,ct,tag)
   target.run(65535);probe_cycles,init=verify(target,mode,ct,tag,record['plaintext'],65535)
   # Cover the entire adapter-busy pulse plus margin within CW-Lite buffer.
   decimate=max(1,math.ceil((probe_cycles+64)*4/24000))
   samples=max(128,math.ceil((probe_cycles+64)*4/decimate))
   scope,actual=scope_setup(SimpleNamespace(backend='cw-lite',samples=samples,decimate=decimate,gain_db=0,adc_phase=0))
   manifest={'algorithm':name,'mode':mode,'part':'xc7a100tcsg324-1','phase':'full-operation',
    'traces':a.traces,'message_bytes':64,'ad_bytes':16,'clock_hz':10000000,
    'post_init_hold_cycles':0,'samples':samples,'decimate':decimate,
    'input_policy':'fixed key, nonce, AD and payload repeated for performance benchmarking; not a varying-input security dataset',
    'key':record['key'].hex(),'nonce':record['nonce'].hex(),'ad':record['ad'].hex(),
    'plaintext':record['plaintext'].hex(),'ciphertext':ct.hex(),'tag':tag.hex(),
    'bitstream_sha256':sha(d/'dataset.bit'),'power_energy':'not measured',
    'sample_units':'normalized_adc_relative','timing_boundary':'adapter busy including local reset/handshake overhead; excludes UART',
    'actual_scope':actual}
   mp=out/'manifest.json'
   if mp.exists():
    prev=json.loads(mp.read_text())
    for k in ['algorithm','mode','traces','message_bytes','ad_bytes','samples','decimate','bitstream_sha256']:
     if prev[k]!=manifest[k]:raise RuntimeError('Resume manifest mismatch: '+k)
   else:mp.write_text(json.dumps(manifest,indent=2)+'\n')
   def one(i):
    scope.arm();target.run(i)
    if scope.capture():raise TimeoutError('ADC trigger timeout')
    tr=scope.get_last_trace().astype(np.float32)
    if len(tr)!=samples or not np.isfinite(tr).all() or np.any(abs(tr)>=.49):raise RuntimeError('Invalid/clipped trace')
    cycles,initcycles=verify(target,mode,ct,tag,record['plaintext'],i)
    if cycles!=probe_cycles:raise RuntimeError('Operation cycle count changed')
    return tr,cycles
   pilot_start=time.monotonic()
   for i in range(a.pilot):one(i)
   pilot_rate=a.pilot/(time.monotonic()-pilot_start)
   print(f'{name} {mode}: full-operation pilot PASS; {probe_cycles} cycles; {samples} samples, decimate {decimate}; {pilot_rate:.2f} verified captures/s',flush=True)
   existing=sorted(out.glob('chunk-*.npz'));completed=0;cycle_list=[]
   for f in existing:
    with np.load(f,allow_pickle=False) as z:
     ids=z['trace_id'];assert np.array_equal(ids,np.arange(completed,completed+len(ids)))
     completed+=len(ids);cycle_list.extend(z['cycles'].tolist())
   started=time.monotonic();initial_completed=completed
   while completed<a.traces:
    rows=[one(i) for i in range(completed,min(a.traces,completed+100))]
    tr=np.asarray([r[0] for r in rows]);cy=np.asarray([r[1] for r in rows],dtype=np.uint32)
    f=out/f'chunk-{completed:09d}.npz';tmp=f.with_suffix('.tmp')
    with tmp.open('wb') as h:np.savez_compressed(h,traces=tr,cycles=cy,trace_id=np.arange(completed,completed+len(rows)),output_verified=np.ones(len(rows),dtype=bool))
    tmp.replace(f);completed+=len(rows);cycle_list.extend(cy.tolist())
    print(f'{name} {mode}: {completed}/{a.traces}',flush=True)
   cycles=np.asarray(cycle_list,dtype=float);durations=cycles/1e7
   rms=[]
   for trace_file in sorted(out.glob('chunk-*.npz')):
    with np.load(trace_file,allow_pickle=False) as z:
     x=z['traces'].astype(float);rms.extend(np.sqrt(np.mean((x-x.mean(axis=1,keepdims=True))**2,axis=1)).tolist())
   summary={'mean_trace_ac_rms_relative':float(np.mean(rms)),'algorithm':name,'mode':mode,'accepted':completed,'mean_cycles':float(cycles.mean()),
    'mean_duration_s':float(durations.mean()),'duration_sd_s':float(durations.std()),
    'throughput_mbps':float(512/durations.mean()/1e6),'pilot_capture_rate':pilot_rate,
    'new_captures':completed-initial_completed,'new_capture_wall_s':time.monotonic()-started,
    'power_w':None,'energy_j':None,'energy_per_bit_nj':None}
   (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
   from summarize import write_table
   write_table(a.out)
   scope.dis();scope=None
 finally:
  if scope is not None:scope.dis()
  target.close()
if __name__=='__main__':main()
