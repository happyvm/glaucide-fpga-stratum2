// SPDX-License-Identifier: Apache-2.0
// L'état nominal du MAC continue même quand les broches sont coupées.
// Le compteur atteint 3 au front E+3 et 4 au front E+4.
reg [2:0] advance=0;
reg silenced=0, tail_silent=0;
always @(posedge clk_tx) begin
    if (ok || bad) begin
        advance<=0;
        silenced<=0;
    end else begin
        if (mute) silenced<=1;
        if (tsfd) advance<=1;
        else if (advance && advance<4) advance<=advance+1;
    end
    if (ok) tail_silent<=mute;
end
always @* begin
    // Contrat prouvé sur les deux horloges par cross.svh.
    assume(!silenced || mute);
    assume(advance!=4 || mute==silenced);
    assert(!mute || unres);
    assert(!m_muted || (!pins_en && !txd));
    if (tx_en && !debt && m_len > 1 && mute) assert(!pins_en);
    assert(unres || (!silenced && advance==0));
    if (unres) assert(sfd_seen==(advance!=0));
    if (already_done) assert(unres && !busy && !tx_en && !drain && advance==4 && m_muted==silenced);
    if (debt || (!tx_en && !drain && !already_done && busy)) assert(advance==0);
    if (tx_en && !debt) begin
        assert(m_muted==silenced);
        if (preamble) assert(advance==(m_cnt==16 ? 1 : 0));
        else if (m_len==1) assert(advance==(low ? 2 : 3));
        else assert(advance==4);
    end
    if (debt) assert(m_muted==tail_silent);
    if (ok) begin
        assert(mute==m_muted);
        assert(real_ok==!m_muted);
        assert(real_bad==m_muted);
    end
    if (bad) assert(real_bad && !real_ok);
    assert((ok || bad)==(real_ok || real_bad));
    assert(!(real_ok && real_bad));
    if (real_ok && tx_en) assert(pins_en);
    if (debt && !tail_silent) assert(pins_en);
    if (debt && tail_silent) assert(!pins_en);
end
