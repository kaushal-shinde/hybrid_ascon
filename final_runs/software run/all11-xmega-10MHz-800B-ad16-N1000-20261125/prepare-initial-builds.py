from pathlib import Path
import shutil,json,subprocess,os,hashlib
root=Path.cwd();out=root/'final_runs/software run/all11-xmega-10MHz-800B-ad16-N1000-20261125';ref=root/'final_runs/fpga run/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/references'
(out/'references').mkdir(exist_ok=True)
for p in ref.iterdir():
 if p.is_dir():shutil.copytree(p,out/'references'/p.name,dirs_exist_ok=True)
 elif p.suffix in ['.so','.c','.json']:shutil.copy2(p,out/'references'/p.name)
# Explicitly freeze the latest proposed C implementation.
for n in ['sipcon64.c','sipcon64.h']:shutil.copy2(root/'final_runs/algorithms/sipcon64'/n,out/'references/sipcon64'/n)
old=str(root/'final_runs/runs/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/references');new=str(out/'references');tool=Path('/tmp/xmega-toolchain/root/usr/bin');env=os.environ.copy();env['PATH']=str(tool)+':'+env['PATH']
main=(root/'messy_version/software-pilot-before-full-run-2026-11-25/ascon-pilot-10MHz-msg64-ad16/firmware/main.c').read_text()
main=main.replace('#include "ascon/crypto_aead.h"','''#include <string.h>
extern int bench_encrypt(unsigned char*,unsigned long long*,const unsigned char*,unsigned long long,const unsigned char*,unsigned long long,const unsigned char*,const unsigned char*);
extern int bench_decrypt(unsigned char*,unsigned long long*,const unsigned char*,unsigned long long,const unsigned char*,unsigned long long,const unsigned char*,const unsigned char*);
extern int bench_npub_bytes(void);
extern int bench_abytes(void);''')
main=main.replace('key[16],nonce[16],ad[16],msg[64],ct[80],plain[64]','key[16],nonce[32],ad[16],msg[800],ct[816],plain[800]')
main=main.replace('for(uint8_t i=0;i<64;i++)msg[i]=i;', 'for(uint8_t i=16;i<32;i++)nonce[i]=0x10+i;for(uint16_t i=0;i<800;i++)msg[i]=(uint8_t)i;')
main=main.replace('crypto_aead_encrypt(ct,&clen,msg,64,ad,16,0,nonce,key)','bench_encrypt(ct,&clen,msg,800,ad,16,nonce,key)').replace('crypto_aead_decrypt(plain,&plen,0,ct,80,ad,16,nonce,key)','bench_decrypt(plain,&plen,ct,800+bench_abytes(),ad,16,nonce,key)')
main=main.replace("tx('X');tx('M');tx('1');continue;", "tx('X');tx('8');tx('0');continue;")
main=main.replace("if(cmd!='e'&&cmd!='d')continue;", "if(cmd=='o'){uint16_t n=clen;tx(n&255);tx(n>>8);for(uint16_t i=0;i<n;i++)tx(ct[i]);continue;}if(cmd!='e'&&cmd!='d')continue;")
a="tx(0xA5);tx(cmd);tx((uint8_t)rc);for(uint8_t i=0;i<4;i++)tx(cycles>>(8*i));uint8_t n=cmd=='e'?80:64;tx(n);for(uint8_t i=0;i<n;i++)tx(cmd=='e'?ct[i]:plain[i]);"
b="""uint16_t n=cmd=='e'?clen:plen;uint32_t hash=2166136261UL;for(uint16_t i=0;i<n;i++){hash^=cmd=='e'?ct[i]:plain[i];hash*=16777619UL;}
 tx(0xA5);tx(cmd);tx((uint8_t)rc);for(uint8_t i=0;i<4;i++)tx(cycles>>(8*i));tx(n&255);tx(n>>8);for(uint8_t i=0;i<4;i++)tx(hash>>(8*i));"""
assert a in main;main=main.replace(a,b)
(out/'firmware-main.c').write_text(main)
results={}
for name in ['ascon','sipcon64','tinyjambu','xoodyak','giftcofb','grain','sparkle','elephant','isap','photonbeetle','romulus']:
 d=out/'build'/name;d.mkdir(parents=True,exist_ok=True);meta=json.loads((ref/f'{name}.json').read_text());args=meta['command'][1:];args=[x.replace(old,new) for x in args];args=[x for x in args if x not in ['-shared','-fPIC','-O2']];oi=args.index('-o');args=args[:oi];
 cmd=[str(tool/'avr-gcc'),'-mmcu=atxmega128d4','-DF_CPU=10000000UL','-Os','-fstack-usage','-Wl,-Map=firmware.map',str(out/'firmware-main.c'),*args,'-o','firmware.elf']
 r=subprocess.run(cmd,cwd=d,env=env,capture_output=True,text=True);(d/'build.log').write_text(r.stdout+r.stderr);(d/'command.json').write_text(json.dumps(cmd,indent=2))
 if r.returncode:results[name]={'state':'build_failed','error':r.stderr[-2500:]};print(name,'FAIL',r.stderr[-300:],flush=True);continue
 subprocess.run([str(tool/'avr-objcopy'),'-O','ihex','-R','.eeprom','firmware.elf','firmware.hex'],cwd=d,check=True)
 r=subprocess.run([str(tool/'avr-size'),'-A','firmware.elf'],cwd=d,capture_output=True,text=True,check=True);(d/'memory-sections.txt').write_text(r.stdout);sizes={}
 for line in r.stdout.splitlines():
  cols=line.split()
  if len(cols)>2 and cols[0].startswith('.'):sizes[cols[0]]=int(cols[1])
 results[name]={'state':'built','flash_bytes':sizes.get('.text',0)+sizes.get('.data',0),'static_ram_bytes':sizes.get('.data',0)+sizes.get('.bss',0),'firmware_sha256':hashlib.sha256((d/'firmware.hex').read_bytes()).hexdigest()};print(name,results[name],flush=True)
(out/'build-summary.json').write_text(json.dumps(results,indent=2)+'\n')
