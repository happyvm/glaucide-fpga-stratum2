// SPDX-License-Identifier: Apache-2.0
// Observe actual stored items rather than replaying the admission pulses.
`define USED(q) ({6'd0,q.head_v}+{6'd0,q.tail_v})
`define TAILS(q) ({6'd0,(q.head_v && q.head[1])}+{6'd0,(q.tail_v && q.tail[1])})
wire [6:0] ports4 = `USED(q4_chan) + `USED(uq4_chan) + `USED(ut4r_chan)
                 + `USED(a4r_chan) + `USED(h1_chan)
                 + (udp4_tx.st != 0 && udp4_tx.st != 3);
wire [6:0] ports6 = `USED(q6_chan) + `USED(uq6_chan) + `USED(ut6r_chan)
                 + `USED(a6r_chan) + `USED(h2_chan)
                 + (udp6_tx.st != 0 && udp6_tx.st != 3);
wire [6:0] ethernet = `USED(eh_chan) + (eth_tx.prefix.st != 0)
                   + `TAILS(eth_tx.p_chan) + `TAILS(eth_tx.b_chan)
                   + (eth_tx.fcs.st != 0) - eth_tx.bound.drain;
`undef TAILS
`undef USED
integer seen=0, peak=0, peak_wait=0, peak_hold=0, left=0, good=0, failed=0;
integer peak_ethernet=0, peak4=0, peak6=0, overlap=0;
always @(posedge clk_net) if (!rst_net) begin
  seen <= seen+1;
  if (route.pending !== ports4 + ports6 + ethernet ||
      ports4 > 11 || ports6 > 11 || ethernet > 8 ||
      ^route.pending === 1'bx)
    $fatal(1,"accounting at %0d, pending %d / %d %d %d",
           $time,route.pending,ports4,ports6,ethernet);
  if (route.pending > peak) peak <= route.pending;
  if (ports4 > peak4) peak4 <= ports4;
  if (ports6 > peak6) peak6 <= ports6;
  if (ethernet > peak_ethernet) peak_ethernet <= ethernet;
  if (route.drain && 16384-route.drain > peak_wait) peak_wait <= 16384-route.drain;
  if (route.hold && 353-route.hold > peak_hold) peak_hold <= 353-route.hold;
  if (route.finished && route.other) overlap <= overlap+1;
  if (route.finished && body_len!=0) good <= good+1;
  if (route.finished && body_len==0) failed <= failed+1;
  left <= route.pending;
end
final $display("BALANCE %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
               seen,peak,peak4,peak6,peak_ethernet,peak_wait,peak_hold,good,failed,overlap,left);
