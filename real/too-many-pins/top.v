module wide(input clk, input [511:0] d, output reg [511:0] q);
  always @(posedge clk) q <= d;
endmodule
