#!/usr/bin/env python3
"""Rate pilot of the installed initialization firmware; not full-operation data."""
import argparse,json,sys,time,datetime
from pathlib import Path
from types import SimpleNamespace
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS,Reference,inputs
from transport import Target,frame
from capture import scope_setup

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--port',required=True);p.add_argument('--captures',type=int,default=50)
 p.add_argument('--out',type=Path,required=True)
 a=p.parse_args()
 if a.captures<1:raise SystemExit('captures must be positive')
 if a.out.exists():raise SystemExit('Refusing to overwrite pilot directory')
 import serial
 with serial.Serial(a.port,115200,timeout=5) as s:
  time.sleep(.1);s.reset_input_buffer();s.write(frame(0xa5,4,0,0));s.flush();raw=s.read(10)
 import struct,binascii
 if len(raw)!=10:raise RuntimeError('No identity reply')
 magic,status,addr,identity,crc=struct.unpack('<BBHIH',raw)
 if magic!=0x5a or status or addr or crc!=binascii.crc_hqx(raw[:8],0xffff):raise RuntimeError('Invalid identity reply')
 names=[n for n,v in ALGORITHMS.items() if identity==(0x44530200|v.id)]
 if len(names)!=1:raise RuntimeError(f'Unknown firmware identity {identity:#x}')
 name=names[0];print('Installed algorithm:',name,flush=True)
 target=Target(a.port,name);scope=None
 a.out.mkdir(parents=True)
 report={'algorithm':name,'message_bytes':64,'ad_bytes':16,'captures_per_mode':a.captures,
 'phase':'initialization','samples':6000,'input_policy':'identical input repeated for acquisition-rate pilot only',
 'firmware_hold_cycles':65536,'target_clock_hz':10000000,
 'scope':'CW-Lite','full_operation_benchmark':False,
 'utc_started':datetime.datetime.now(datetime.timezone.utc).isoformat(),'modes':{}}
 try:
  scope,actual=scope_setup(SimpleNamespace(backend='cw-lite',samples=6000,decimate=1,gain_db=0,adc_phase=0))
  report['actual_scope']=actual
  record=inputs(bytes.fromhex('91'*32),name,0,1,'fixed',64,16)
  reference=Reference(name)
  expected=reference.call('enc',record['key'],record['nonce'],record['ad'],record['plaintext'])
  ct,tag=expected[:-ALGORITHMS[name].tag],expected[-ALGORITHMS[name].tag:]
  for mode in ['enc','dec']:
   target.load(mode,record,ct,tag)
   traces=[];waits=[];periods=[];start=time.monotonic()
   for i in range(a.captures):
    tick=time.monotonic();scope.arm();target.run(i)
    if scope.capture():raise TimeoutError('Capture timeout')
    tr=scope.get_last_trace().astype(np.float32)
    if len(tr)!=6000 or not np.isfinite(tr).all():raise RuntimeError('Invalid trace')
    if np.any(tr<=-.49) or np.any(tr>=.49):raise RuntimeError('ADC near rails; inspect gain/analog path')
    w=time.monotonic()
    while target.command(4,1):
     if time.monotonic()-w>5:raise TimeoutError('Operation completion timeout')
    waits.append(time.monotonic()-w);traces.append(tr);periods.append(time.monotonic()-tick)
   duration=time.monotonic()-start
   data,outtag,cycles,initcycles=target.result(mode,64,a.captures-1)
   if data!=(ct if mode=='enc' else record['plaintext']):raise RuntimeError('Output mismatch')
   if mode=='enc' and outtag!=tag:raise RuntimeError('Tag mismatch')
   np.savez_compressed(a.out/f'{mode}-rate-pilot.npz',traces=np.asarray(traces),capture_period_s=periods)
   report['modes'][mode]={'accepted':len(traces),'capture_loop_seconds':duration,
    'captures_per_second':len(traces)/duration,'projected_10000_capture_seconds':10000*duration/len(traces),
    'mean_completion_wait_s':float(np.mean(waits)),'last_full_adapter_cycles_including_hold':cycles,
    'last_initialization_cycles':initcycles,'last_output_verified':True,
    'verification_scope':'last operation per mode; preceding operations checked for completion',
    'trace_min':float(np.min(traces)),'trace_max':float(np.max(traces))}
   (a.out/'rate-summary.json').write_text(json.dumps(report,indent=2)+'\n')
   print(mode,json.dumps(report['modes'][mode]),flush=True)
 finally:
  if scope is not None:scope.dis()
  target.close()
if __name__=='__main__':main()
