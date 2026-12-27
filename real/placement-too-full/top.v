module alu(input clk, input [31:0] a, input [31:0] b, input [1:0] op, output reg [31:0] y);
  always @(posedge clk)
    case (op)
      2'd0: y <= a + b;
      2'd1: y <= a - b;
      2'd2: y <= a * b;
      default: y <= a ^ b;
    endcase
endmodule
