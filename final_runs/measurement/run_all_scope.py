#!/usr/bin/env python3
"""Reference-checked counted FPGA batches; one voltage sample/CSV row per operation."""
import argparse,csv,datetime,hashlib,json,math,os,shutil,subprocess,sys,time,traceback
from pathlib import Path
import numpy as np
from scope_io import Scope,OLD,ROOT
from common import ALGORITHMS,Reference,inputs
from host800 import BatchTarget,MESSAGE_BYTES,AD_BYTES
from campaign_sources import fingerprint

FIELDS=['algorithm','mode','operation_index','clock_frequency_MHz','cycles_per_operation','operation_time_us','throughput_Mbps','board_voltage_V','estimated_current_mean_A','estimated_power_mean_W','estimated_energy_per_operation_uJ','estimated_energy_per_bit_nJ','LUT_count','flip_flop_count','BRAM_36K_equivalents','DSP_count','critical_path_delay_ns','core_setup_slack_ns']
MOMENT_FIELDS=['operation_index','sample_count','sample_interval_s','voltage_sample_V','probe_output_mean_V','supply_mean_V','supply_probe_product_mean_V2']
VIVADO='/home/2026.1/Vivado/bin/vivado'
NOW=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()

def dump(p,d):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,indent=2)+'\n');tmp.replace(p)
def log(*args):print(NOW(),*args,flush=True)
def check_stop(out):
 if (out/'STOP').exists():raise InterruptedError('STOP file requested a controlled stop')
 if shutil.disk_usage(out).free<10*1024**3:raise RuntimeError('Less than 10 GiB disk space remaining')

def pulse_rows(w,meta,expected_n,expected_cycles,start_index,name,mode,metrics,gain=10.,offset=0.,shunt=.1):
 """Extract every gate separately; no voltage averaging across samples/operations."""
 dt=float(meta['ch3']['xincr']);t=w['ch3_time_s'];trigger=w['ch3_volts'];high=trigger>=1.65
 rises=np.flatnonzero(np.diff(high.astype(np.int8))==1)+1
 falls=np.flatnonzero(np.diff(high.astype(np.int8))==-1)+1
 if len(rises)!=expected_n or len(falls)!=expected_n or np.any(falls<=rises):
  raise RuntimeError(f'Trigger count mismatch: {len(rises)} rises/{len(falls)} falls, expected {expected_n}')
 if high[0] or high[-1]:raise RuntimeError('Truncated operation gate')
 ct=w['ch4_time_s'];cv=w['ch4_volts'];edges=np.flatnonzero(np.diff((cv>=1.65).astype(np.int8))==1)+1
 if len(edges)<10:raise RuntimeError('Missing reference clock')
 frequency=(len(edges)-1)/(ct[edges[-1]]-ct[edges[0]])
 if not 9.5e6<frequency<10.5e6:raise RuntimeError(f'Invalid clock: {frequency}')
 # MSO24 channels from the same acquisition must share their time grid.
 for ch in [1,2,4]:
  if not np.allclose(w[f'ch{ch}_time_s'],t,rtol=0,atol=dt*.01):raise RuntimeError('Channel time grids differ; inspect delay settings')
 supply=w['ch2_volts'];probe=w['ch1_volts'];rows=[];moments=[]
 for j,(lo,hi) in enumerate(zip(rises,falls)):
  duration=(hi-lo)*dt
  cycles=round(duration*frequency)
  if cycles!=expected_cycles:raise RuntimeError(f'Gate/counter disagreement: {cycles} vs {expected_cycles} cycles')
  mid=(int(lo)+int(hi)-1)//2;voltage=float(supply[mid])
  if not 4.5<=voltage<=5.5:raise RuntimeError(f'Board voltage out of range at operation {start_index+j}: {voltage}')
  v=supply[lo:hi];p=probe[lo:hi]
  im=float(np.mean((p-offset)/(gain*shunt)))
  pm=float(np.mean(v*(p-offset)/(gain*shunt)))
  energy=pm*duration
  rows.append(dict(algorithm=name,mode=mode,operation_index=start_index+j,clock_frequency_MHz=float(frequency/1e6),cycles_per_operation=cycles,
   operation_time_us=duration*1e6,throughput_Mbps=(MESSAGE_BYTES*8)/duration/1e6,board_voltage_V=voltage,
   estimated_current_mean_A=im,estimated_power_mean_W=pm,estimated_energy_per_operation_uJ=energy*1e6,estimated_energy_per_bit_nJ=energy/(MESSAGE_BYTES*8)*1e9,**metrics))
  moments.append(dict(operation_index=start_index+j,sample_count=int(hi-lo),sample_interval_s=dt,voltage_sample_V=voltage,
   probe_output_mean_V=float(np.mean(p)),supply_mean_V=float(np.mean(v)),supply_probe_product_mean_V2=float(np.mean(v*p))))
 return rows,moments

