// SPDX-License-Identifier: Apache-2.0
// Reachability only. Peers 0 and 1 use a common gateway. Peer 2 is on-link.
// Provide a valid advertisement while delaying the synchronized toggle long
// enough to queue the second target, then let its command leave the FIFO.
localparam [127:0] gateway6 = 128'h20010db8000000000000000000000011;
localparam [127:0] local_gua = 128'h20010db8000000010000000000500001;
localparam [127:0] local_ll = 128'hfe800000000000000000000000000050;
localparam gua_valid = 1'b1;
localparam [127:0] up0_addr = 128'h20010db8000000020000000000000011;
localparam [127:0] up1_addr = 128'h20010db8000000020000000000000022;
localparam [127:0] up2_addr = 128'hfe800000000000000000000000000033;
localparam [127:0] up3_addr = 0;
localparam up0_v6 = 1'b1, up1_v6 = 1'b1, up2_v6 = 1'b1, up3_v6 = 1'b0;
localparam [255:0] F_NA = @DATA@;
reg [3:0] f_index = 0;
reg [7:0] f_delay = 0;
wire f_answer = nd_flight && f_index < 8;
wire [416:0] f_in_meta_data = {
    gateway6,128'hff020000000000000000000000000001,8'd58,16'd32,8'd255,
    48'h020000000011,1'b1,80'b0
};
wire f_in_meta_valid = f_index == 0 && f_answer;
wire [31:0] f_word = F_NA[255 - 32*f_index -: 32];
wire [37:0] f_in_payload_data = {f_word,4'hf,f_index == 7,1'b0};
wire f_in_payload_valid = f_answer;
wire f_in_nd_sfd = f_delay >= 20;
wire f_in_req_ready = 1;
wire f_in_out_ready = 1;
wire f_in_learn_ready = 1;
always @(posedge clk_net) begin
    if (f_answer) f_index <= f_index + 1;
    if (nd_flight) f_delay <= f_delay + 1;
end
