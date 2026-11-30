"""800-byte campaign protocol: 1 KiB request/result, non-overlapping tags."""
import sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'messy_version/dataset-generation/host'))
from common import ALGORITHMS,segment,decode_lwc
from transport import Target

MESSAGE_BYTES=800;AD_BYTES=16
INPUT_TAG_WORD=240;OUTPUT_TAG_WORD=200

def request_words(name,mode,key,nonce,ad,data,tag):
 if len(data)>MESSAGE_BYTES or len(ad)>64:raise ValueError('Campaign payload/AD exceeds adapter capacity')
 words=[0]*256
 def put(base,blob):
  if base+(len(blob)+3)//4>256:raise ValueError('Request exceeds 1 KiB')
  for i in range(0,len(blob),4):words[base+i//4]=int.from_bytes(blob[i:i+4].ljust(4,b'\0'),'little')
 if ALGORITHMS[name].block:
  words[:3]=[int(mode=='dec'),len(ad),len(data)]
  put(4,key);put(8,nonce);put(16,ad);put(32,data);put(INPUT_TAG_WORD,tag)
  return words[:INPUT_TAG_WORD+4]
 sdi=[0x40000000]+segment(0xc,key,last=True)
 pdi=[0x70000000,0x30000000 if mode=='dec' else 0x20000000]
 pdi+=segment(0xd,nonce,eoi=(not ad and not data))
 pdi+=segment(1,ad,eoi=bool(ad) and not data)
 pdi+=segment(5 if mode=='dec' else 4,data,eoi=bool(data),last=mode=='enc')
 if mode=='dec':pdi+=segment(8,tag,last=True)
 if len(sdi)>16 or len(pdi)>224:raise ValueError('PDI/SDI streams exceed campaign buffer')
 words[:2]=[len(sdi),len(pdi)];words[16:16+len(sdi)]=sdi;words[32:32+len(pdi)]=pdi
 return words[:32+len(pdi)]

class BatchTarget(Target):
 def __init__(self,port,name):
  import serial
  self.serial=serial.Serial(port,115200,timeout=5,write_timeout=5)
  self.name=name;self.alg=ALGORITHMS[name];time.sleep(.1);self.serial.reset_input_buffer()
  if self.command(4,0)!=(0x42420300|self.alg.id):
   self.close();raise RuntimeError('Wrong bitstream: expected BB-v3-800 protocol')
  if self.command(4,6)!=10000000 or self.command(4,8):
   self.close();raise RuntimeError('Wrong clock/hold configuration')
 def load(self,mode,record,ciphertext,tag):
  if self.command(4,1):raise RuntimeError('FPGA busy before loading')
  payload=record['plaintext'] if mode=='enc' else ciphertext
  for i,w in enumerate(request_words(self.name,mode,record['key'],record['nonce'],record['ad'],payload,tag)):
   if self.command(1,i,w)!=w:raise RuntimeError('Input load echo mismatch')
 def result(self,mode,length,sequence):
  until=time.monotonic()+5
  while self.command(4,1):
   if time.monotonic()>until:raise TimeoutError('Operation did not complete')
  if self.command(4,4)!=(sequence&0xffff):raise RuntimeError('Wrong sequence')
  error=self.command(4,5)
  if error:raise RuntimeError(f'FPGA error {error}')
  cycles=self.command(4,2);count=self.command(4,3)
  if not 1<=count<=256:raise RuntimeError('Result count outside new buffer')
  if self.alg.block:
   words=[self.command(3,i) for i in range((length+3)//4)]
   data=b''.join(w.to_bytes(4,'little') for w in words)[:length]
   tag=b''.join(self.command(3,i).to_bytes(4,'little') for i in range(OUTPUT_TAG_WORD,OUTPUT_TAG_WORD+4))
  else:
   segments=decode_lwc([self.command(3,i) for i in range(count)])
   data=segments.get(5 if mode=='enc' else 4,b'');tag=segments.get(8,b'')
  init=self.command(4,7)
  if not init:raise RuntimeError('No initialization marker')
  return data,tag,cycles,init
