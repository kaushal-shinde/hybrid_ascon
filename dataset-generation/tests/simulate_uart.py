#!/usr/bin/env python3
"""Exercise actual UART/control RTL: framing, CRC, register I/O and quiet RUN."""
from pathlib import Path
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from common import PROJECT
from transport import frame


def main():
    work=Path(tempfile.mkdtemp(prefix='nexys-uart-sim-'))
    commands=[frame(0xa5,4,0,0),frame(0xa5,1,23,0x89abcdef),frame(0xa5,3,0,0)]
    bad=bytearray(frame(0xa5,1,23,0));bad[-1]^=1;commands.append(bytes(bad))
    commands += [frame(0xa5,2,1234,0),frame(0xa5,4,4,0),frame(0xa5,4,5,0),frame(0xa5,4,7,0),frame(0xa5,4,8,0)]
    stimulus=''
    for index,cmd in enumerate(commands):
        stimulus+='\n'.join(f'send_byte(8\'h{b:02x});' for b in cmd)+'\n'
        stimulus+='repeat(1100) @(negedge clk);\n'
    tb='''`timescale 1ns/1ps
module tb;
reg clk=0,rst=1,rx=1;wire tx;always #5 clk=~clk;
wire [8191:0] request;wire start;reg busy=0,done=0;reg [31:0] cycles=0;
wire [4095:0] result={4064'd0,request[23*32+:32]};
control #(.ALGORITHM_ID(1),.UART_DIV(8)) dut(clk,rst,rx,tx,request,start,busy,done,result,32'd0,cycles,32'd1,32'd14);
wire valid;wire [7:0] data;
uart_rx #(.DIV(8)) monitor(clk,rst,tx,valid,data);
reg [79:0] response=0;integer n=0;
always @(posedge clk) begin
 if(valid) begin
  response[n*8+:8]=data;
  if(n==9) begin $display("REPLY %h",response);n=0;end else n=n+1;
 end
 if(start) begin busy<=1;cycles<=0;end
 if(busy) begin
  if(!tx) $fatal(1,"UART TX activity during crypto trigger");
  cycles<=cycles+1;
  if(cycles==20) begin busy<=0;done<=1;end
 end else done<=0;
end
task send_byte(input [7:0] b);
integer i;
begin
 @(negedge clk);rx=0;repeat(8) @(negedge clk);
 for(i=0;i<8;i=i+1) begin rx=b[i];repeat(8) @(negedge clk);end
 rx=1;repeat(8) @(negedge clk);
end endtask
initial begin repeat(5) @(negedge clk);rst=0;
'''+stimulus+'''$finish;end
initial begin #10000000;$fatal(1,"watchdog");end
endmodule
'''
    (work/'tb.v').write_text(tb)
    output=''
    for cmd in (['xvlog','--sv',str(PROJECT/'fpga/rtl/uart.v'),str(PROJECT/'fpga/rtl/control.v'),str(work/'tb.v')],
                ['xelab','tb','-s','snapshot'],['xsim','snapshot','-runall']):
        process=subprocess.run(cmd,cwd=work,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if process.returncode:raise RuntimeError(process.stdout)
        output=process.stdout
    replies=[int(line.split()[1],16).to_bytes(10,'little') for line in output.splitlines() if line.startswith('REPLY ')]
    expected=[frame(0x5a,0,0,0x44530201),frame(0x5a,0,23,0x89abcdef),frame(0x5a,0,0,0x89abcdef),
              frame(0x5a,1,23,0),frame(0x5a,0,1234,1234)]
    # INFO address is echoed, while the payload carries the stored RUN sequence.
    expected[-1]=frame(0x5a,0,4,1234)
    expected.extend([frame(0x5a,0,5,0),frame(0x5a,0,7,14),frame(0x5a,0,8,65536)])
    if replies!=expected:raise AssertionError(([x.hex() for x in replies],[x.hex() for x in expected],output[-3000:]))
    print('UART/control: PASS CRC, word echo/readback, identity, quiet RUN and sequence checks')
if __name__=='__main__':main()
