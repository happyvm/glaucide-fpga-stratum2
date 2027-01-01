// SPDX-License-Identifier: Apache-2.0
// Bind inside the elaborated servo. The reference uses 64-bit 32.32 dates
// and unsigned modular distances, independently of the RTL's seconds test.
localparam [63:0] image = {32'd4007750400,32'd0};
wire [63:0] local_time = time_rw[95:32];
wire [63:0] offset_in = sel_data[489:426];
wire [63:0] magnitude = offset_in[63] ? -offset_in : offset_in;
wire large = magnitude > 64'd549755814;
wire [63:0] cold_target = local_time + offset_in;
wire [63:0] from_image = cold_target-image;
wire [63:0] live = local_time-image;
wire admissible = (from_image < 64'h8000000000000000) &&
                  (large || live < 64'h8000000000000000);
wire attempt = sel_ready && sel_valid && sel_data[492] && eligible && !stale;
wire startup = st==0;
reg check_next=0, expect_pulse=0;
reg [63:0] requested=0;
always @(posedge clk_sync) begin
    check_next <= !rst_sync && startup;
    expect_pulse <= attempt && admissible && large;
    requested <= offset_in;
    if (!rst_sync) begin
        assert(too_early == (startup && !admissible));
        if (startup) begin
            assert(!panic_hold);
            assert(ev == (attempt && admissible));
            assert(do_step == (attempt && admissible && large));
            assert(proc == (attempt && admissible && !large));
        end
        if (check_next) begin
            assert(step_en == expect_pulse);
            if (expect_pulse) assert(step == {requested,32'b0});
        end
        cover(startup && attempt && large && cold_target==image-1 && !ev);
        cover(startup && attempt && large && cold_target==image && do_step);
        cover(startup && attempt && large && cold_target==0 && do_step);
        cover(startup && attempt && from_image==64'h8000000000000000 && !ev);
        cover(startup && attempt && cold_target==image && local_time==image-1 && !ev);
        cover(startup && attempt && cold_target==image && local_time==image && proc);
        cover(check_next && step_en);
    end
end
endmodule
