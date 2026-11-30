"""Checkpointed XMEGA AEAD software campaign; serial transfers outside crypto gates."""
import sys,os,csv,json,time,datetime,hashlib,fcntl,traceback,math
from pathlib import Path
import numpy as np
import chipwhisperer as cw,pyvisa
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[2];sys.path.insert(0,str(ROOT/'messy_version/dataset-generation/host'))
from common import ALGORITHMS,Reference
from phase_budget import PhaseBudget,terminal,read as budget_state,LIMIT_SECONDS
N_OPERATIONS=1000
BUILD=json.loads((OUT/'build-summary.json').read_text());ORDER=list(ALGORITHMS)
FIELDS=['algorithm','mode','operation_index','clock_frequency_MHz','message_bytes','ad_bytes','operation_time_us','cycles_from_gate','timer_cycles_including_gate_overhead','cycles_per_byte','throughput_Mbps','target_voltage_V','estimated_current_mean_A','estimated_power_mean_W','estimated_energy_uJ','estimated_energy_per_bit_nJ','flash_bytes_including_harness','static_ram_bytes_including_harness','peak_stack_bytes_including_harness','correctness']
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def dump(p,d):
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(d,indent=2)+'\n');t.replace(p)
def fnv(b):
 h=2166136261
 for x in b:h=((h^x)*16777619)&0xffffffff
 return h
def log(*x):print(utc(),*x,flush=True)
def count(name,mode):
 f=OUT/name/mode/'per-operation-results.csv'
 if not f.exists():return 0
 with f.open() as h:return sum(1 for _ in csv.DictReader(h))
