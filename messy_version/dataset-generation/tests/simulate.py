#!/usr/bin/env python3
"""Vivado xsim integration: real core + adapter + C oracle, both directions."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from common import ALGORITHMS,PROJECT,ROOT,Reference,inputs,request_words,decode_lwc
from prepare_fpga import generate


def run(cmd,work):
    result=subprocess.run(cmd,cwd=work,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(' '.join(cmd)+'\n'+result.stdout[-12000:])
    return result.stdout


def check(name,work):
    work.mkdir(parents=True,exist_ok=True)
    a=ALGORITHMS[name];reference=Reference(name)
    generated=generate(name,PROJECT/'build/fpga'/name)
    source=(generated/'dataset_top.v').read_text()
    # Use exactly the generated adapter wiring, replacing physical clock/UART with stimulus.
    body=source[source.index('wire [8191:0] request;'):]
    body=body.replace('wire [8191:0] request;','reg [8191:0] request;').replace('wire start,busy,done;','reg start;wire busy,done;')
    body=body.replace('assign trigger_out=core_init;','')
    body='\n'.join(line for line in body.splitlines() if not line.startswith('control #'))
    body=body.rsplit('endmodule',1)[0]
    cases=[]
    lengths=[(0,0),(0,16),(1,1),(4,0),(8,8),(16,16),(17,17),(32,16),(64,64)]
    if name!='elephant':lengths.append((256,64))
    for index,(ml,al) in enumerate(lengths):
        record=inputs(bytes(32),name,index,100,'random',ml,al)
        encrypted=reference.call('enc',record['key'],record['nonce'],record['ad'],record['plaintext'])
        ct,tag=encrypted[:-a.tag],encrypted[-a.tag:]
        for mode in ('enc','dec'):
            data=record['plaintext'] if mode=='enc' else ct
            cases.append((mode,record,ct,tag,False,request_words(name,mode,record['key'],record['nonce'],record['ad'],data,tag)))
        if index in (0,5):
            bad=bytes([tag[0]^1])+tag[1:]
            cases.append(('dec',record,ct,bad,True,request_words(name,'dec',record['key'],record['nonce'],record['ad'],ct,bad)))
    init=''
    expected_end='core.S_WAIT' if a.block else 'core.S_PDI_AHDR'
    for i,case in enumerate(cases):
        words=case[-1]+[0]*(256-len(case[-1]))
        (work/f'input-{i}.hex').write_text('\n'.join(f'{w:08x}' for w in words)+'\n')
        init+=f'''$readmemh("input-{i}.hex",memory);
for(j=0;j<256;j=j+1) request[j*32+:32]=memory[j];
marker_rises=0;observed_cycles=0;
@(negedge clk);start=1;@(negedge clk);start=0;
wait(done);@(negedge clk);
if(marker_rises!=1 || observed_cycles!=init_cycles || init_cycles==0)
 $fatal(1,"Initialization marker count/duration failed");
if(cycles<=init_cycles+65536) $fatal(1,"Initialization hold did not precede operation completion");
$display("INIT {i} %0d",init_cycles);
$display("RESULT {i} %0d %0d %0d %h",error,cycles,count,result);
repeat(3) @(negedge clk);
'''
    tb='''`timescale 1ns/1ps
module tb;
reg clk=0,rst=1;
always #5 clk=~clk;
reg [31:0] memory[0:255];integer j;
'''+body+f'''
integer marker_rises=0,observed_cycles=0;reg previous_marker=0;
always @(posedge clk) begin
 if(core_init) begin
  observed_cycles=observed_cycles+1;
  if(!previous_marker) marker_rises=marker_rises+1;
 end
 if(previous_marker && !core_init && core.fsm!={expected_end})
  $fatal(1,"Initialization ended outside the pre-AD boundary");
 if(!allow_data && !core_init && core.fsm!={expected_end})
  $fatal(1,"Core advanced into payload processing during capture hold");
 previous_marker=core_init;
end
'''+'''initial begin request=0;start=0;repeat(4) @(negedge clk);rst=0;
'''+init+'''$finish;end
initial begin #1000000000; $fatal(1,"Simulation watchdog");end
endmodule
'''
    (work/'tb.v').write_text(tb)
    rtl=[str(generated/'cipher.v'),str(PROJECT/'fpga/rtl/block_adapter.v'),str(PROJECT/'fpga/rtl/lwc_adapter.v'),str(PROJECT/'fpga/rtl/initialization_window.v'),str(work/'tb.v')]
    run(['xvlog','--sv',*rtl],work)
    run(['xelab','tb','-s','test_snapshot'],work)
    output=run(['xsim','test_snapshot','-runall'],work)
    found=0
    for line in output.splitlines():
        if not line.startswith('RESULT '):continue
        _,index,err,cycles,count,blob=line.split();i=int(index);err=int(err);count=int(count)
        mode,record,ct,tag,bad,_=cases[i]
        if bad:
            if err!=4:raise AssertionError((name,i,'bad tag not rejected',err))
        else:
            if err:raise AssertionError((name,i,'adapter failed',err,cycles))
            raw=int(blob,16).to_bytes(512,'little')
            if a.block:
                data=raw[:len(record['plaintext'])];actual_tag=raw[256:272]
            else:
                seg=decode_lwc([int.from_bytes(raw[k:k+4],'little') for k in range(0,count*4,4)])
                data=seg.get(5 if mode=='enc' else 4,b'');actual_tag=seg.get(8,b'')
            expected=ct if mode=='enc' else record['plaintext']
            if data!=expected or ((a.block or mode=='enc') and actual_tag!=tag):
                raise AssertionError((name,i,mode,'C/RTL mismatch',data.hex(),expected.hex(),actual_tag.hex(),tag.hex()))
        found+=1
    if found!=len(cases):raise AssertionError((name,'incomplete simulator output',found,len(cases),output[-2000:]))
    print(f'{name}: PASS {found} initialization/core cases (marker, hold, enc/dec, boundaries, bad tags)',flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--algorithms',nargs='+',choices=ALGORITHMS,default=list(ALGORITHMS));p.add_argument('--work',type=Path,default=Path(tempfile.mkdtemp(prefix='nexys-dataset-sim-')));args=p.parse_args()
    for name in args.algorithms:check(name,args.work/name)
if __name__=='__main__':main()
