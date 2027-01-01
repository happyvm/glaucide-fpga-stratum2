#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Keep two additional internal assertions and strengthen their induction."""

import sys
from pathlib import Path

from control import DEFERRED
from focused import extract, once
from store import run


def header(source, work):
    unit, rtl = extract(source, "server")
    labels = {DEFERRED[0], DEFERRED[3]}
    for line in rtl.splitlines():
        if "assert (" in line and line.split("// ")[-1] not in labels:
            rtl = once(rtl, line, "")
    if rtl.count("assert (") != 2:
        raise ValueError("server statements")
    # The control depends only on the outcome of the comparison. Both
    # outcomes remain possible regardless of the datapath.
    rtl = once(
        rtl,
        "st <= ((aes_state == wire_tag) ? 3'b100 : 3'b000);",
        "st <= (f_match ? 3'b100 : 3'b000);",
    )
    rtl = once(
        rtl,
        "endmodule",
        """
    (* anyseq *) wire f_match;
    always @(posedge clk_net) begin
      assert (auth_len == 0 || covered_len == auth_len-11'd20);
      assert (vn == m_b0[5:3]);
      assert (!ok0 || (m_b0[2:0]==3 && (m_b0[5:3]==3 || m_b0[5:3]==4)));
      assert (!(is_wait || st==5 || st==6) || !valid || ok0);
      assert (!is_recv || !signed_rw);
      assert (xl_lookup_slot[10] == signed_rw);
      assert (!signed_rw || xl_lookup_slot[9:0] == key_slot);
    end
endmodule""",
    )
    run(work, rtl, depth=3, unit=unit)


if __name__ == "__main__":
    source, work = map(Path, sys.argv[1:])
    header(source.read_text(), work)
