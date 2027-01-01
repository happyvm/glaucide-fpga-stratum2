// SPDX-License-Identifier: Apache-2.0
// Mid-frame means that the last accepted beat was non-terminal.
reg started=0, emitting=0;
always @(posedge @CLK) begin
    if (@RESET) begin
        started<=0;
        emitting<=0;
    end else begin
        if (@I_valid && @I_ready) started<=!@I_data[1];
        if (@O_valid && @O_ready) emitting<=!@O_data[1];
        assert (!emitting || (@STATE));
        if (emitting && @O_ready && !@O_valid) begin
            assert (started);
            assert (!@I_valid || (@SKIP));
        end
        cover (emitting && @O_ready && !@O_valid && !@I_valid);
    end
end
endmodule
