// SPDX-License-Identifier: Apache-2.0
    if ($past(rst_net || learn_valid)) assert (!waiting);
    else if ($past(rs_go)) begin
      assert (waiting && timeout == 0 && resolving == $past(target));
    end else if ($past(waiting)) begin
      assert (waiting == ($past(timeout) != 67108863));
      assert (timeout == $past(timeout) + 1 && resolving == $past(resolving));
    end else assert (!waiting);
