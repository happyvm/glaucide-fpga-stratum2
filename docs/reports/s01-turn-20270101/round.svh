// SPDX-License-Identifier: Apache-2.0
// Port contract proved separately. No fresh poll during a reservation.
// At most one grant per control lane, including the opening edge.
reg [2:0] used = 0, permits = 0, overtaken = 0;
(* anyseq *) reg [2:0] offered;
wire [2:0] allowed = offered & (reserve ? permits : 3'b111);
wire [2:0] controls = {arp,control6,control4};
wire [2:0] after_grants = controls | (reserve ? used : 3'b000);
wire [13:0] cost_control = (after_grants[2] ? 168 : 0)
     + (after_grants[1] ? 3076 : 0) + (after_grants[0] ? 3076 : 0);
reg have_poll = 0;
wire poll_in_window = (reserve && have_poll) || poll4!=0;
always @(posedge clk_net) begin
  if (rst_net) begin
    permits <= 0;
    overtaken <= 0;
    used <= 0;
    have_poll <= 0;
  end else begin
    assume (!(|(controls & ~allowed)));
    // No earlier header or payload can own a port at zero debt under
    // the no-purge profile. All eligible controls then transfer.
    assume (!empty || controls == allowed);
    permits <= allowed & ~controls;
    // Once overtaken, an uninterrupted offer must participate before
    // another server admission, even across a drain timeout.
    overtaken <= (overtaken | {3{accept}}) & offered & ~controls;
    assert (!accept || !(|(overtaken & offered)));
    assert (!waiting || !(|(overtaken & ~permits)));
    cover (waiting && |(overtaken & controls));
    cover (accept && |offered);
    assert (!(|(used & permits)));
    assert (!reserve || !(|(controls & used)));
    assert (!held || (!permits && !competing));
    assume (!reserve || (!poll4 && !poll6));
    used <= after_grants;
    have_poll <= poll_in_window;
    assert (cost_control + (poll_in_window ? 228 : 0) <= 6548);
    if (waiting && competing) assert (!accept && !serving);
    cover (waiting && |used && |controls && after_grants==7 && have_poll);
    cover (waiting && finished && |controls && !accept);
    cover (waiting && |used && accept);
  end
end
