// SPDX-License-Identifier: Apache-2.0
// Start after the first refused open edge. End immediately before the
// third opening. Observe actual FCS ends, even for discarded frames.
reg observing = 0;
reg [14:0] age = 0;
reg [6:0] retired_count = 0;
reg no_v6_poll = 1;
wire again = route_want && !route_take;
wire fresh = !reserve && again;
always @(posedge clk_net) begin
  if (rst_net) begin
    observing <= 0;
    age <= 0;
    retired_count <= 0;
    no_v6_poll <= 1;
  end else if (!observing && fresh) begin
    observing <= 1;
    age <= 1;
    retired_count <= 0;
    no_v6_poll <= 1;
  end else if (observing) begin
    assert (age!=0);
    assert (!route_hold);
    assert (route_drain == (age[13:0] ? 15'd16384-age[13:0] : 0));
    assert (reserve == (age[13:0]!=0));
    assert (!reserve || !(arp_grant || control4 || control6 || poll4 || poll6));
    assert (retired_count + {1'b0,route_pending} <=
            (age<=16384 ? 27 : (no_v6_poll ? 31 : 32)));
    if (again) begin
      assert (retired_count + {1'b0,route_outstanding} + finished <=
              (age<16384 ? 27 : ((no_v6_poll && !poll6) ? 31 : 32)));
      assert (retired_count + finished <= 32);
      assert (!(no_v6_poll && !poll6) || retired_count + finished <= 31);
    end
    observing <= again && age!=32767;
    age <= age+1'b1;
    retired_count <= retired_count+finished;
    no_v6_poll <= no_v6_poll && !poll6;
    cover (again && age==2 && finished && route_pending>1);
    cover (age==3 && route_take);
  end
end
