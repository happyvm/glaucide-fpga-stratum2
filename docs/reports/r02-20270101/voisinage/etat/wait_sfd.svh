// SPDX-License-Identifier: Apache-2.0
    // The full NS may be held in TX after the last ICMPv6 word.
    // Even while waiting for the SFD we can already accept a matching NA.
    if ($past(rst_net || learn_valid || failed))
      assert (!waiting && timeout == 0);
    else if ($past(ns_end)) begin
      assert (waiting && in_flight && timeout == 0 && resolving == $past(resolving));
    end else if ($past(waiting)) begin
      assert (waiting == !$past(first && !in_flight && timeout == 67108863));
      assert (resolving == $past(resolving));
      if ($past(in_flight || timeout == 67108863))
        assert (timeout == $past(timeout));
      else
        assert (timeout == $past(timeout) + 1);
    end else assert (!waiting);
    if ($past(!rst_net && rs_go)) assert (resolving == $past(target));
    if (in_flight) assert (timeout == 0);
    // New NS preparation cannot overlap the wait for the previous NA.
    if (waiting) assert (!rs0 && !rs1 && !solicitation);
