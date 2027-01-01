# SPDX-License-Identifier: Apache-2.0
"""Keep the controller. Abstract datapath reads at the inputs of the controller."""

import re

from focused import once

DEFERRED = (
    "xleave set address encodes authentication mode and key",
    "xleave registered comparisons match both live ways at decision",
    "NTP reply header words match the captured reply image and transmit timestamp",
    "NTP replies require client mode and version 3 or 4",
    "interleaved-capable server emits distinct nonzero receive and transmit timestamps",
)
CUTS = "aes_state ctx_read peer_read old_ctx_read old_peer_read old_tx_read stamps_read"


def control(text):
    for label in DEFERRED:
        (line,) = [
            s
            for s in text.splitlines()
            if s.endswith("// " + label) and "assert (" in s
        ]
        text = once(text, line, "")
    # Preserve the read on a stable address if the previous clock sampled
    # the array and no write took place. All other reads are unconstrained.
    writes = re.findall(r"^.*rl\[.*\] <= .*;$", text, re.MULTILINE)
    if len(writes) != 1 or text.count("rlq <= word_rd;") != 1:
        raise ValueError("review read/write ports")
    text = once(
        text,
        "if ((done & valid_w)) begin\n        rl[bix] <= word_n;",
        "if (f_write) begin\n        rl[bix] <= word_n;",
    )
    return once(
        text,
        "assign word_rd = rl[bix];",
        """
    wire f_write = done && valid_w;
    reg quiet = 0;
    reg [11:0] prev_bix = 0;
    (* anyseq *) wire [47:0] free_read;
    always @(posedge clk_net) begin
      quiet <= !rst_net && !f_write;
      prev_bix <= bix;
    end
    assign word_rd = quiet && prev_bix == bix ? rlq : free_read;""",
    )