class BatchScope(Scope):
 def configure(self):
  self.setup(1.,0.)
  self.w('CH2:SCALE 0.5')
  self.w('HORIZONTAL:MODE:SAMPLERATE 125000000')
  self.w('HORIZONTAL:POSITION 10')
  for ch in [1,2]:self.w(f'CH{ch}:BANDWIDTH 20000000')
  for ch in [3,4]:self.w(f'CH{ch}:SCALE 2')
  self.q('*OPC?');self.rate=self.number('HORIZONTAL:MODE:SAMPLERATE?')
  if self.rate<50e6:raise RuntimeError('Sampling rate too low for the 10 MHz clock check')
  if int(self.q('*ESR?'))&0x3c:raise RuntimeError('Scope configuration error')
  self._window=None
 def window(self,cycles,n):
  # Include all complete gates, their 3-cycle gaps, 10% pretrigger and margin.
  seconds=(n*(cycles+3)/1e7+20e-6)/.9
  requested=max(25000,int(math.ceil(seconds*self.rate/1000))*1000)
  if requested>2500000:raise RuntimeError('Requested scope record exceeds campaign budget')
  key=(cycles,n)
  if key==self._window:return
  self.w('ACQUIRE:STATE STOP');self.w(f'HORIZONTAL:MODE:RECORDLENGTH {requested}');self.q('*OPC?')
  self.points=int(self.number('HORIZONTAL:MODE:RECORDLENGTH?'));self.rate=self.number('HORIZONTAL:MODE:SAMPLERATE?')
  self.w(f'DATA:STOP {self.points}')
  if self.points/self.rate<seconds*.99:raise RuntimeError('Scope coerced record too short')
  self._window=key
 def center(self,w):
  v=w['ch1_volts'];low,high=float(np.min(v)),float(np.max(v));center=(low+high)/2
  minimum=max(.2,(high-low)/5)
  scale=next((s for s in [.1,.2,.5,1.,2.,5.] if s>=minimum),5.)
  # Scope offset range depends on volts/div. Prefer a supported broad range.
  self.w(f'CH1:SCALE {scale}');self.w(f'CH1:OFFSET {center:.6g}');self.q('*OPC?')
  actual=self.number('CH1:OFFSET?')
  if abs(actual-center)>max(.01,.1*scale):
   self.w('CH1:SCALE 1');self.w('CH1:OFFSET 0');self.q('*OPC?')
 def acquire_batch(self,target,n,seq):
  self.arm();target.command(5,seq,n,reply=False)
  # No UART polling or output reads while the captured batch is executing.
  wave,meta=self.read()
  if any(x['clipping_reported'] for x in meta.values()):raise CaptureError('Scope clipping',wave,meta)
  completed=target.command(4,9);errors=target.command(4,13)
  summed=target.command(4,10)|(target.command(4,11)<<32)
  elapsed=target.command(4,14)|(target.command(4,15)<<32)
  if target.command(4,12) or completed!=n or errors:raise CaptureError(f'Batch counters failed: {completed}/{n}, errors {errors}',wave,meta)
  return wave,meta,dict(completed=completed,errors=errors,operation_cycle_sum=summed,batch_elapsed_cycles=elapsed)

