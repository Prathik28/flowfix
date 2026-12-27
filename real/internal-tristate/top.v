module tri_mux(input clk, input sel, input a, input b, output reg y);
  wire n;
  assign n = sel ? a : 1'bz;
  assign n = sel ? 1'bz : b;
  always @(posedge clk) y <= n;
endmodule
