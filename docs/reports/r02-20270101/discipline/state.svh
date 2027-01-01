// SPDX-License-Identifier: Apache-2.0
reg [2:0] loss=0;
always @(posedge clk_sync) begin
    loss <= rst_sync ? 0 : {loss[1:0], !servo_synced || time_rw[15] || stored_epoch!=time_rw[15:0]};
    if (!rst_sync) begin
        assert(!pop || (sel_data[508:493]==time_rw[15:0] && !time_rw[15]));
        assert(!loss[0] || !p1_ok);
        assert(!loss[1] || !p2_ok);
        assert(!loss[2] || (!synced && leap==3 && (stratum & 8'hdf)==16));
        cover(loss[2]);
    end
end
endmodule
