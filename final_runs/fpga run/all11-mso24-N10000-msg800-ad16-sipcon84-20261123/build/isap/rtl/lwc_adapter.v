// Replay preloaded words at handshake speed; UART is inactive during trigger.
module lwc_adapter #(parameter WATCHDOG=20000000)(
 input wire clk, rst, start,
 input wire [8191:0] request,
 output reg [8191:0] result,
 output reg busy, done,
 output reg [31:0] error, cycles, count,
 output wire core_rst,
 output wire [31:0] pdi_data,sdi_data,
 output wire pdi_valid,sdi_valid,
 input wire pdi_ready,sdi_ready,
 input wire [31:0] do_data,
 input wire do_valid,do_last,
 output wire do_ready
);
 reg [2:0] state;
 reg [8:0] si,pi;
 wire [31:0] sn=request[0+:32],pn=request[32+:32];
 assign core_rst=rst || state==1;
 assign sdi_data=request[(16+si)*32+:32];
 assign pdi_data=request[(32+pi)*32+:32];
 assign sdi_valid=state==2 && si<sn;
 assign pdi_valid=state==3 && pi<pn;
 assign do_ready=state==3;
 always @(posedge clk) begin
  if(rst) begin state<=0;busy<=0;done<=0;error<=0;cycles<=0;count<=0;si<=0;pi<=0;result<=0;end
  else begin
   done<=0;
   if(busy) cycles<=cycles+1;
   if(busy && cycles>=WATCHDOG) begin error<=1;busy<=0;done<=1;state<=0;end
   else case(state)
    0:if(start) begin
      result<=0;count<=0;cycles<=0;error<=0;si<=0;pi<=0;
      if(sn<2 || sn>16 || pn<2 || pn>224) begin error<=2;done<=1;end
      else begin state<=1;busy<=1;end
    end
    1:state<=2;
    2:if(sdi_valid && sdi_ready) begin si<=si+1;if(si+1==sn) state<=3;end
    3:begin
      if(pdi_valid && pdi_ready) pi<=pi+1;
      if(do_valid) begin
       if(count>=256) begin error<=3;busy<=0;done<=1;state<=0;end
       else begin
        result[count*32+:32]<=do_data;count<=count+1;
        if(do_last) begin
         if(do_data[31:28]!=4'he) error<=4;
         busy<=0;done<=1;state<=0;
        end
       end
      end
    end
   endcase
  end
 end
endmodule
