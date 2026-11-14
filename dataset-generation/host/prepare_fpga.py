#!/usr/bin/env python3
"""Generate one adapter/top per algorithm; original cipher RTL is untouched."""
import argparse
import hashlib
import json
from pathlib import Path
from common import ALGORITHMS,ROOT,PROJECT
from patches import elephant,photonbeetle
from initialization import instrument, INITIALIZATION, POST_INIT_HOLD_CYCLES

def generate(name, dest):
    a=ALGORITHMS[name];dest.mkdir(parents=True,exist_ok=True)
    cipher=(ROOT/'hardware/rtl'/a.source).read_text()
    if name=='elephant':cipher=elephant(cipher)
    if name=='photonbeetle':cipher=photonbeetle(cipher)
    cipher=instrument(name,cipher)
    (dest/'cipher.v').write_text(cipher)
    ports='''input wire clk100mhz, reset_n, uart_rx, output wire uart_tx,
output wire trigger_out, reference_clk'''
    s=f'''module dataset_top({ports});
wire clk,locked;
wire clock_fb,clock_fb_buf,clock_unbuf;
MMCME2_BASE #(.CLKIN1_PERIOD(10.0),.CLKFBOUT_MULT_F(10.0),.DIVCLK_DIVIDE(1),.CLKOUT0_DIVIDE_F(100.0))
clock_manager(.CLKIN1(clk100mhz),.CLKFBIN(clock_fb_buf),.CLKFBOUT(clock_fb),.CLKOUT0(clock_unbuf),
 .LOCKED(locked),.PWRDWN(1'b0),.RST(!reset_n));
BUFG feedback_buffer(.I(clock_fb),.O(clock_fb_buf));
BUFG clock_buffer(.I(clock_unbuf),.O(clk));
(* ASYNC_REG="TRUE" *) reg [2:0] reset_sync=3'b111;
always @(posedge clk or negedge reset_n) begin
 if(!reset_n) reset_sync<=3'b111;
 else if(!locked) reset_sync<=3'b111;
 else reset_sync<={{reset_sync[1:0],1'b0}};
end
wire rst=reset_sync[2];
ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) clock_forward(.C(clk),.CE(1'b1),.D1(1'b1),.D2(1'b0),.R(1'b0),.S(1'b0),.Q(reference_clk));
wire [8191:0] request;wire [4095:0] result;wire start,busy,done;
wire [31:0] error,cycles,count;
wire core_init,allow_data;wire [31:0] init_cycles;
assign trigger_out=core_init;
initialization_window capture_window(clk,rst,start,core_init,allow_data,init_cycles);
control #(.ALGORITHM_ID({a.id})) controller(clk,rst,uart_rx,uart_tx,request,start,busy,done,result,error,cycles,count,init_cycles);
'''
    if a.block:
        s+=f'''wire crstn,cstart,dec,ready,valid,isad,last,ov,cdone;
wire adapter_ready=ready && allow_data;wire core_valid=valid && allow_data;
wire [127:0] key,nonce,tag;
wire [{a.block*8-1}:0] din,dout;
wire [4:0] nb,onb;
block_adapter #(.BLOCK({a.block})) adapter(clk,rst,start,request,result,busy,done,error,cycles,count,
 crstn,cstart,dec,key,nonce,adapter_ready,valid,din,nb,isad,last,ov,dout,onb,cdone,tag);
'''
        if a.block==8:s+='wire [3:0] onb4; assign onb={1\'b0,onb4};\n'
        outbytes='onb4' if a.block==8 else 'onb'
        inbytes='nb[3:0]' if a.block==8 else 'nb'
        s+=f'''{a.module} core(.clk(clk),.rst_n(crstn),.start(cstart),.decrypt(dec),.key(key),.npub(nonce),
 .init_trace(core_init),.din_ready(ready),.din_valid(core_valid),.din(din),.din_bytes({inbytes}),.din_ad(isad),.din_last(last),
 .dout_valid(ov),.dout(dout),.dout_bytes({outbytes}),.done(cdone),.tag(tag));
'''
    else:
        s+=f'''wire crst,pv,pr,sv,sr,ov,ol,ordy;wire [31:0] pd,sd,od;
wire adapter_pr=pr && allow_data;wire core_pv=pv && allow_data;
lwc_adapter adapter(clk,rst,start,request,result,busy,done,error,cycles,count,
 crst,pd,sd,pv,sv,adapter_pr,sr,od,ov,ol,ordy);
{a.module} core(.clk(clk),.rst(crst),.init_trace(core_init),.pdi_data(pd),.pdi_valid(core_pv),.pdi_ready(pr),
 .sdi_data(sd),.sdi_valid(sv),.sdi_ready(sr),.do_data(od),.do_valid(ov),.do_ready(ordy),.do_last(ol));
'''
    (dest/'dataset_top.v').write_text(s+'endmodule\n')
    paths=[ROOT/'hardware/rtl'/a.source,*sorted((PROJECT/'fpga/rtl').glob('*.v')),dest/'dataset_top.v',dest/'cipher.v',PROJECT/'host/patches.py',PROJECT/'host/prepare_fpga.py',PROJECT/'host/initialization.py',PROJECT/'fpga/constraints/nexys-a7-100t.xdc']
    manifest={'algorithm':name,'algorithm_id':a.id,'target_hz':10000000,'capture_phase':'initialization',
              'initialization_definition':INITIALIZATION[name][2], 'post_init_hold_cycles':POST_INIT_HOLD_CYCLES,
              'sources':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (dest/'sources.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return dest

def main():
    p=argparse.ArgumentParser();p.add_argument('--algorithms',nargs='+',choices=ALGORITHMS,default=list(ALGORITHMS));args=p.parse_args()
    for name in args.algorithms:print(generate(name,PROJECT/'build/fpga'/name))
if __name__=='__main__':main()
