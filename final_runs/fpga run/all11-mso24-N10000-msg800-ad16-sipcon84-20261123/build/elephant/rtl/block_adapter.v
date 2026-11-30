module block_adapter #(parameter BLOCK=16, WATCHDOG=20000000)(
 input wire clk,rst,start,input wire [8191:0] request,
 output wire [8191:0] result,output reg busy,done,
 output reg [31:0] error,cycles,count,
 output wire core_rst_n,core_start,decrypt,
 output wire [127:0] key,npub,
 input wire din_ready,
 output wire din_valid,
 output reg [BLOCK*8-1:0] din,
 output wire [4:0] din_bytes,
 output wire din_ad,din_last,
 input wire dout_valid,input wire [BLOCK*8-1:0] dout,
 input wire [4:0] dout_bytes,input wire core_done,input wire [127:0] tag
);
 reg [2:0] state;
 reg phase_ad;
 reg [9:0] pos,opos;
 integer k;
 reg [127:0] result_tag;
 genvar byte_index;
 generate for(byte_index=0;byte_index<1024;byte_index=byte_index+1) begin: result_bytes
  if(byte_index<800) begin: payload
   reg [7:0] value;
   wire [9:0] relative_byte=byte_index-opos;
   always @(posedge clk) begin
    if(rst || (state==0 && start)) value<=0;
    else if(dout_valid && busy && relative_byte<dout_bytes)
     value<=dout[relative_byte[$clog2(BLOCK)-1:0]*8+:8];
   end
   assign result[byte_index*8+:8]=value;
  end else if(byte_index<816) begin: authentication
   assign result[byte_index*8+:8]=result_tag[(byte_index-800)*8+:8];
  end else begin: unused_byte
   assign result[byte_index*8+:8]=8'd0;
  end
 end endgenerate
 wire [31:0] adlen=request[32+:32],mlen=request[64+:32];
 wire [9:0] length=phase_ad?adlen[9:0]:mlen[9:0];
 wire [9:0] remain=length-pos;
 wire [10:0] input_base=(phase_ad?11'd64:11'd128)+{1'b0,pos};
 assign core_rst_n=!(rst || state==1);
 assign core_start=state==2;
 assign decrypt=request[0];
 assign key=request[128+:128];assign npub=request[256+:128];
 assign din_valid=state==3;
 assign din_ad=phase_ad;
 assign din_last=remain<BLOCK;
 assign din_bytes=remain>=BLOCK?BLOCK:remain[4:0];
 always @* begin
  din=0;
  for(k=0;k<BLOCK;k=k+1)
   if(k<remain) din[k*8+:8]=request[(input_base+k)*8+:8];
 end
 always @(posedge clk) begin
  if(rst) begin state<=0;busy<=0;done<=0;result_tag<=0;cycles<=0;error<=0;count<=0;phase_ad<=0;pos<=0;opos<=0;end
  else begin
   done<=0;
   if(busy) cycles<=cycles+1;
   if(busy && cycles>=WATCHDOG) begin state<=0;busy<=0;done<=1;error<=1;end
   else begin
    if(dout_valid && busy) begin
     opos<=opos+dout_bytes;
    end
    case(state)
     0:if(start) begin
      result_tag<=0;cycles<=0;error<=0;count<=0;pos<=0;opos<=0;phase_ad<=adlen!=0;
      if(adlen>64 || mlen>800) begin error<=2;done<=1;end
      else begin busy<=1;state<=1;end
     end
     1:state<=2;
     2:state<=3;
     3:if(din_ready) begin
      if(din_last) begin
       pos<=0;
       if(phase_ad) phase_ad<=0;
       else state<=4;
      end else pos<=pos+BLOCK;
     end
     4:if(core_done) begin
      result_tag<=tag;count<=204;
      if(decrypt && tag!=request[7680+:128]) error<=4;
      state<=0;busy<=0;done<=1;
     end
    endcase
   end
  end
 end
endmodule