def total():return sum(count(n,m) for n in ORDER for m in ['enc','dec'])
STATE={'state':'preparing','pid':os.getpid(),'target_total':N_OPERATIONS*22,'accepted_toward_target':sum(min(count(n,m),N_OPERATIONS) for n in ORDER for m in ['enc','dec']),'accepted_total':total(),'started_utc':utc()}
def status(**kw):STATE.update(kw,updated_utc=utc());dump(OUT/'status.json',STATE)
class Instrument:
 def __init__(self):
  self.cw=cw.scope();self.target=None;self.rm=None;self.s=None
  self.cw.default_setup(verbose=False);self.cw.io.glitch_hp=False;self.cw.io.glitch_lp=False;self.cw.io.target_pwr=True;self.cw.clock.clkgen_freq=10000000;self.cw.io.hs2='clkgen';self.cw.clock.adc_src='clkgen_x4';self.cw.clock.reset_dcms();time.sleep(.2)
  if abs(self.cw.clock.clkgen_freq-1e7)>1 or not self.cw.clock.clkgen_locked:raise RuntimeError('10 MHz clock not locked')
  self.rm=pyvisa.ResourceManager('@py');self.s=self.rm.open_resource('TCPIP0::192.168.0.100::4000::SOCKET');self.s.timeout=20000;self.s.read_termination='\n';self.s.write_termination='\n';self.s.chunk_size=1048576
  log('SCOPE',self.q('*IDN?'));self.w('HEADER OFF');self.w('ACQUIRE:STATE STOP');self.q('*ESR?')
  for ch in [1,2,3]:
   for c in [f'DISPLAY:WAVEVIEW1:CH{ch}:STATE ON',f'CH{ch}:COUPLING DC',f'CH{ch}:TERMINATION 1000000',f'CH{ch}:POSITION 0',f'CH{ch}:PROBEFUNC:EXTATTEN {1 if ch==1 else 10}',f'CH{ch}:SCALE {2 if ch==1 else 1}',f'CH{ch}:OFFSET 0']:self.w(c)
  for ch in [1,2]:self.w(f'CH{ch}:BANDWIDTH 20000000')
  for c in ['DISPLAY:WAVEVIEW1:CH4:STATE OFF','ACQUIRE:MODE SAMPLE','ACQUIRE:STOPAFTER SEQUENCE','HORIZONTAL:MODE MANUAL','HORIZONTAL:MODE:MANUAL:CONFIGURE HORIZONTALSCALE','HORIZONTAL:POSITION 10','TRIGGER:A:TYPE EDGE','TRIGGER:A:MODE NORMAL','TRIGGER:A:EDGE:SOURCE CH3','TRIGGER:A:EDGE:SLOPE RISE','TRIGGER:A:LEVEL:CH3 1.65','DATA:ENCDG RIBINARY','DATA:WIDTH 1','DATA:START 1']:self.w(c)
  self.q('*OPC?')
  if int(self.q('*ESR?'))&0x3c:raise RuntimeError('Scope configuration error')
  self.windowkey=None
 def w(self,c):self.s.write(c)
 def q(self,c):return self.s.query(c).strip()
 def program(self,name):
  if self.target is not None:self.target.dis();self.target=None
  f=OUT/'build'/name/'firmware.hex'
  if hashlib.sha256(f.read_bytes()).hexdigest()!=BUILD[name]['firmware_sha256']:raise RuntimeError('Firmware hash changed')
  log('PROGRAM',name);cw.program_target(self.cw,cw.programmers.XMEGAProgrammer,str(f));time.sleep(.2);self.target=cw.target(self.cw);self.target.baud=38400;self.target.flush()
  deadline=time.monotonic()+300
  while True:
   self.target.write('v');v=self.target.read(num_char=3,timeout=1000)
   if v=='X80':break
   if time.monotonic()>deadline:raise RuntimeError(f'{name}: firmware identity timeout {v!r}')
   self.target.flush()
  time.sleep(.3);self.target.flush();log('IDENTITY PASS',name)
 def operation(self,mode):
  self.target.write('e' if mode=='enc' else 'd');raw=self.target.read(num_char=15,timeout=300000).encode('latin1')
  if len(raw)!=15 or raw[:3]!=bytes([165,ord('e' if mode=='enc' else 'd'),0]):raise RuntimeError(f'Invalid UART result {raw.hex()}')
  return {'timer':int.from_bytes(raw[3:7],'little'),'length':int.from_bytes(raw[7:9],'little'),'hash':int.from_bytes(raw[9:13],'little'),'stack':int.from_bytes(raw[13:15],'little')}
 def window(self,cycles):
  seconds=(cycles/1e7+.015)/.8
  # Select a conservative rate and size from the instrument's actual readback.
  # MSO24 quantizes rate/record length; requested values alone are insufficient.
  key=round(seconds,6)
  if key==self.windowkey:return
  self.w('ACQUIRE:STATE STOP')
  for requested_rate in [1000000,500000,250000,100000,50000,25000,10000,5000,1000]:
   if requested_rate*seconds*1.1>2000000:continue
   self.w(f'HORIZONTAL:MODE:SAMPLERATE {requested_rate}');self.q('*OPC?')
   actual_rate=float(self.q('HORIZONTAL:MODE:SAMPLERATE?'))
   requested_points=max(10000,int(math.ceil(seconds*actual_rate*1.1/1000))*1000)
   if requested_points>2000000:continue
   self.w(f'HORIZONTAL:MODE:RECORDLENGTH {requested_points}');self.q('*OPC?')
   self.rate=float(self.q('HORIZONTAL:MODE:SAMPLERATE?'));self.points=int(float(self.q('HORIZONTAL:MODE:RECORDLENGTH?')))
   if self.points<=2000000 and self.points/self.rate>=seconds:
    self.w(f'DATA:STOP {self.points}');self.windowkey=key;log('SCOPE WINDOW',self.rate,'samples/s',self.points,'points',self.points/self.rate,'seconds');return
  raise RuntimeError('Cannot configure scope record covering complete operation')
 def capture(self,mode,cycles):
  self.window(cycles);self.w('ACQUIRE:STATE STOP');self.w('ACQUIRE:STATE RUN');deadline=time.monotonic()+20
  while self.q('TRIGGER:STATE?').upper()!='READY':
   if time.monotonic()>deadline:raise TimeoutError('Scope not READY; operation not issued')
   time.sleep(.05)
  result=self.operation(mode);deadline=time.monotonic()+max(30,self.points/self.rate*2)
  while int(self.q('ACQUIRE:STATE?')):
   if time.monotonic()>deadline:raise TimeoutError('Scope acquisition timeout')
   time.sleep(.05)
  wave={};meta={}
  for ch in [1,2,3]:
   self.w(f'DATA:SOURCE CH{ch}');p={k:float(self.q('WFMOUTPRE:'+v+'?')) for k,v in [('dt','XINCR'),('xzero','XZERO'),('ptoff','PT_OFF'),('ymult','YMULT'),('yzero','YZERO'),('yoff','YOFF'),('n','NR_PT')]};p['clipping']=self.q(f'CH{ch}:CLIPPING?');raw=np.asarray(self.s.query_binary_values('CURVE?',datatype='b'),dtype=np.int8)
   if len(raw)!=self.points:raise RuntimeError('Incomplete waveform')
   wave[f'ch{ch}_raw']=raw;wave[f'ch{ch}']=(raw.astype(float)-p['yoff'])*p['ymult']+p['yzero'];meta[f'ch{ch}']=p
   if p['clipping']!='0' or np.any((raw<=-127)|(raw>=127)):
    np.savez_compressed(OUT/'rejected-capture.npz',**wave);dump(OUT/'rejected-capture-metadata.json',meta);raise RuntimeError(f'Scope CH{ch} clipping')
  return result,wave,meta
 def close(self):
  if self.s is not None:
   try:self.w('ACQUIRE:STATE STOP')
   except Exception:pass
   self.s.close()
  if self.rm is not None:self.rm.close()
  if self.target is not None:self.target.dis()
  self.cw.dis()
