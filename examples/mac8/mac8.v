// Small multiply-accumulate block used to exercise the flow.
module mac8 (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               en,
    input  wire        [7:0]  a,
    input  wire        [7:0]  b,
    output wire        [19:0] acc
);
    wire signed [15:0] p = $signed(a) * $signed(b);
    reg  signed [19:0] sum;
    assign acc = sum;

    always @(posedge clk) begin
        if (!rst_n)  sum <= 20'sd0;
        else if (en) sum <= sum + $signed({{4{p[15]}}, p});
    end
endmodule
