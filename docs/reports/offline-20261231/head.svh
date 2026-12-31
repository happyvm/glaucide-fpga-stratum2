// SPDX-License-Identifier: Apache-2.0
// Track one arbitrary RAM address. The head reads the *old* row on collision.
// All controls and both pointers are free, even during a TX pause.
(* anyconst *) reg [5:0] slot;
reg [17:0] first_ref = 0, row_ref = 0, head_ref = 0;
reg selected = 0, seen = 0;
wire [17:0] reference = tick ? ref_delta : last_tick_lag;
wire [17:0] relative_lag = ref_delta - head_ref;
wire [63:0] prediction = target_head[63:0] + 64'd343;
wire [63:0] measured = time_rw[95:32] - 64'd86;
wire [63:0] err = measured - prediction;
wire [63:0] magnitude = err[63] ? -err : err;
always @(posedge clk) begin
    assert (start_lag == first_ref);
    assert (baseline[slot] == row_ref);
    if (selected) begin
        assert (lag_head == head_ref);
        assert (drift == relative_lag);
        if (!target_head[64]) assert (missed == ($signed(relative_lag) > 8));
    end
    assert (lower + 64'd343 == timestamp && now == measured);
    if (target_head[64]) assert (missed == (magnitude > 429));
    if (rst) begin
        first_ref <= 0;
        selected <= 0;
        seen <= 0;
    end else begin
        if (wr && !word_pos) first_ref <= reference;
        if (commit && cookie_wr[5:0] == slot) begin
            row_ref <= word_pos ? first_ref : reference;
            seen <= 1;
        end
        selected <= cookie_rd[5:0] == slot;
        head_ref <= row_ref;
        cover (selected && seen && quarantine && tick && drift != 0);
        cover (selected && seen && !target_head[64] && drift == 9 && missed);
        cover (target_head[64] && !missed && err == 429);
        cover (target_head[64] && !missed && err == -64'd429);
        cover (target_head[64] && missed && err == 430);
        cover (target_head[64] && missed && err == -64'd430);
    end
end