def oracle(name):
 a=ALGORITHMS[name];ref=Reference(name,OUT/'references');key=bytes(range(16));nonce=bytes(range(16,16+a.nonce));ad=bytes(range(32,48));msg=bytes(i&255 for i in range(800));ct=ref.call('enc',key,nonce,ad,msg)
 assert ref.call('dec',key,nonce,ad,ct)==msg
 return {'enc':ct,'dec':msg}
def check(r,data):
 if r['length']!=len(data) or r['hash']!=fnv(data):raise RuntimeError('FPGA-independent AVR result/reference hash mismatch')
 if not 0<r['stack']<8192:raise RuntimeError('Invalid stack watermark')
def preflight(inst,name):
 expect=oracle(name);inst.program(name)
 # Full ciphertext/tag verification, streamed over UART before counted operations.
 inst.target.write('o');raw=inst.target.read(num_char=2,timeout=300000).encode('latin1');n=int.from_bytes(raw,'little');payload=inst.target.read(num_char=n,timeout=5000).encode('latin1')
 if n!=len(expect['enc']) or payload!=expect['enc']:
  dump(OUT/'preflight'/f'{name}-mismatch.json',{'header_hex':raw.hex(),'reported_length':n,'actual_length':len(payload),'expected_length':len(expect['enc']),'actual_hex':payload.hex(),'expected_hex':expect['enc'].hex()});raise RuntimeError(name+': full ciphertext/tag preflight mismatch')
 d={}
 for mode in ['enc','dec']:
  r=inst.operation(mode);check(r,expect[mode]);d[mode]=r
  if r['stack']+BUILD[name]['static_ram_bytes']>=8192-128:raise RuntimeError('RAM/stack safety margin exhausted')
 d.update(state='passed',utc=utc(),firmware_sha256=BUILD[name]['firmware_sha256']);dump(OUT/'preflight'/f'{name}.json',d);log('PREFLIGHT PASS',name,d)
 return expect,d

