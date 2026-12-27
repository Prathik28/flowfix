module ram(input clk, input we, input [7:0] addr, input [15:0] d, output reg [15:0] q);
  reg [15:0] mem [0:255];
  always @(posedge clk) begin
    if (we) mem[addr] <= d;
    q <= mem[addr];
  end
endmodule
