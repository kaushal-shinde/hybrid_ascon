// Fixed 10-byte CRC-protected UART packets. RUN deliberately sends no reply.
// Host reads status/output only after waveform acquisition has ended.
module control #(parameter ALGORITHM_ID=1, UART_DIV=87)(
 input wire clk,rst,rx,output wire tx,
 output wire [8191:0] request,output reg start,
 input wire busy,done,input wire [4095:0] result,
 input wire [31:0] error,cycles,count,init_cycles
);
 wire rx_valid,tx_busy;wire [7:0] rx_data;
 reg tx_valid;reg [7:0] tx_data;
 uart_rx #(.DIV(UART_DIV)) receiver(clk,rst,rx,rx_valid,rx_data);
 uart_tx #(.DIV(UART_DIV)) sender(clk,rst,tx_valid,tx_data,tx,tx_busy);
 reg [79:0] packet,reply;
 reg [3:0] ri,ti;
 reg [2:0] state;
 reg [31:0] age,seq;
 reg [7:0] quiet;
 reg pending;
 reg batch_active;
 reg [31:0] batch_remaining,batch_completed,batch_errors;
 reg [63:0] batch_cycles,batch_elapsed;

 wire [7:0] op=packet[15:8];
 wire [15:0] addr=packet[31:16];
 wire [31:0] value=packet[63:32];
 function [15:0] crc;
  input [63:0] data;
  reg [15:0] c;reg [7:0] b;integer i,j;
  begin
   c=16'hffff;
   for(i=0;i<8;i=i+1) begin
    b=data[i*8+:8];c=c^{b,8'b0};
    for(j=0;j<8;j=j+1) c=c[15]?(c<<1)^16'h1021:c<<1;
   end
   crc=c;
  end
 endfunction
 wire crc_ok=(crc(packet[63:0])==packet[79:64]);
 wire write_enable=(state==1 && crc_ok && op==1 && !busy && !pending && !start && !batch_active);
 task respond;
  input [7:0] status;input [31:0] payload;
  begin reply[63:0]<={payload,addr,status,8'h5a};state<=2;end
 endtask
 always @(posedge clk) begin
  if(rst) begin start<=0;tx_valid<=0;tx_data<=0;packet<=0;reply<=0;ri<=0;ti<=0;state<=0;age<=0;seq<=0;pending<=0;quiet<=0;batch_active<=0;batch_remaining<=0;batch_completed<=0;batch_errors<=0;batch_cycles<=0;batch_elapsed<=0;end
  else begin
   start<=0;tx_valid<=0;
   if(batch_active) batch_elapsed<=batch_elapsed+1;
   if(batch_active && done) begin
    batch_completed<=batch_completed+1;
    batch_cycles<=batch_cycles+cycles;
    if(error!=0) begin
     batch_errors<=batch_errors+1;batch_remaining<=0;batch_active<=0;
    end else if(batch_remaining==1) begin
     batch_remaining<=0;batch_active<=0;
    end else begin
     batch_remaining<=batch_remaining-1;pending<=1;quiet<=0;
    end
   end
   if(pending) begin
    if(quiet==0) begin start<=1;pending<=0;end else quiet<=quiet-1;
   end
   if(ri!=0) begin age<=age+1;if(age>=1000000) begin ri<=0;age<=0;end end
   case(state)
    0:if(rx_valid) begin
     age<=0;
     if(ri==0) begin if(rx_data==8'ha5) begin packet[7:0]<=rx_data;ri<=1;end end
     else begin packet[ri*8+:8]<=rx_data;
      if(ri==9) begin ri<=0;state<=1;end else ri<=ri+1;
     end
    end
    1:begin
     if(!crc_ok) respond(1,0);
     else case(op)
      1:if(busy || pending || start || batch_active) respond(2,0);
        else if(addr>=256) respond(3,0);
        else begin respond(0,value);end
      2:if(busy || pending || start || batch_active) respond(2,0);
        else begin seq<=addr;pending<=1;quiet<=64;state<=0;end
      5:if(busy || pending || start || batch_active) respond(2,0);
        else if(value==0 || value>1000000) respond(3,0);
        else begin
         seq<=addr;batch_active<=1;batch_remaining<=value;
         batch_completed<=0;batch_errors<=0;batch_cycles<=0;batch_elapsed<=0;
         pending<=1;quiet<=64;state<=0;
        end
      3:if(addr>=128) respond(3,0);else respond(0,result[addr[6:0]*32+:32]);
      4:case(addr)
         0:respond(0,32'h42420100 | ALGORITHM_ID);
         1:respond(0,{31'd0,(busy || pending || start || batch_active)});
         2:respond(0,cycles);
         3:respond(0,count);
         4:respond(0,seq);
         5:respond(0,error);
         6:respond(0,10000000);
         7:respond(0,init_cycles);
         8:respond(0,0);
         9:respond(0,batch_completed);
         10:respond(0,batch_cycles[31:0]);
         11:respond(0,batch_cycles[63:32]);
         12:respond(0,{31'd0,batch_active});
         13:respond(0,batch_errors);
         14:respond(0,batch_elapsed[31:0]);
         15:respond(0,batch_elapsed[63:32]);
         default:respond(3,0);
        endcase
      default:respond(3,0);
     endcase
    end
    2:begin reply[79:64]<=crc(reply[63:0]);ti<=0;state<=3;end
    3:if(!tx_busy && !tx_valid) begin
      if(ti==10) state<=0;
      else begin tx_data<=reply[ti*8+:8];tx_valid<=1;ti<=ti+1;end
    end
   endcase
  end
 end
// Decode one word enable instead of a variable write into an 8192-bit vector.
 genvar word_index;
 generate for(word_index=0;word_index<256;word_index=word_index+1) begin: input_words
  reg [31:0] word_value;
  always @(posedge clk) begin
   if(rst) word_value<=0;
   else if(write_enable && addr==word_index)
    word_value<=value;
  end
  assign request[word_index*32+:32]=word_value;
 end endgenerate
endmodule