def run():
 lock=(OUT/'acquisition.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);(OUT/'preflight').mkdir(exist_ok=True);inst=None;active_budget=None;index=0
 status(state='preflight',phase_limit_seconds=LIMIT_SECONDS,operations_per_direction=N_OPERATIONS)
 try:
  inst=Instrument()
  # Verify every firmware on the physical target before the full acquisition.
  for name in ORDER:
   if (OUT/'STOP').exists():status(state='stopped');return
   f=OUT/'preflight'/f'{name}.json'
   if f.exists():
    d=json.loads(f.read_text())
    if d.get('state')=='passed' and d.get('firmware_sha256')==BUILD[name]['firmware_sha256']:continue
   status(algorithm=name,mode=None);preflight(inst,name)
  for name in ORDER:
   if all(count(name,m)>=N_OPERATIONS or terminal(OUT/name/m) for m in ['enc','dec']):continue
   status(state='programming',algorithm=name,mode=None);expect,pf=preflight(inst,name)
   for mode in ['enc','dec']:
    folder=OUT/name/mode;folder.mkdir(parents=True,exist_ok=True);n=count(name,mode);f=folder/'per-operation-results.csv';cycles=pf[mode]['timer'];index=n
    if n>=N_OPERATIONS or terminal(folder):continue
    active_budget=PhaseBudget(folder,n)
    while index<N_OPERATIONS:
     if active_budget.exhausted():
      active_budget.finish(index,'time_limit_reached');log('PHASE TIME LIMIT',name,mode,index,'accepted',active_budget.elapsed(),'seconds');status(state='phase_time_limit',phase_elapsed_seconds=active_budget.elapsed(),mode_accepted=index);active_budget=None;break
     if (OUT/'STOP').exists():status(state='stopped');return
     status(state='capturing',algorithm=name,mode=mode,mode_accepted=index,phase_elapsed_seconds=active_budget.elapsed(),phase_limit_seconds=LIMIT_SECONDS)
     r,w,m=inst.capture(mode,cycles);check(r,expect[mode]);dt=m['ch3']['dt'];high=w['ch3']>=1.65;rise=np.flatnonzero(np.diff(high.astype('int8'))==1)+1;fall=np.flatnonzero(np.diff(high.astype('int8'))==-1)+1
     if len(rise)!=1 or len(fall)!=1 or high[0] or high[-1] or fall[0]<=rise[0]:raise RuntimeError('Missing/truncated gate')
     lo,hi=int(rise[0]),int(fall[0]);duration=(hi-lo)*dt
     if abs(r['timer']-duration*1e7)>max(200,r['timer']*.001):raise RuntimeError('Scope/timer disagreement')
     for ch in [1,2]:
      if abs(m[f'ch{ch}']['dt']-dt)>dt*.001 or abs(m[f'ch{ch}']['ptoff']-m['ch3']['ptoff'])>.01:raise RuntimeError('Channel time grids differ')
     v=w['ch2'][lo:hi];probe=w['ch1'][lo:hi];voltage=float(v[len(v)//2])
     if not 2.7<=voltage<=3.6:raise RuntimeError(f'Target voltage out of range: {voltage}')
     current=probe/510;pm=float(np.mean(v*current));energy=pm*duration
     row=dict(algorithm=name,mode=mode,operation_index=index,clock_frequency_MHz=10,message_bytes=800,ad_bytes=16,operation_time_us=duration*1e6,cycles_from_gate=duration*1e7,timer_cycles_including_gate_overhead=r['timer'],cycles_per_byte=duration*1e7/800,throughput_Mbps=6400/duration/1e6,target_voltage_V=voltage,estimated_current_mean_A=float(current.mean()),estimated_power_mean_W=pm,estimated_energy_uJ=energy*1e6,estimated_energy_per_bit_nJ=energy/6400*1e9,flash_bytes_including_harness=BUILD[name]['flash_bytes'],static_ram_bytes_including_harness=BUILD[name]['static_ram_bytes'],peak_stack_bytes_including_harness=r['stack'],correctness='reference_hash_pass')
     # Persist all three complete raw ADC channels and conversion/time metadata
     # atomically before committing the corresponding accepted CSV record.
     trace_dir=folder/'traces';trace_dir.mkdir(exist_ok=True)
     trace_file=trace_dir/f'trace-{index:06d}.npz';trace_tmp=trace_file.with_suffix('.npz.tmp')
     trace_meta={'algorithm':name,'mode':mode,'operation_index':index,'clock_frequency_hz':10000000,'message_bytes':800,'ad_bytes':16,'gate_start_index':lo,'gate_end_index':hi,'channels':m}
     with trace_tmp.open('wb') as h:
      np.savez_compressed(h,ch1_raw=w['ch1_raw'],ch2_raw=w['ch2_raw'],ch3_raw=w['ch3_raw'],metadata_json=np.array(json.dumps(trace_meta)));h.flush();os.fsync(h.fileno())
     trace_tmp.replace(trace_file)
     first=not f.exists()
     with f.open('a') as h:
      writer=csv.DictWriter(h,fieldnames=FIELDS)
      if first:writer.writeheader()
      writer.writerow(row);h.flush();os.fsync(h.fileno())
     # Compact reproducibility record; successful complete waveforms are not retained.
     with (folder/'capture-metadata.jsonl').open('a') as h:h.write(json.dumps({'operation_index':index,'trace_file':str(trace_file.relative_to(OUT)),'channels':m,'samples_in_gate':hi-lo,'supply_mean_V':float(v.mean()),'probe_mean_V':float(probe.mean()),'supply_probe_product_mean_V2':float(np.mean(v*probe))})+'\n');h.flush();os.fsync(h.fileno())
     index+=1;STATE['accepted_total']+=1;STATE['accepted_toward_target']+=1;active_budget.checkpoint(index);status(mode_accepted=index,phase_elapsed_seconds=active_budget.elapsed())
     if index%10==0 or index==1:log(name,mode,index,'/1000',f'{duration:.6f}s',f'{voltage:.3f}V','total',STATE['accepted_total'])
    if active_budget is not None:
     active_budget.finish(index,'complete');active_budget=None
  limited=[{'algorithm':n,'mode':m,'accepted_operations':count(n,m)} for n in ORDER for m in ['enc','dec'] if budget_state(OUT/n/m).get('state')=='time_limit_reached']
  status(state='complete_with_time_limits' if limited else 'complete',time_limited_phases=limited,completed_utc=utc())
 finally:
  if active_budget is not None and active_budget.active:active_budget.finish(index,'stopped' if (OUT/'STOP').exists() else 'interrupted')
  if inst is not None:inst.close()
  lock.close()
if __name__=='__main__':
 retries=0
 while True:
  try:run();break
  except Exception as e:
   log('ERROR',repr(e));traceback.print_exc();status(state='failed',error=str(e));transient=isinstance(e,(OSError,pyvisa.errors.VisaIOError,TimeoutError)) or any(x in str(e) for x in ['LIBUSB_ERROR_NO_DEVICE','LIBUSB_ERROR_IO','LIBUSB_ERROR_TIMEOUT','LIBUSB_ERROR_PIPE'])
   if not transient or (OUT/'STOP').exists():raise
   retries+=1;log('Recoverable communication failure; checkpoint reconnect in 30 seconds',retries);time.sleep(30);STATE['accepted_total']=total()
