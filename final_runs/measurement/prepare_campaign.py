#!/usr/bin/env python3
"""Freeze all eleven source trees and build independent C reference libraries."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT/'messy_version'
sys.path.insert(0,str(OLD/'dataset-generation/host'))
from common import ALGORITHMS
from initialization import instrument
from build_references import SOURCES
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def prepare(out):
 out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
 config={'operations_per_direction':10000,'algorithms':list(ALGORITHMS),'directions':['enc','dec'],'message_bytes':800,'ad_bytes':16,'nominal_clock_hz':10000000,'requested_scope_sample_rate_hz':125000000,'max_batch_operations':100,'voltage_selection':'single CH2 sample at midpoint of each trigger-high window; no averaging across operations','scope_channels':{'CH1':'CW501 output','CH2':'board-side input supply','CH3':'adapter busy trigger','CH4':'forwarded clock'},'electrical_assumptions':{'CW501_powered_user_confirmed':True,'CW501_DC_configuration_user_confirmed':True,'gain':10,'output_offset_V':0,'shunt_ohms':.1,'calibrated':False},'sipcon64_rounds':{'outer':8,'inner':4},'input_policy':'fixed inputs repeated for performance only; not nonce-use advice','correctness_policy':'C verification before capture and final result of every counted batch; hardware errors/completion count cover each operation; intermediate ciphertexts not individually read','raw_waveforms':'Only diagnostic/failure frames retained; one voltage sample and one metrics row per operation; calculation-inputs.csv retains moments for future gain/offset correction'}
 (out/'configuration.json').write_text(json.dumps(config,indent=2)+'\n')
 for name in ALGORITHMS:
  original=OLD/'chipwhisperer/fpga-experiment/batch/build'/name
  manifest=json.loads((original/'built-sources.json').read_text())
  for rel,h in manifest['sources'].items():
   assert sha(OLD/rel)==h,f'Changed archived source: {rel}'
  dest=out/'build'/name;dest.mkdir(parents=True,exist_ok=True)
  for f in ['dataset_top.v','cipher.v']:shutil.copy2(original/f,dest/f)
  shutil.copytree(original/'rtl',dest/'rtl',dirs_exist_ok=True)
  shutil.copy2(OLD/'dataset-generation/fpga/constraints/nexys-a7-100t.xdc',dest/'constraints.xdc')
  if name=='sipcon64':
   raw=ROOT/'final_runs/hardware/rtl/sipcon64_aead.v'
   assert "PA_ROUNDS = 4'd8" in raw.read_text() and "PB_ROUNDS = 4'd4" in raw.read_text()
   (dest/'cipher.v').write_text(instrument(name,raw.read_text()))
   manifest['sipcon64_rounds']={'outer':8,'inner':4};manifest['initialization_definition']='State load, p8 and initial key injection'
  # Extend the frozen benchmark interfaces without touching archived sources.
  top=dest/'dataset_top.v';t=top.read_text().replace('wire [4095:0] result','wire [8191:0] result');top.write_text(t)
  ctl=dest/'rtl/control.v';t=ctl.read_text().replace('input wire [4095:0] result','input wire [8191:0] result').replace('3:if(addr>=128)','3:if(addr>=256)').replace('result[addr[6:0]*32+:32]','result[addr[7:0]*32+:32]').replace("32'h42420100","32'h42420300");ctl.write_text(t)
  adapter=dest/'rtl/lwc_adapter.v';t=adapter.read_text().replace('[4095:0] result','[8191:0] result').replace('if(count>=128)','if(count>=256)');adapter.write_text(t)
  adapter=dest/'rtl/block_adapter.v';t=adapter.read_text()
  t=t.replace('[4095:0] result','[8191:0] result').replace('reg [8:0] pos,opos','reg [9:0] pos,opos').replace('byte_index<512','byte_index<1024').replace('byte_index<256','byte_index<800').replace('wire [8:0] relative_byte','wire [9:0] relative_byte').replace('byte_index<272','byte_index<816').replace('(byte_index-256)','(byte_index-800)')
  t=t.replace('wire [8:0] length','wire [9:0] length').replace('adlen[8:0]:mlen[8:0]','adlen[9:0]:mlen[9:0]').replace('wire [8:0] remain','wire [9:0] remain').replace('wire [9:0] input_base','wire [10:0] input_base').replace("10'd64:10'd128","11'd64:11'd128").replace('mlen>256','mlen>800').replace('count<=68','count<=204').replace('request[3072+:128]','request[7680+:128]');adapter.write_text(t)
  if name=='elephant':
   cipher=dest/'cipher.v';t=cipher.read_text().replace('localparam MAX_BYTES = 64;','localparam MAX_AD_BYTES = 64;\n  localparam MAX_MESSAGE_BYTES = 1024;')
   t=t.replace('ad_mem  [0:MAX_BYTES-1]','ad_mem  [0:MAX_AD_BYTES-1]').replace('out_mem [0:MAX_BYTES-1]','out_mem [0:MAX_MESSAGE_BYTES-1]').replace('out_mem[off[5:0]]','out_mem[off[9:0]]')
   t=t.replace("wire [5:0] obase  = msg_off[5:0] + {1'b0, owc[2:0], 2'b00};","wire [9:0] obase  = msg_off[9:0] + {5'd0, owc[2:0], 2'b00};")
   for k in range(1,4):t=t.replace(f'out_mem[obase+6\'d{k}]',f'out_mem[obase+10\'d{k}]')
   t='// Campaign extension: AD buffer remains 64 bytes; output lookback is 1024 bytes.\n// Message addressing widened to 10 bits; validated workload is 800 bytes.\n'+t
   cipher.write_text(t)
  manifest.update(protocol='BB-v3-800',message_bytes=800,ad_bytes=16,result_buffer_bytes=1024,input_tag_word=240,output_tag_word=200)
  manifest['campaign_sources']={str(p.relative_to(ROOT)):sha(p) for p in sorted(dest.rglob('*')) if p.is_file()}
  manifest['archived_sources_are_provenance_only']=True
  (dest/'source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
  folder,files=SOURCES[name];source=(ROOT/'final_runs/algorithms/sipcon64') if name=='sipcon64' else OLD/'algorithms'/folder
  frozen=out/'references'/name;shutil.copytree(source,frozen,dirs_exist_ok=True)
  wrap=out/'references/wrapper.c'
  if not wrap.exists():shutil.copy2(OLD/'software/bench/wrap/wrapper.c',wrap)
  cmd=['gcc','-shared','-fPIC','-O2','-std=gnu11','-Wno-implicit-function-declaration','-Wno-unused-result','-I'+str(frozen),'-I'+str(OLD/'algorithms/lwc-finalists')]
  if name=='sipcon64':cmd+=['-DKEYBYTES=16','-DNPUBBYTES=16','-DABYTES=16','-DENCRYPT_FN=sipcon64_aead_encrypt','-DDECRYPT_FN=sipcon64_aead_decrypt']
  else:cmd+=['-include',str(frozen/'api.h')]
  lib=out/'references'/(name+'.so');cmd += [str(frozen/f) for f in files]+[str(wrap),'-o',str(lib)]
  subprocess.run(cmd,check=True)
  (out/'references'/(name+'.json')).write_text(json.dumps({'command':cmd,'library_sha256':sha(lib),'sources':{str(p.relative_to(ROOT)):sha(p) for p in frozen.rglob('*') if p.is_file()}},indent=2)+'\n')
  print('Prepared',name,flush=True)
 return out
if __name__=='__main__':prepare(sys.argv[1])
