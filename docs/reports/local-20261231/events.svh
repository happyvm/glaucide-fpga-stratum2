// SPDX-License-Identifier: Apache-2.0
// An independent reference queue counts simultaneous operations once.
// Both inputs are free. The local service interval starts at power-on.
reg valid = 0;
reg [2:0] count = 0;
reg [3:0] queue = 0;
reg wrapped = 0;
wire [2:0] distance = wbin - rbin;
always @($global_clock) begin
    assume (!rst_rx && !rst);
    valid <= 1;
    assert (distance <= 4);
    assert (!push || distance < 4);
    assert (!pop || distance != 0);
    assert (!push || !pop || wbin[1:0] != rbin[1:0]);
    assert (out_valid == pop && inp_ready == push);
    assert (wgray == (wbin ^ (wbin >> 1)));
    assert (rgray == (rbin ^ (rbin >> 1)));
    if (valid) begin
        assert ($onehot0(wgray ^ $past(wgray)));
        assert ($onehot0(rgray ^ $past(rgray)));
        if (WCLK && !$past(WCLK) && $past(push)) begin
            queue <= {queue[2:0], $past(inp_data)};
            if ($past(wbin) == 7) wrapped <= 1;
            if (!(RCLK && !$past(RCLK) && $past(pop))) count <= count + 1;
        end else if (RCLK && !$past(RCLK) && $past(pop)) count <= count - 1;
        // $past(distance) describes the queue before the currently observed edges.
        assert (count == $past(distance));
        if ($past(out_valid)) assert ($past(out_data) == (count == 1 ? queue[0] : count == 2 ? queue[1] : count == 3 ? queue[2] : queue[3]));
        cover (count == 4 && $past(full));
        cover (wrapped && !count);
        cover (WCLK && RCLK && !$past(WCLK) && !$past(RCLK) && $past(push && pop));
        cover ($past(wbin[1:0] == rbin[1:0] && push && !out_valid));
    end
end
endmodule
