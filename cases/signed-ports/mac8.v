// Small multiply-accumulate block used to exercise the flow.
module mac8 (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               en,
    input  wire signed [7:0]  a,
    input  wire signed [7:0]  b,
    output reg  signed [19:0] acc
);
    wire signed [15:0] p = a * b;

    always @(posedge clk) begin
        if (!rst_n)  acc <= 20'sd0;
        else if (en) acc <= acc + $signed({{4{p[15]}}, p});
    end
endmodule