class CaptureError(RuntimeError):
 def __init__(self,message,wave,meta):super().__init__(message);self.wave=wave;self.meta=meta

def verify_output(t,mode,record,ct,tag,seq):
 data,outtag,cycles,init=t.result(mode,MESSAGE_BYTES,seq)
 if data!=(ct if mode=='enc' else record['plaintext']):raise RuntimeError('FPGA output/C reference mismatch')
 if (mode=='enc' or t.alg.block) and outtag!=tag:raise RuntimeError('FPGA tag/C reference mismatch')
 return cycles,init

def append_rows(p,fields,rows):
 new=not p.exists() or p.stat().st_size==0
 with p.open('a',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields)
  if new:w.writeheader()
  w.writerows(rows);f.flush();os.fsync(f.fileno())
 return p.stat().st_size

def wait_build(out,name):
 status=out/'build'/name/'status.json'
 while True:
  check_stop(out)
  if status.exists():
   d=json.loads(status.read_text())
   if d['state']=='ready':
    validation=out/'validation'/name/'status.json'
    if validation.exists():
     v=json.loads(validation.read_text())
     if v['state']=='failed':raise RuntimeError(f'800-byte C/RTL validation failed: {name}')
     if v['state']=='passed':
      if v['source_sha256']!=d.get('source_sha256') or fingerprint(out/'build'/name)!=d.get('source_sha256'):raise RuntimeError('Build and validation sources differ')
      return d
   if d['state']=='failed':raise RuntimeError(f'Build failed: {name}; see build/{name}/build.log')
  time.sleep(3)

def program(out,name,bit):
 log('PROGRAM',name)
 with (out/'logs'/f'{name}-program.log').open('w') as f:
  subprocess.run([VIVADO,'-mode','batch','-log',f'/tmp/mso24-{name}-program.log','-journal',f'/tmp/mso24-{name}-program.jou','-source',str(OLD/'dataset-generation/fpga/program.tcl'),'-tclargs',str(bit)],cwd='/tmp',stdout=f,stderr=subprocess.STDOUT,check=True)

def rebuild_combined(out):
 temp=out/'per-operation-results.csv.tmp'
 with temp.open('w',newline='') as dest:
  writer=csv.DictWriter(dest,fieldnames=FIELDS);writer.writeheader()
  for name in ALGORITHMS:
   for mode in ['enc','dec']:
    path=out/name/mode/'readings.csv';cp=out/name/mode/'checkpoint.json'
    if path.exists() and cp.exists():
     commit=json.loads(cp.read_text())
     with path.open('rb+') as f:f.truncate(commit['csv_bytes'])
     with path.open() as f:writer.writerows(csv.DictReader(f))
 temp.replace(out/'per-operation-results.csv')

