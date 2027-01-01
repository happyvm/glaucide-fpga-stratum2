// SPDX-License-Identifier: Apache-2.0
// Induction over arbitrary consecutive refusals. Bound the total cost
// admitted at the open edge of each window, without imposing completions.
wire [13:0] extra = (arp ? 168 : 0) + (control4 ? 3076 : 0)
                   + (control6 ? 3076 : 0) + (poll4 ? 228 : 0);
reg continuing = 0;
reg [13:0] offset_net = 0;
reg [13:0] charged = 0;
wire refusal = eligible && !accept;
always @(posedge clk_net) begin
    if (rst_net) begin
        continuing <= 0;
        offset_net <= 0;
        charged <= 0;
    end else begin
        assert (extra <= 6548);
        if (continuing) begin
            assert (!serving);
            assert (waiting==offset_net);
            assert (reserve==(offset_net!=0));
            assert (charged <= 6548);
            assert (!offset_net || extra==0);
            assert (offset_net || charged==0);
            if (refusal) assert (charged+extra<=6548);
        end
        if (!refusal || poll6 || (!continuing && reserve)) begin
            continuing<=0;
            offset_net<=0;
            charged<=0;
        end else begin
            continuing<=1;
            offset_net<=offset_net+1'b1;
            charged<=offset_net==16383 ? 0 : charged+extra;
        end
        cover (continuing && offset_net==2 && charged==6548 && refusal);
        cover (continuing && offset_net==3 && charged==168 && accept);
    end
end
