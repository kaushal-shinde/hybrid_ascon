from pathlib import Path
import re,subprocess,json,hashlib,os,ctypes,shutil
p=Path('final_runs/software run/all11-xmega-10MHz-800B-ad16-N1000-20261125').resolve();shutil.copy2(p/'references/grain.so','/tmp/grain-original.so')
f=p/'references/grain/grain128aead-v2.c';s=f.read_text();start=s.index('void init_data(');end=s.index('\nunsigned char next_lfsr_fb',start)
s=s[:start]+'''/* AVR portability: packed message bits, same reference bit order. */
static unsigned char message_bit(const unsigned char *p, unsigned long long i){return (p[i/8]>>(7-(i%8)))&1;}
void init_data(grain_data *data, const unsigned char *msg, unsigned long long msg_len)
{
 data->message=(unsigned char*)calloc(msg_len+1,1);
 if(!data->message)abort();
 memcpy(data->message,msg,msg_len);
 data->message[msg_len]=0x80;
 data->msg_len=8*msg_len+1;
}
''' + s[end:]
s=s.replace('data.message[m_cnt++]','message_bit(data.message,m_cnt++)').replace('data.message[ac_cnt++]','message_bit(data.message,ac_cnt++)').replace('data.message[c_cnt]','message_bit(data.message,c_cnt)')
s=s.replace('if (memcmp(grain.auth_acc, &data.message[8*(clen-8)], 64) != 0) {','unsigned char tag_difference=0;\n for(unsigned int j=0;j<64;j++)tag_difference |= grain.auth_acc[j]^message_bit(data.message,8*(clen-8)+j);\n if (tag_difference != 0) {');f.write_text(s)
f=p/'firmware-main.c';s=f.read_text().replace('#include <string.h>','#include <string.h>\n#include <stdlib.h>');s=s.replace('uint8_t *p=&__heap_start;', 'uint8_t *p=(uint8_t*)(RAMEND-2048+1);');s=s.replace('int main(void){','int main(void){\n __malloc_heap_end=(char*)(RAMEND-2048);');f.write_text(s)
summary=json.loads((p/'build-summary.json').read_text());env=os.environ.copy();tool='/tmp/xmega-toolchain/root/usr/bin/';env['PATH']=tool+':'+env['PATH']
for name,d in summary.items():
 b=p/'build'/name;cmd=json.loads((b/'command.json').read_text());r=subprocess.run(cmd,cwd=b,env=env,capture_output=True,text=True);(b/'build.log').write_text(r.stdout+r.stderr);r.check_returncode();subprocess.run([tool+'avr-objcopy','-O','ihex','-R','.eeprom','firmware.elf','firmware.hex'],cwd=b,check=True)
 r=subprocess.run([tool+'avr-size','-A','firmware.elf'],cwd=b,capture_output=True,text=True,check=True);(b/'memory-sections.txt').write_text(r.stdout);sizes={}
 for l in r.stdout.splitlines():
  x=l.split()
  if len(x)>2 and x[0].startswith('.'):sizes[x[0]]=int(x[1])
 d.update(flash_bytes=sizes.get('.text',0)+sizes.get('.data',0),static_ram_bytes=sizes.get('.data',0)+sizes.get('.bss',0),firmware_sha256=hashlib.sha256((b/'firmware.hex').read_bytes()).hexdigest())
 if name=='grain':
  cmd=json.loads((p/'references/grain.json').read_text())['command'];old=str(Path.cwd()/'final_runs/runs/all11-mso24-N10000-msg800-ad16-sipcon84-20261123/references');cmd=[x.replace(old,str(p/'references')) for x in cmd];subprocess.run(cmd,capture_output=True,check=True)
 print(name,'rebuilt',flush=True)
(p/'build-summary.json').write_text(json.dumps(summary,indent=2)+'\n');(p/'source-hashes.json').write_text(json.dumps({str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (p/'references').rglob('*') if f.is_file() and f.suffix in ['.c','.h']},indent=2)+'\n')
# Compare packed Grain with the original, including empty, partial and 800-byte payloads.
a=ctypes.CDLL('/tmp/grain-original.so');b=ctypes.CDLL(str(p/'references/grain.so'))
for size in [0,1,7,8,16,64,800]:
 data=bytes(i&255 for i in range(size));ad=bytes(range(16));key=bytes(range(16));nonce=bytes(range(16,28));outs=[]
 for lib in [a,b]:
  out=ctypes.create_string_buffer(size+8);n=ctypes.c_ulonglong();rc=lib.bench_encrypt(out,ctypes.byref(n),data,ctypes.c_ulonglong(size),ad,ctypes.c_ulonglong(16),nonce,key);assert rc==0;outs.append(out.raw[:n.value])
 assert outs[0]==outs[1],size
 dec=ctypes.create_string_buffer(max(1,size));n=ctypes.c_ulonglong();assert b.bench_decrypt(dec,ctypes.byref(n),outs[0],ctypes.c_ulonglong(len(outs[0])),ad,ctypes.c_ulonglong(16),nonce,key)==0;assert dec.raw[:n.value]==data
print('PASS packed Grain host equivalence: 7 message lengths, encrypt/decrypt',flush=True)
(p/'grain-packing-validation.json').write_text(json.dumps({'state':'passed','lengths':[0,1,7,8,16,64,800],'method':'original vs packed ciphertext/tag; packed decrypt original ciphertext','message_storage':'msg_len+1 bytes instead of 8*msg_len+1'},indent=2)+'\n')
