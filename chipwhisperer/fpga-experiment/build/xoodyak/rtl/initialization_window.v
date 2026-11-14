// Prevent later AD/message activity from entering a fixed-length ADC record.
// The marker is emitted by the cipher, not inferred from total adapter busy time.
module initialization_window #(parameter HOLD_CYCLES=65536)(
 input wire clk,rst,start,marker,
 output wire allow_data,
 output reg [31:0] init_cycles
);
 reg [1:0] state;
 reg [31:0] remaining;
 assign allow_data=(state==0 || state==3);
 always @(posedge clk) begin
  if(rst || start) begin state<=0;remaining<=0;init_cycles<=0;end
  else case(state)
   0:if(marker) begin state<=1;init_cycles<=1;end
   1:if(marker) init_cycles<=init_cycles+1;
     else begin state<=2;remaining<=HOLD_CYCLES;end
   2:if(remaining==0) state<=3;else remaining<=remaining-1;
   3:state<=3;
  endcase
 end
endmodule
