// SPDX-License-Identifier: Apache-2.0
// Hold the two incoming FIFO heads until accepted. Resolution requests
// are absent for the generated fixed IPv4 peer configuration.
wire available=first && echo_ok && meta_valid && payload_valid;
reg waiting_echo=0, waiting_nd=0;
reg [2:0] nd=0;
reg [3:0] words=0;
reg [416:0] old_meta=0;
reg [37:0] old_payload=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        waiting_echo<=0;
        waiting_nd<=0;
        nd<=0;
        words<=0;
    end else begin
        assume (!resolve_valid);
        if (waiting_echo) begin
            assume (meta_valid && meta_data==old_meta);
            assume (payload_valid && payload_data==old_payload);
            assert (available);
        end
        old_meta<=meta_data;
        old_payload<=payload_data;
        if (available && !req_valid) assert (!meta_ready && !payload_ready);
        waiting_echo<=available && !req_valid;
        waiting_nd<=generating && !req_valid;
        if (waiting_nd) assert (generating);
        assert (!available || (req_valid==(out_ready && req_ready)));
        assert (!generating || req_valid==req_ready);
        assert (!req_valid || (available || generating));
        assert (!(rs0 || rs1));
        nd<={nd[1:0],ns_reply};
        if (nd[0]) assert (ck2);
        if (nd[1]) assert (ck3);
        if (nd[2]) assert (generating);
        if (ck2) assert (nd[0]);
        if (ck3) assert (nd[1]);
        if (sending) begin
            assert (words>0 && words<=8);
            assert ({1'b0,output_word}+words==8);
            assert (out_valid==out_ready);
            if (out_valid) assert (out_data[1]==(words==1));
        end else assert (words==0);
        words<=req_go ? 8 : send ? words-1 : words;
        cover (waiting_echo && req_valid);
        cover (waiting_nd && req_valid);
        cover (sending && send_end);
    end
end
endmodule
