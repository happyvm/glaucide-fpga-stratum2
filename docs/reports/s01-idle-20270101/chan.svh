// SPDX-License-Identifier: Apache-2.0
reg previous_stall=0;
always @(posedge clk) begin
    previous_stall<=!rst && rx_valid && !rx_ready;
    assert (tx_ready || previous_stall);
    cover (!tx_ready);
end
endmodule
