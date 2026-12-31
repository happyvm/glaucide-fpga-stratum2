#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Two successive states with arbitrary inputs and arbitrary initial registers."""
import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "upstream-step-20261230"))
import check

check.PROBES = {
    "client": r"""
    reg [15:0] expected_epoch;
    reg held, prior_kd;
    reg [1:0] prior_peer;
    always @(posedge clk_net) begin
        expected_epoch <= rst_net ? 0 : (st == 5 ? miss_epoch : time_rw[15:0]);
        held <= !rst_net && st == 5 && !miss_ready;
        prior_peer <= cs;
        prior_kd <= kd;
    end
    // The tagged interface gained a withdrawal flag above the epoch.
    wire [18:0] full_loss = miss_data;
    wire with_flag = $bits(miss_data) == 19;
    (* keep *) wire checked = miss_epoch == expected_epoch &&
        ($bits(miss_data) == 18 || with_flag) &&
        (!held || (st == 5 && cs == prior_peer && (!with_flag || kd == prior_kd))) &&
        miss_valid == (st == 5 && miss_ready) &&
        (!miss_valid || full_loss == {with_flag && kd, expected_epoch, cs});
""",
    "sync_engine_filter": r"""
    wire drain = st == 0 && !samples_valid && miss_valid;
    wire match_loss = !epoch[15] && miss_data[17:2] == epoch;
    wire [18:0] full_loss = miss_data;
    wire discard = drain && !match_loss;
    wire [63:0] state_before = {epoch, p_head[0], p_head[1], p_head[2], p_head[3],
                               p_reach[0], p_reach[1], p_reach[2], p_reach[3],
                               p_hv[0], p_hv[1], p_hv[2], p_hv[3]};
    reg [63:0] saved;
    reg skipped;
    always @(posedge clk_sync) begin
        saved <= state_before;
        skipped <= !rst_sync && discard;
    end
    (* keep *) wire checked = miss_ready == drain && take_m == (drain && match_loss) &&
        (!take_m || (ep == miss_data[1:0] && reset_peer == (first || full_loss[18]))) &&
        (!discard || !(take || insert || take_s || first || s_agef ||
                       s_acc || reset_peer || stats_valid)) &&
        (!skipped || (st == 0 && !stats_valid && state_before == saved));
""",
}
check.MUTATIONS = {
    "client": ("miss_epoch <= epoch;", "miss_epoch <= time_rw[0];"),
    "sync_engine_filter": ("miss_data[17:2] == epoch", "miss_data[2] == epoch[0]"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    args = parser.parse_args()
    source = args.rtl.read_text()
    with tempfile.TemporaryDirectory() as work:
        for unit in check.PROBES:
            for mutate in (False, True):
                check.verify(Path(work), source, unit, mutate)


if __name__ == "__main__":
    main()
