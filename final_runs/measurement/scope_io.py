#!/usr/bin/env python3
"""Small, reference-verified MSO24/Ascon pilot. Nominal electrical estimates only."""
import argparse,csv,datetime,hashlib,json,sys,time,subprocess
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
OLD=ROOT/'messy_version'
sys.path.insert(0,str(OLD/'dataset-generation/host'))
sys.path.insert(0,str(OLD/'chipwhisperer/fpga-experiment'))
from common import Reference,inputs
import pyvisa

def save_json(p,obj): p.write_text(json.dumps(obj,indent=2)+'\n')

class Scope:
 def __init__(self,ip,out):
  self.rm=pyvisa.ResourceManager('@py');resource=ip if ip.upper().startswith('TCPIP') else f'TCPIP0::{ip}::inst0::INSTR';self.s=self.rm.open_resource(resource)
  self.s.timeout=10000;self.s.read_termination='\n';self.s.write_termination='\n';self.s.chunk_size=1024*1024
  self.identity=self.q('*IDN?')
  if not self.identity.startswith('TEKTRONIX,MSO24,'):raise RuntimeError(self.identity)
  self.w('HEADER OFF')
  cmds=['ACQUIRE:STATE?','ACQUIRE:MODE?','HORIZONTAL:MODE:SAMPLERATE?','HORIZONTAL:MODE:RECORDLENGTH?','HORIZONTAL:POSITION?','TRIGGER:A:EDGE:SOURCE?','TRIGGER:A:LEVEL:CH3?']
  for ch in range(1,5): cmds += [f'DISPLAY:WAVEVIEW1:CH{ch}:STATE?',f'CH{ch}:COUPLING?',f'CH{ch}:SCALE?',f'CH{ch}:OFFSET?',f'CH{ch}:PROBEFUNC:EXTATTEN?']
  save_json(out/'scope-before.json',{'identity':self.identity,'settings':{x:self.q(x) for x in cmds}})
 def w(self,x):self.s.write(x)
 def q(self,x):return self.s.query(x).strip()
 def number(self,x):return float(self.q(x))
 def setup(self,ch1_scale=1.,ch1_offset=0.):
  self.w('ACQUIRE:STATE STOP');self.q('*ESR?')
  for ch in range(1,5):
   for cmd in [f'DISPLAY:WAVEVIEW1:CH{ch}:STATE ON',f'CH{ch}:COUPLING DC',f'CH{ch}:SCALE 1',f'CH{ch}:OFFSET 0',f'CH{ch}:PROBEFUNC:EXTATTEN {1 if ch==1 else 10}']:
    self.w(cmd)
  for cmd in ['ACQUIRE:MODE SAMPLE','ACQUIRE:STOPAFTER SEQUENCE','HORIZONTAL:MODE MANUAL','HORIZONTAL:MODE:MANUAL:CONFIGURE HORIZONTALSCALE','HORIZONTAL:MODE:SAMPLERATE 625000000','HORIZONTAL:MODE:RECORDLENGTH 25000','HORIZONTAL:DELAY:MODE OFF','HORIZONTAL:POSITION 20','TRIGGER:A:TYPE EDGE','TRIGGER:A:MODE NORMAL','TRIGGER:A:EDGE:SOURCE CH3','TRIGGER:A:EDGE:SLOPE RISE','TRIGGER:A:EDGE:COUPLING DC','TRIGGER:A:LEVEL:CH3 1.65','DATA:ENCDG RIBINARY','DATA:WIDTH 1','DATA:START 1']:
   self.w(cmd)
  # CH1 range is explicitly selected for the currently powered probe.
  for cmd in ['CH1:POSITION 0',f'CH1:SCALE {ch1_scale}',f'CH1:OFFSET {ch1_offset}','CH2:POSITION 0','CH2:SCALE 0.2','CH2:OFFSET 5']:
   self.w(cmd)
  self.q('*OPC?')
  if int(self.q('*ESR?'))&0x3c:raise RuntimeError('SCPI configuration error')
  if abs(self.number('CH1:OFFSET?')-ch1_offset)>max(1e-6,ch1_scale*.01) or abs(self.number('CH1:SCALE?')-ch1_scale)>ch1_scale*.01:raise RuntimeError('Scope coerced CH1 offset; revise range before capture')
  self.points=int(self.number('HORIZONTAL:MODE:RECORDLENGTH?'));self.rate=self.number('HORIZONTAL:MODE:SAMPLERATE?')
  self.w(f'DATA:STOP {self.points}')
  if self.points/self.rate<25e-6:raise RuntimeError('Scope record is too short')
 def settings(self):
  d={'identity':self.identity,'samples':self.points,'sample_rate_hz':self.rate,'trigger_source':self.q('TRIGGER:A:EDGE:SOURCE?')}
  for ch in range(1,5):d[f'CH{ch}']={k:self.q(f'CH{ch}:{v}?') for k,v in [('coupling','COUPLING'),('scale','SCALE'),('offset','OFFSET'),('position','POSITION'),('external_attenuation','PROBEFUNC:EXTATTEN'),('bandwidth','BANDWIDTH'),('termination','TERMINATION')]}
  return d
 def arm(self):
  self.w('ACQUIRE:STATE STOP');self.w('ACQUIRE:STOPAFTER SEQUENCE');self.w('ACQUIRE:STATE RUN')
  until=time.monotonic()+15
  while time.monotonic()<until:
   state=self.q('TRIGGER:STATE?').upper()
   if state=='READY':return
   time.sleep(.03)
  raise TimeoutError('Scope not READY; no FPGA operation started')
 def read(self):
  until=time.monotonic()+60
  while self.number('ACQUIRE:STATE?')!=0:
   if time.monotonic()>until:raise TimeoutError('Scope acquisition did not complete within 60 seconds; inspect trigger and instrument processing')
   time.sleep(.02)
  out={};meta={}
  for ch in range(1,5):
   self.w(f'DATA:SOURCE CH{ch}')
   p={k:self.number('WFMOUTPRE:'+cmd+'?') for k,cmd in [('xincr','XINCR'),('xzero','XZERO'),('pt_off','PT_OFF'),('ymult','YMULT'),('yzero','YZERO'),('yoff','YOFF'),('points','NR_PT')]}
   p['clipping_reported']=bool(self.number(f'CH{ch}:CLIPPING?'))
   raw=np.asarray(self.s.query_binary_values('CURVE?',datatype='b',container=np.array,expect_termination=True),dtype=np.int8)
   if len(raw)!=self.points:raise RuntimeError('Incomplete waveform transfer')
   t=p['xzero']+(np.arange(len(raw))-p['pt_off'])*p['xincr']
   v=(raw.astype(float)-p['yoff'])*p['ymult']+p['yzero']
   out[f'ch{ch}_raw']=raw;out[f'ch{ch}_volts']=v;out[f'ch{ch}_time_s']=t;meta[f'ch{ch}']=p
  return out,meta
 def close(self):
  try:self.w('ACQUIRE:STATE STOP')
  finally:self.s.close();self.rm.close()
