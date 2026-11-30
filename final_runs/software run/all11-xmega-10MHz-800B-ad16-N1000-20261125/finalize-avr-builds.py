from pathlib import Path
import subprocess,json,hashlib,os
p=Path('final_runs/software run/all11-xmega-10MHz-800B-ad16-N1000-20261125').resolve();f=p/'references/tinyjambu/encrypt.c';s=f.read_text();f.write_text('#include <stdint.h>\n'+s.replace('unsigned int','uint32_t'))
f=p/'firmware-main.c';s=f.read_text();s=s.replace('int main(void){','''extern unsigned char __heap_start;
static void paint_stack(void){uint8_t *p=&__heap_start;uint16_t stop=SP-32;while((uint16_t)p<stop)*p++=0xA7;}
static uint16_t peak_stack(void){uint8_t *p=&__heap_start;uint16_t stop=SP-32;while((uint16_t)p<stop && *p==0xA7)p++;return RAMEND-(uint16_t)p+1;}
int main(void){''');s=s.replace('TCC0.CTRLA=0;TCC0.CNT=0;', 'paint_stack();TCC0.CTRLA=0;TCC0.CNT=0;');s=s.replace('uint16_t n=cmd==', 'uint16_t stack=peak_stack();uint16_t n=cmd==');s=s.replace('tx(hash>>(8*i));','tx(hash>>(8*i));tx(stack&255);tx(stack>>8);');f.write_text(s)
summary=json.loads((p/'build-summary.json').read_text());tool='/tmp/xmega-toolchain/root/usr/bin/';env=os.environ.copy();env['PATH']=tool+':'+env['PATH']
for name,d in summary.items():
 b=p/'build'/name;cmd=json.loads((b/'command.json').read_text());r=subprocess.run(cmd,cwd=b,env=env,capture_output=True,text=True);(b/'build.log').write_text(r.stdout+r.stderr);r.check_returncode();subprocess.run([tool+'avr-objcopy','-O','ihex','-R','.eeprom','firmware.elf','firmware.hex'],cwd=b,check=True)
 r=subprocess.run([tool+'avr-size','-A','firmware.elf'],cwd=b,capture_output=True,text=True,check=True);(b/'memory-sections.txt').write_text(r.stdout);sizes={}
 for l in r.stdout.splitlines():
  x=l.split()
  if len(x)>2 and x[0].startswith('.'):sizes[x[0]]=int(x[1])
 d.update(flash_bytes=sizes.get('.text',0)+sizes.get('.data',0),static_ram_bytes=sizes.get('.data',0)+sizes.get('.bss',0),firmware_sha256=hashlib.sha256((b/'firmware.hex').read_bytes()).hexdigest())
 # Rebuild host oracle from the same frozen C sources, including AVR portability correction.
 original=json.loads((p/'references'/f'{name}.json').read_text())['command'];old=str(Path.cwd()/'final_runs/runs/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/references');new=str(p/'references');cmd=[x.replace(old,new) for x in original];subprocess.run(cmd,capture_output=True,check=True)
 print(name,'built',d['flash_bytes'],'flash',d['static_ram_bytes'],'static RAM',flush=True)
(p/'build-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
manifest={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (p/'references').rglob('*') if f.is_file() and f.suffix in ['.h','.c']};(p/'source-hashes.json').write_text(json.dumps(manifest,indent=2)+'\n')
