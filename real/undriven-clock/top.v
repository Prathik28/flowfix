module child(input c, input d, output reg q);
  always @(posedge c) q <= d;
endmodule
module top(input clk, input d, input e, output q, output reg r);
  child u(.c(wb_clk), .d(d), .q(q));
  always @(posedge clk) r <= e;
endmodule