def run(out,ip,port,operations,max_batch,only=None):
 out=out.resolve();(out/'logs').mkdir(exist_ok=True);status=out/'status.json'
 status_data={'state':'starting','pid':os.getpid(),'started_utc':NOW(),'accepted_total':0,'target_total':operations*2*(len(only) if only else 11),'algorithm':None,'mode':None}
 dump(status,status_data);(out/'acquisition.pid').write_text(str(os.getpid())+'\n');scope=None;target=None
 # A second acquisition process must never share UART/scope with this one.
 import fcntl
 lock=(out/'acquisition.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 try:
  rebuild_combined(out)
  with (out/'per-operation-results.csv').open() as f:status_data['accepted_total']=sum(1 for _ in csv.DictReader(f))
  for name in (only or list(ALGORITHMS)):
   if all((out/name/m/'checkpoint.json').exists() and json.loads((out/name/m/'checkpoint.json').read_text())['committed_operations']>=operations for m in ['enc','dec']):
    log('SKIP COMPLETE',name);continue
   check_stop(out);status_data.update(state='waiting_for_build',algorithm=name,mode=None);dump(status,status_data)
   build_status=wait_build(out,name);build=out/'build'/name;bit=build/'dataset.bit'
   if hashlib.sha256(bit.read_bytes()).hexdigest()!=build_status['bitstream_sha256']:raise RuntimeError('Bitstream SHA mismatch')
   metrics=json.loads((build/'metrics.json').read_text())
   if set(metrics)!=set(FIELDS[-6:]):raise RuntimeError('Unexpected Vivado metrics schema')
   status_data.update(state='programming');dump(status,status_data);program(out,name,bit)
   target=BatchTarget(port,name)
   scope=BatchScope(ip,build);scope.s.timeout=60000;scope.configure()
   record=inputs(bytes.fromhex('82'*32),name,0,1,'fixed',MESSAGE_BYTES,AD_BYTES);ref=Reference(name,out/'references')
   expected=ref.call('enc',record['key'],record['nonce'],record['ad'],record['plaintext']);taglen=ALGORITHMS[name].tag;ct,tag=expected[:-taglen],expected[-taglen:]
   if ref.call('dec',record['key'],record['nonce'],record['ad'],expected)!=record['plaintext']:raise RuntimeError('C reference round-trip failed')
   dump(build/'programmed-inputs.json',{'inputs':{k:v.hex() if isinstance(v,bytes) else v for k,v in record.items()},'ciphertext_hex':ct.hex(),'tag_hex':tag.hex(),'programmed_bitstream_sha256':build_status['bitstream_sha256'],'scope_sample_rate_hz':scope.rate})
   centered=False
   for mode in ['enc','dec']:
    check_stop(out);folder=out/name/mode;folder.mkdir(parents=True,exist_ok=True);cp=folder/'checkpoint.json'
    if cp.exists() and json.loads(cp.read_text())['committed_operations']>=operations:continue
    pending_path=folder/'pending.json'
    if pending_path.exists():
     pending_path.rename(folder/('interrupted-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.json'))
    target.load(mode,record,ct,tag)
    # An untimed setup call establishes the operation cycle count and checks C.
    target.run(1);cycles,init=verify_output(target,mode,record,ct,tag,1)
    checkpoint=json.loads(cp.read_text()) if cp.exists() else {'committed_operations':0,'csv_bytes':0,'moment_bytes':0,'blocks':0}
    for filename,key in [('readings.csv','csv_bytes'),('calculation-inputs.csv','moment_bytes')]:
     p=folder/filename
     if p.exists():
      with p.open('rb+') as f:f.truncate(checkpoint[key])
    completed=checkpoint['committed_operations']
    if completed>=operations:continue
    scope.window(cycles,1)
    # Scout gate, discarded from N, to center the live powered probe.
    if not centered:
     wave,meta,counters=scope.acquire_batch(target,1,2);verify_output(target,mode,record,ct,tag,2)
     scope.center(wave);centered=True
     np.savez_compressed(folder/'capture-scout.npz',**wave);dump(folder/'scout.json',{'channels':meta,'counters':counters})
    # Test ten distinct trigger gates before accepting the first data block.
    test_n=min(10,operations-completed);scope.window(cycles,test_n)
    wave,meta,counters=scope.acquire_batch(target,test_n,3);verify_output(target,mode,record,ct,tag,3)
    if counters['operation_cycle_sum']!=test_n*cycles:raise RuntimeError('Preflight cycle sum mismatch')
    pulse_rows(wave,meta,test_n,cycles,0,name,mode,metrics)
    dump(folder/'preflight.json',{'completed':test_n,'cycle_count':cycles,'init_cycles':init,'counters':counters,'channels':meta,'output_verified':True,'excluded_from_N':True})
    dump(folder/'scope-settings.json',scope.settings())
    while completed<operations:
     check_stop(out);frame_limit=max(1,int((2_499_000/scope.rate*.9-20e-6)*1e7/(cycles+3)));n=min(max_batch,frame_limit,operations-completed);block=checkpoint['blocks'];seq=(100+block)%65536
     scope.window(cycles,n)
     status_data.update(state='capturing',algorithm=name,mode=mode,mode_accepted=completed,current_batch_operations=n);dump(status,status_data)
     pending={'algorithm':name,'mode':mode,'first_index':completed,'operations':n,'sequence':seq,'issued_utc':NOW(),'state':'pending'}
     dump(folder/'pending.json',pending)
     wall=time.monotonic()
     try:
      wave,meta,counters=scope.acquire_batch(target,n,seq)
      final_cycles,_=verify_output(target,mode,record,ct,tag,seq)
      if final_cycles!=cycles or counters['operation_cycle_sum']!=n*cycles:raise RuntimeError('Operation cycle counters disagree')
      rs,moments=pulse_rows(wave,meta,n,cycles,completed,name,mode,metrics)
     except BaseException as e:
      if isinstance(e,CaptureError):wave,meta=e.wave,e.meta
      if 'wave' in locals():np.savez_compressed(folder/f'capture-failed-{block:05}.npz',**wave)
      if 'meta' in locals():pending['channels']=meta
      try:pending['scope_settings']=scope.settings()
      except Exception as settings_error:pending['settings_read_error']=str(settings_error)
      pending.update(state='failed',error=str(e));dump(folder/'pending.json',pending);raise
     csv_bytes=append_rows(folder/'readings.csv',FIELDS,rs)
     moment_bytes=append_rows(folder/'calculation-inputs.csv',MOMENT_FIELDS,moments)
     pending.update(state='accepted',completed_utc=NOW(),wall_seconds=time.monotonic()-wall,counters=counters,channels=meta,last_output_verified=True)
     dump(folder/f'block-{block:05}.json',pending)
     checkpoint={'committed_operations':completed+n,'csv_bytes':csv_bytes,'moment_bytes':moment_bytes,'blocks':block+1}
     dump(cp,checkpoint);append_rows(out/'per-operation-results.csv',FIELDS,rs)
     (folder/'pending.json').unlink(missing_ok=True)
     completed+=n;status_data['accepted_total']+=n;status_data['mode_accepted']=completed;status_data['updated_utc']=NOW();dump(status,status_data)
     log(name,mode,f'{completed}/{operations}',f'batch={n}',f'wall={pending["wall_seconds"]:.2f}s')
     del wave
   target.close();target=None;scope.close();scope=None
  rebuild_combined(out)
  status_data.update(state='complete',completed_utc=NOW());dump(status,status_data);log('CAMPAIGN COMPLETE',status_data['accepted_total'])
 except BaseException as e:
  status_data.update(state='stopped' if isinstance(e,InterruptedError) else 'failed',error=str(e),updated_utc=NOW());dump(status,status_data);raise
 finally:
  try:
   if target:target.close()
   if scope:
    try:scope.close()
    except Exception as close_error:log('SCOPE CLOSE',str(close_error))
  finally:lock.close()

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--ip',default='TCPIP0::192.168.0.100::4000::SOCKET');p.add_argument('--port',default='/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0');p.add_argument('--operations',type=int,default=10000);p.add_argument('--batch-size',type=int,default=100);p.add_argument('--only',nargs='+',choices=list(ALGORITHMS));a=p.parse_args()
 if not 1<=a.operations<=10000 or not 1<=a.batch_size<=100:raise ValueError('Invalid operation/batch count')
 for attempt in range(4):
  try:
   run(a.out,a.ip,a.port,a.operations,a.batch_size,a.only);return
  except Exception as e:
   import pyvisa
   if not isinstance(e,pyvisa.errors.VisaIOError) or attempt==3:raise
   with (a.out/'logs/recovery.jsonl').open('a') as recovery:
    recovery.write(json.dumps({'utc':NOW(),'attempt':attempt+1,'error':str(e),'action':'Reopen scope and reprogram current algorithm; resume committed rows; never reuse pending batch'})+'\n')
   log('NETWORK RECOVERY',attempt+1,str(e));time.sleep(5)
if __name__=='__main__':main()
