module dataset_top(input wire clk100mhz, reset_n, uart_rx, output wire uart_tx,
output wire trigger_out, reference_clk);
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
 else reset_sync<={reset_sync[1:0],1'b0};
end
wire rst=reset_sync[2];
ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) clock_forward(.C(clk),.CE(1'b1),.D1(1'b1),.D2(1'b0),.R(1'b0),.S(1'b0),.Q(reference_clk));
wire [8191:0] request;wire [8191:0] result;wire start,busy,done;
wire [31:0] error,cycles,count;
wire core_init,allow_data;wire [31:0] init_cycles;
assign trigger_out=busy;
wire unused_window_allow;
assign allow_data=1'b1;
initialization_window #(.HOLD_CYCLES(0)) capture_window(clk,rst,start,core_init,unused_window_allow,init_cycles);
control #(.ALGORITHM_ID(10)) controller(clk,rst,uart_rx,uart_tx,request,start,busy,done,result,error,cycles,count,init_cycles);
wire crst,pv,pr,sv,sr,ov,ol,ordy;wire [31:0] pd,sd,od;
wire adapter_pr=pr && allow_data;wire core_pv=pv && allow_data;
lwc_adapter adapter(clk,rst,start,request,result,busy,done,error,cycles,count,
 crst,pd,sd,pv,sv,adapter_pr,sr,od,ov,ol,ordy);
photonbeetle_lwc core(.clk(clk),.rst(crst),.init_trace(core_init),.pdi_data(pd),.pdi_valid(core_pv),.pdi_ready(pr),
 .sdi_data(sd),.sdi_valid(sv),.sdi_ready(sr),.do_data(od),.do_valid(ov),.do_ready(ordy),.do_last(ol));
endmodule
