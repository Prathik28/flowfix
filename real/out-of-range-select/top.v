module top #(parameter N = 16, parameter W = 8, parameter USE = 8)
  (input clk, input [USE*W-1:0] w, output reg [N*W-1:0] y);
  wire [USE*W-1:0] weights = w;
  genvar i;
  generate for (i = 0; i < N; i = i + 1) begin : g
    always @(posedge clk) y[i*W +: W] <= weights[i*W +: W];
  end endgenerate
endmodule
