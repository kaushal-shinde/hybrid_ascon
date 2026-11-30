// 8N1 at CLK_HZ / DIV. At 10 MHz DIV=87 gives 114943 baud.
module uart_rx #(parameter DIV=87)(input wire clk,rst,rx,output reg valid,output reg [7:0] data);
 (* ASYNC_REG="TRUE" *) reg [1:0] sync;
 reg [15:0] timer;reg [3:0] state;reg [7:0] bits;
 always @(posedge clk) begin
  sync<={sync[0],rx};valid<=0;
  if(rst) begin state<=0;timer<=0;bits<=0;data<=0;sync<=3;end
  else case(state)
   0:if(!sync[1]) begin timer<=DIV/2;state<=1;end
   1:if(timer==0) begin
      if(!sync[1]) begin timer<=DIV-1;state<=2;end else state<=0;
     end else timer<=timer-1;
   10:if(timer==0) begin
       if(sync[1]) begin data<=bits;valid<=1;end
       state<=0;
      end else timer<=timer-1;
   default:if(timer==0) begin bits[state-2]<=sync[1];state<=state+1;timer<=DIV-1;end else timer<=timer-1;
  endcase
 end
endmodule
module uart_tx #(parameter DIV=87)(input wire clk,rst,valid,input wire [7:0] data,output reg tx,busy);
 reg [9:0] shift;reg [15:0] timer;reg [3:0] remaining;
 always @(posedge clk) begin
  if(rst) begin tx<=1;busy<=0;timer<=0;remaining<=0;shift<=10'h3ff;end
  else if(!busy) begin
   if(valid) begin shift<={1'b1,data,1'b0};tx<=0;busy<=1;timer<=DIV-1;remaining<=10;end
  end else if(timer==0) begin
   if(remaining==1) begin tx<=1;busy<=0;end
   else begin shift<={1'b1,shift[9:1]};tx<=shift[1];remaining<=remaining-1;timer<=DIV-1;end
  end else timer<=timer-1;
 end
endmodule
