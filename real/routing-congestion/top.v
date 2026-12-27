module top(input clk, input [31:0] a, input [31:0] b, output reg [63:0] y);
  always @(posedge clk) y <= a * b;
endmodule
