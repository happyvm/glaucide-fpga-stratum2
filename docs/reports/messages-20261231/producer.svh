// SPDX-License-Identifier: Apache-2.0
// Observe accepted headers. All other accounting uses the actual output ports.
`ifdef CLIENT
wire m_change = rebase_n;
wire m_head = req4_valid || req6_valid;
wire [15:0] m_bytes = req6_valid ? req6_data[15:0] : req4_data[15:0];
wire m_v6 = req6_valid;
wire m_pay = is_pay;
wire m_sign = is_sign;
wire m_tagged = cmac;
wire m_family = s_v6;
wire m_word = pay4_valid || pay6_valid;
wire [5:0] m_flags = pay6_valid ? pay6_data[5:0] : pay4_data[5:0];
wire m_room = s_v6 ? pay6_ready : pay4_ready;
wire [6:0] m_block = aes_block;
wire m_ports = !(req4_valid && req6_valid) && !(pay4_valid && pay6_valid) &&
    (!req4_valid || req4_ready) && (!req6_valid || req6_ready) &&
    (!m_word || (pay6_valid == m_family && !m_flags[0]));
`else
wire m_change = clock_step;
wire m_head = reply_meta_valid;
wire [15:0] m_bytes = reply_meta_data[15:0];
wire m_v6 = reply_meta_data[352];
wire m_pay = is_out;
wire m_sign = st==7;
wire m_tagged = signed_w;
wire m_family = sel6;
wire m_word = reply_valid;
wire [5:0] m_flags = reply_data[5:0];
wire m_room = reply_ready;
wire [6:0] m_block = aes_block-1;
wire m_ports = (!m_head || reply_meta_ready) &&
    (!m_word || m_flags[0] == (m_flags[1] && (abort_reply || tx_guard)));
`endif
reg [4:0] m_left=0;
reg [7:0] m_cost=0;
reg m_selected=0, m_long=0;
wire m_open = m_left!=0;
wire [7:0] m_extra = m_sign ? 120 - 40*m_block - 4*(aes_round-1) - aes_column :
                     (m_long && k<48 ? 120 : 0);
always @(posedge clk_net) begin
    if (rst_net) begin
        m_left <= 0;
        m_cost <= 0;
    end else if (m_head) begin
        m_left <= m_bytes[6:2];
        m_cost <= m_bytes==68 ? 137 : 12;
        m_selected <= m_v6;
        m_long <= m_bytes==68;
    end else begin
        if (m_word) m_left <= m_left-1;
        if (m_word || m_sign) m_cost <= m_cost-1;
    end
end
(* keep *) wire legal = 1;
(* keep *) wire m_clear_end = m_word && m_flags[1] && !m_long && !rst_net;
(* keep *) wire m_signed_end = m_word && m_flags[1] && m_long && !rst_net;
(* keep *) wire m_pause = m_open && m_pay && !m_room && !rst_net;
(* keep *) wire m_clock = m_open && m_sign && m_change && !rst_net;
(* keep *) wire invariant =
    m_ports && m_open == (m_pay || m_sign) && m_word == (m_pay && m_room) &&
    (!m_head || (!m_open && (m_bytes==68 || m_bytes==48))) &&
    (!m_word || (m_flags[5:2]==15 && m_flags[1]==(m_left==1) &&
                 (!m_flags[0] || m_flags[1]))) &&
    (!m_sign || (m_long && k==48 && m_block<=2 && aes_round>=1 && aes_round<=10)) &&
    (m_open ? (m_family==m_selected && m_tagged==m_long &&
               k[1:0]==0 && k[6:2]+{1'b0,m_left}==(m_long ? 17 : 12) &&
               m_cost==m_left+m_extra && m_cost>=1 && m_cost<=137) : m_cost==0);
endmodule
