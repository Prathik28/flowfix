module nolatch(input clk, input a, input b, output reg y);
  reg t;
  always_latch t = a & b;
  always @(posedge clk) y <= t;
endmodule
