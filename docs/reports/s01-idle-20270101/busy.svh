// SPDX-License-Identifier: Apache-2.0
// Three edges to propagate a cold start through the unpacker. Allow a new
// cold start after a genuine gap between trains.
reg [1:0] warm = 0;
wire occupied = !idle || count!=0 || take;
reg prev_take = 0;
reg [5:0] expected_octets = 0;
always @(posedge clk) begin
    prev_take <= !rst && take;
    expected_octets <= rst ? 0 : octets + (enter ? size(word) : 0) - take;
    if (rst) warm<=0;
    else if (!train) warm <= enter;
    else if (!kept) warm<=0;
    else if (warm<3) warm<=warm+1;
    if (!rst) begin
        assert (octets==expected_octets && octets<=14);
        assert (!take || !prev_take);
        assert (train==(warm!=0));
        assert (warm!=2 || occupied || fetch<=1);
        assert (warm!=3 || occupied);
        assert (!open || train);
        cover (warm==1 && !occupied);
        cover (warm==3 && occupied);
    end
end
endmodule
