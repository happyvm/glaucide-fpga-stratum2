// SPDX-License-Identifier: Apache-2.0
// Check one arbitrary cookie location across all reuses. Keep the expected
// result through a stall, even if the cookie address is immediately recycled.
(* anyconst *) reg [5:0] slot;
reg [6:0] put = 0, get = 0, count = 0;
reg [75:0] value = 0;
reg readable = 0, owed = 0;
reg [139:0] transfer = 0;
// Reference pulses, independent of the toggle synchronizers. An edge
// simultaneous with the source event samples the old source level.
reg [2:0] success_due = 0, failure_due = 0, sample_due = 0;
reg [6:0] issues = 0;
reg [63:0] sample_time = 0;
reg sampled = 0, acknowledged = 0;
reg success = 0, failure = 0, mark = 0;
wire [5:0] distance = slot - get[5:0];
wire enqueue = frames_valid && frames_data[1] && !frames_data[0] && !full && count < 64;
wire [63:0] corrected = time_rw[95:32] - 64'd86;
wire [2:0] sampling = {t_sfd^sf1, sf1^sf2, sf2^sf3};
wire [8:0] stages = {t_ok^ok1, ok1^ok2, ok2^ok3, t_bad^bd1, bd1^bd2,
                     bd2^bd3, pend, ack^ak1, ak1^ak2};
wire reserved = unres || ok_fl || bad_fl;

always @(posedge clk) begin
    assume (rst == rst_tx);
    if (rst) assume (f_w && f_r);
`ifdef ABSTRACT
    // Sole data-path lemma from retire.svh. No assumption on SYS results.
    if (f_r && start) assume (depth != 0);
`endif
    assert (cookie_wr == put && cookie_rd == get);
    assert (count == put-get && count <= 64 && count >= reserved);
    assert (cookie_full == (count == 64));
    assert (commit == enqueue);
    assert (rewind == (frames_valid && frames_data[1] && frames_data[0]));
    assert (issues == get + {6'b0,reserved});
    assert ((stages & (stages-1'b1)) == 0);
    assert ((stages != 0) == (par_w != ak2));
    assert (!unres || stages == 0);
    assert (!start || !reserved);
    assert (!readable || count != 0);
    assert (readable || (ok1 == ok3 && bd1 == bd3));
    assert (stages[8:6] == success_due && stages[5:3] == failure_due);
    assert (sampling == sample_due);
    assert (ok_e == success_due[0] && bad_e == failure_due[0] && sfd_e == sample_due[0]);
    assert (!(ok_e && bad_e));
    assert (retire == (ok_e || bad_e));
    assert (!retire || (readable && !owed && get == issues - 7'd1));
    if (distance < count) assert (cookies[slot] == value);
    if (readable && get[5:0] == slot) assert (cookie_head == value);

    // SFD crosses before or with its result, never after. A cancellation
    // before sampling is legal. No sample can cross into the next frame.
    assert ((sampling & (sampling-1'b1)) == 0);
    assert ((sampled || |sampling) == (reserved && sfd_seen));
    assert (!sampled || !sampling);
    assert (!(ok1^ok3 || bd1^bd3) || !sampling[2]);
    assert (!retire || sampling[2:1] == 0);
    assert (!ok_fl || sfd_seen);
    assert (ok == (unres && sent_last && sfd_seen && win == 15 && !invalid && !underrun));
    assert (bad == (unres && (underrun || (sent_last && sfd_seen && win == 15 && invalid))));
    assert (t_ok == success && t_bad == failure && t_sfd == mark);
    assert (ack == acknowledged);
    assert (take_sfd == (unres && !sfd_seen && sfd));
    assert (!ok_e || (sampled || sfd_e));
    assert (!sampled || cap == sample_time);
    assert (pend == owed);
    assert (stamps_valid == (owed && stamps_ready));
    if (owed) assert (stamps_data == transfer);

    if (rst) begin
        success_due <= 0;
        failure_due <= 0;
        sample_due <= 0;
        acknowledged <= 0;
        success <= 0;
        failure <= 0;
        mark <= 0;
        put <= 0;
        get <= 0;
        issues <= 0;
        count <= 0;
        readable <= 0;
        owed <= 0;
        sampled <= 0;
    end else begin
        success_due[2] <= (f_r && ok) || (!f_w && success_due[2]);
        failure_due[2] <= (f_r && bad) || (!f_w && failure_due[2]);
        sample_due[2] <= (f_r && take_sfd) || (!f_w && sample_due[2]);
        if (f_r && start) issues <= issues + 1;
        if (f_r && ok) success <= !success;
        if (f_r && bad) failure <= !failure;
        if (f_r && take_sfd) mark <= !mark;
        if (f_w) begin
            success_due[1:0] <= success_due[2:1];
            failure_due[1:0] <= failure_due[2:1];
            sample_due[1:0] <= sample_due[2:1];
            if (bad_e || stamps_valid) acknowledged <= !acknowledged;
            if (enqueue) begin
                if (slot == put[5:0]) value <= payload;
                put <= put + 1;
            end
            if (retire) get <= get + 1;
            count <= count + enqueue - retire;
            readable <= !retire && count != 0;
            if (sfd_e) sample_time <= corrected;
            sampled <= !retire && (sampled || sfd_e);
            owed <= ok_e || (owed && !stamps_ready);
            if (ok_e) transfer <= {(get[5:0] == slot ? value : cookie_head), (sfd_e ? corrected : sample_time)};
        end
    end
end
endmodule
