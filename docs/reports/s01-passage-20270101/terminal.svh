// SPDX-License-Identifier: Apache-2.0
// Add one final position after the prefix/limit ledger. Count acceptance
// and completion together if the last word cancels the frame directly.
wire terminal = inp_valid && inp_ready && inp_data[1];
reg tail_pending = 0;
always @(posedge clk_net) begin
    if (rst_net) tail_pending<=0;
    else begin
        assert (tail_pending==(st!=0));
        assert (!terminal || !tail_pending);
        assert (!finished || (out_valid && out_ready && out_data[1]));
        assert (!finished || terminal || tail_pending);
        tail_pending<=(tail_pending || terminal) && !finished;
        cover (tail_pending && !out_ready);
        cover (tail_pending && finished);
    end
end
endmodule
