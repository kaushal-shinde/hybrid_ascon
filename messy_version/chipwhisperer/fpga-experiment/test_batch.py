#!/usr/bin/env python3
"""Simulate real UART batch control: exact count, counters and stop-on-error."""
import sys,subprocess,tempfile
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from transport import frame
from prepare_batch import prepare_batch

def main():
 d=prepare_batch('ascon');work=Path(tempfile.mkdtemp(prefix='batch-controller-test-'))
 commands=[(frame(0xa5,4,0,0),0),(frame(0xa5,5,42,10000),500000)]
 expected=[frame(0x5a,0,0,0x42420101)]
 for addr,val in [(9,10000),(10,210000),(11,0),(12,0),(13,0)]:
  commands.append((frame(0xa5,4,addr,0),0));expected.append(frame(0x5a,0,addr,val))
 commands += [(frame(0xa5,1,0,1),0),(frame(0xa5,5,43,10000),2000)]
 expected.append(frame(0x5a,0,0,1))
 for addr,val in [(9,1),(10,21),(12,0),(13,1)]:
  commands.append((frame(0xa5,4,addr,0),0));expected.append(frame(0x5a,0,addr,val))
 commands.append((frame(0xa5,5,44,0),0));expected.append(frame(0x5a,3,44,0))
 stimulus=''
 for cmd,wait in commands:
  stimulus+='\n'.join(f"send_byte(8'h{b:02x});" for b in cmd)+f'\nrepeat({1100+wait}) @(negedge clk);\n'
 tb='''`timescale 1ns/1ps
module tb;
reg clk=0,rst=1,rx=1;wire tx;always #5 clk=~clk;
wire [8191:0] request;wire start;reg busy=0,done=0;reg [31:0] cycles=0;
control #(.ALGORITHM_ID(1),.UART_DIV(8)) dut(clk,rst,rx,tx,request,start,busy,done,4096'd0,{31'd0,request[0]},cycles,32'd1,32'd14);
wire valid;wire [7:0] data;uart_rx #(.DIV(8)) monitor(clk,rst,tx,valid,data);
reg [79:0] response=0;integer n=0,starts=0;
always @(posedge clk) begin
 if(valid) begin
  response[n*8+:8]=data;
  if(n==9) begin $display("REPLY %h",response);n=0;end else n=n+1;
 end
 if(start) begin
  if(busy) $fatal(1,"start while busy");
  starts=starts+1;busy<=1;cycles<=0;
 end
 if(busy) begin
  cycles<=cycles+1;
  if(cycles==20) begin busy<=0;done<=1;end
 end else done<=0;
end
task send_byte(input [7:0] b);
integer i;begin
 @(negedge clk);rx=0;repeat(8) @(negedge clk);
 for(i=0;i<8;i=i+1) begin rx=b[i];repeat(8) @(negedge clk);end
 rx=1;repeat(8) @(negedge clk);
end endtask
initial begin repeat(5) @(negedge clk);rst=0;
'''+stimulus+'''if(starts!=10001) $fatal(1,"wrong total start count");$finish;end
initial begin #20000000;$fatal(1,"watchdog");end
endmodule
'''
 (work/'tb.v').write_text(tb)
 for cmd in [['xvlog','--sv',str(d/'rtl/uart.v'),str(d/'rtl/control.v'),str(work/'tb.v')],['xelab','tb','-s','snapshot'],['xsim','snapshot','-runall']]:
  r=subprocess.run(cmd,cwd=work,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  if r.returncode:raise RuntimeError(r.stdout[-5000:])
 replies=[int(x.split()[1],16).to_bytes(10,'little') for x in r.stdout.splitlines() if x.startswith('REPLY ')]
 if replies!=expected:raise AssertionError(([x.hex() for x in replies],[x.hex() for x in expected]))
 print('PASS: exact 10000 operations, 64-bit cycle sum, error abort, zero-count rejection and CRC replies',flush=True)
if __name__=='__main__':main()
