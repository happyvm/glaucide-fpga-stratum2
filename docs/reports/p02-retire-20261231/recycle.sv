// SPDX-License-Identifier: Apache-2.0
// Local store exercise. All frames after the first have one word.
module recycle;
    reg clk = 0;
    reg [6:0] step = 0;
    wire [139:0] result;
    wire valid, ready;
    arty_top_core_tx_path_store dut (
        .clk(clk), .clk_tx(clk), .f_w(1'b1), .f_r(1'b1),
        .rst(1'b0), .rst_tx(1'b0), .cancel(1'b0), .collision_data(35'd0),
        .payload({69'd1,step}), .frames_valid(1'b1), .frames_ready(ready),
        .frames_data(step == 0 ? 38'h3c : 38'h3e),
        .time_rw({64'd1000 + step,32'd0}), .sfd(1'b1), .underrun(1'b0),
        .stamps_data(result), .stamps_valid(valid), .stamps_ready(step >= 67),
        .tx_frames_ready(1'b1)
    );
    initial begin
        repeat (68) begin
            #1;
            if (ready !== (step < 66)) $fatal(1, "ready %d", step);
            if (valid !== (step == 67)) $fatal(1, "valid %d", step);
            if (step >= 27 && result !== {69'd1,7'd1,64'd924})
                $fatal(1, "stamp at %d = %h", step, result);
            if (step == 67 && (dut.cookies[0] !== {69'd1,7'd65} ||
                dut.depth !== 64 || dut.cookie_rd !== 1))
                $fatal(1, "slot was not recycled");
            clk = 1;
            #1;
            clk = 0;
            step = step + 1;
        end
        if (valid !== 0 || dut.pend !== 0) $fatal(1, "not consumed");
        $display("recycle PASS depth=64 slot=0 stored=65 delivered=1 time=924");
        $finish;
    end
endmodule
