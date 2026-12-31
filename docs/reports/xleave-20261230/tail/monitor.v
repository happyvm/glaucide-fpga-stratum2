// SPDX-License-Identifier: Apache-2.0
module check_tail(input clk_tx, input have, input [34:0] readq, input ak2);
wire busy, ok, bad, unres, sfd_seen, sent_last, read_valid;
wire [3:0] win;
wire [37:0] w_tx_data, w_head, w_tail;
wire w_tx_ready, w_tx_valid, w_head_v, w_tail_v;
wire [2:0] u_n;
wire u_err, u_last;
wire [9:0] b_head, b_tail;
wire b_head_v, b_tail_v;
wire [2:0] m_state;
wire [4:0] m_cnt;
wire [10:0] m_len;
wire m_last, m_err, m_end_ok, m_end_err, m_abort, m_start;
wire [7:0] m_byte_rw;
wire tx_en, und, tsfd;
wire [3:0] txd;
dut path(.*);

// Le mot du magasin est arbitraire. Seuls son format et la taille de trame
// sont contraints lors du transfert vers le premier canal.
reg [11:0] accepted = 0;
wire [11:0] total = accepted + 12'd1 + readq[2:1];
always @(posedge clk_tx) if(w_tx_valid) accepted <= readq[0] ? 0 : total;
always @* begin
    `ifndef GAPS
    assume (!busy || have);
`endif
    if(w_tx_valid) begin
        assume(readq[0] ? total >= 64 && total <= 1518 : readq[2:1]==3 && total < 1518);
        assert(w_tx_ready);
        assert(!w_tx_data[0] && w_tx_data[1] == readq[0]);
        assert(w_tx_data[5:2] == (4'hf << (3-readq[2:1])));
    end
    assert(busy == (accepted!=0));
    assert(!busy || read_valid);
    assert(accepted<1518 && accepted[1:0]==0);
end

// Comptage depuis l'octet présenté jusqu'au dernier mot mis en file.
// Une fin intermédiaire remet le compteur à zéro pour la trame suivante.
function [2:0] nb(input [37:0] word);
    nb = {2'd0,word[5]}+word[4]+word[3]+word[2];
endfunction
function well_formed(input [37:0] word);
    well_formed = !word[0] && (word[5:2]==15 || (word[1] &&
        (word[5:2]==8 || word[5:2]==12 || word[5:2]==14)));
endfunction
function check_end(input [11:0] n, input last);
    check_end=last ? (64<=n && n<=1518) : n<1518;
endfunction
wire preamble=m_state==1, low=m_state==2, high=m_state==3, drain=m_state==4;
wire drained=drain && b_head_v && b_head[1];
wire terminal=w_tx_valid && readq[0];
wire completed=m_end_ok || drained;
reg [11:0] dropped=0;
always @(posedge clk_tx) begin
    if(m_abort) dropped<=m_len;
    if(drain && b_head_v) dropped<=dropped+1;
end
wire [11:0] pos0=tx_en ? m_len : drain ? dropped : 0;
wire [11:0] pos1=(tx_en && m_last ? 12'd0 : pos0)+b_head_v;
wire [11:0] pos2=(b_head_v && b_head[1] ? 12'd0 : pos1)+b_tail_v;
wire [11:0] pos3=(b_tail_v && b_tail[1] ? 12'd0 : pos2)+u_n;
wire [11:0] pos4=(u_n!=0 && u_last ? 12'd0 : pos3)+(w_head_v ? nb(w_head) : 3'd0);
wire [11:0] pos5=(w_head_v && w_head[1] ? 12'd0 : pos4)+(w_tail_v ? nb(w_tail) : 3'd0);
always @* begin
    assert(!w_tail_v || w_head_v);
    assert(!b_tail_v || b_head_v);
    assert(!w_head_v || well_formed(w_head));
    assert(!w_tail_v || well_formed(w_tail));
    assert(u_n<=4 && (!u_n || !u_err));
    assert(!b_head_v || !b_head[0]);
    assert(!b_tail_v || !b_tail[0]);
    assert(!tx_en || !m_err);
    assert(!tx_en || (m_len>0 && check_end(pos0,m_last)));
    assert(!b_head_v || check_end(pos1,b_head[1]));
    assert(!b_tail_v || check_end(pos2,b_tail[1]));
    assert(!u_n || check_end(pos3,u_last));
    assert(!w_head_v || check_end(pos4,w_head[1]));
    assert(!w_tail_v || check_end(pos5,w_tail[1]));
    assert(accepted==(w_tail_v && w_tail[1] ? 12'd0 : pos5));
end

// Réserve garantissant qu'un octet sera visible au prochain besoin.
always @* begin
`ifndef GAPS
    if(b_head_v && !b_head[1] && !b_tail_v) assert(u_n || w_head_v);
    if(tx_en && !m_last) assert(b_head_v || u_n);
    if(high && !m_last) assert(b_head_v);
    assert(!drain && !m_abort && !und && !bad);
`endif
    assert(m_state<=4 && tx_en==(preamble || low || high));
    assert(!drain || (dropped>0 && dropped<1518));
    assert(!preamble || (m_cnt>=1 && m_cnt<=16 && m_len==1));
    assert(tsfd==(preamble && m_cnt==16));
    assert(!low || txd==m_byte_rw[3:0]);
    assert(!high || txd==m_byte_rw[7:4]);
    assert(m_end_ok == (high && m_last));
    assert(!m_end_err);
    assert(!m_abort || (high && !m_last && !b_head_v));
    assert(!und || drain);
end

// Si le dernier mot a déjà été mis en file, son emplacement et son âge
// suffisent à exclure une rupture tardive même après des trous en amont.
wire [2:0] nb_last={2'b0,tx_en && m_last}+(b_head_v && b_head[1])+
    (b_tail_v && b_tail[1])+(u_n!=0 && u_last)+(w_head_v && w_head[1])+
    (w_tail_v && w_tail[1]);
reg [1:0] age=0;
always @(posedge clk_tx) begin
    if(terminal) age<=1;
    else if(completed) age<=0;
    else if(age!=0 && age!=3) age<=age+1;
end
always @* begin
    assert(nb_last==(age!=0));
    assert(!terminal || !age);
    assert(!busy || (!sent_last && win==0));
    assert(!unres || busy || sent_last);
    if(drain && !und && unres) assert(age!=0 && busy);
    if(unres && !busy) begin
        assert(!drain || und);
        assert(!tx_en || age!=0);
        if(age==1) assert(win==0);
        if(age==2) assert(win<2);
    end
    if(age==3) assert(!m_abort);
    if(ok) begin
        assert(!m_abort && !drain && !und);
        assert(!tx_en || age==3);
    end
end

// Vérification explicite de la continuité jusqu'au demi-octet haut inclus.
// Un compteur de dette conserve la longueur en demi-octets après le succès,
// même si la trame suivante est admise avant la fin de la trame courante.
wire [11:0] frame_end = tx_en && m_last ? pos0 :
    b_head_v && b_head[1] ? pos1 : b_tail_v && b_tail[1] ? pos2 :
    u_n!=0 && u_last ? pos3 : w_head_v && w_head[1] ? pos4 : pos5;
wire [12:0] remaining = 2*(frame_end-pos0)+(low ? 2 : 1);
reg [11:0] saved=0;
always @(posedge clk_tx) if(terminal) saved<=total;
reg [5:0] debt=0;
always @(posedge clk_tx) begin
    if(debt) debt<=debt-1;
    else if(ok && tx_en) debt<=remaining-1;
end
always @* begin
    if(tx_en && age) begin
        assert(low || high);
        assert(remaining>=1 && remaining<=30);
        assert(m_end_ok == (remaining==1));
    end
    if(ok && !tx_en) assert(!age);
    if(debt) begin
        assert(tx_en && !m_abort && !und && !m_end_err);
        assert(age==3 && debt==remaining);
    end
end

reg step=0;
reg was_lo, was_hi, done, failed, was_sfd;
reg [10:0] prev_len;
reg [7:0] prev_byte;
always @(posedge clk_tx) begin
    step<=1;
    was_lo<=low;
    was_hi<=high;
    done<=m_end_ok;
    failed<=m_abort;
    prev_len<=m_len;
    prev_byte<=m_byte_rw;
    was_sfd<=tsfd;
end
always @* if(step) begin
    if(was_sfd) assert(low && m_len==1 && tx_en);
    if(was_lo) assert(high && m_len==prev_len && m_byte_rw==prev_byte && tx_en);
    if(was_hi && !done && !failed) assert(low && m_len==prev_len+1 && tx_en);
    if(done) assert(!tx_en && !und && m_state==0);
    if(failed) assert(!tx_en && und && drain);
end
// Le dernier demi-octet peut avoir déjà été émis avant ok si le dernier
// mot est arrivé tard. Dans ce cas il faut une fin normale déjà observée.
reg already_done=0;
always @(posedge clk_tx) begin
    if((w_tx_valid && !busy) || ok || bad) already_done<=0;
    else if(m_end_ok && unres && !busy) already_done<=1;
end
always @* begin
    assert(!tx_en || unres || debt!=0);
    if(tx_en && age && busy) assert(debt!=0);
    if(und && busy) assert(!age);
    if(!unres && busy) assert(drain && !age);
    assert(!m_abort || unres);
    assert(!und || bad);
    assert(!ok || !bad);
    if(unres && !busy && !tx_en && !drain) assert(already_done);
    if(ok && !tx_en) assert(already_done);
end

// Témoin direct, conservé dans les contrôles de sensibilité.
reg after_ok=0;
always @(posedge clk_tx) begin
    if(m_end_ok) after_ok<=0;
    else if(ok && tx_en) after_ok<=1;
end
(* keep *) wire interrupted=(after_ok || (ok && tx_en)) &&
    (!tx_en || m_abort || m_end_err || und);
(* keep *) wire [9:0] signals={tsfd,w_tx_valid,terminal,ok,tx_en,m_end_ok,m_abort,m_end_err,und,bad};
always @* begin
    if(age) assert(frame_end==saved);
    if(ok && tx_en) begin
        assert(win==15 && remaining<=13);
        if(saved==94 || saved==114 || saved==134) assert(remaining<=9);
    end
    assert(after_ok==(debt!=0));
    assert(!interrupted);
    if(after_ok) assert(!unres || busy);
    assert(!debt || !ok);
    // Chaque position n'est comptée que dans la trame confirmée.
    if(tx_en && unres && sent_last) begin
        assert(remaining+win<=28);
        if(frame_end[1:0]==2) assert(remaining+win<=24);
    end
end
endmodule
