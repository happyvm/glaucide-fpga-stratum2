#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check generation boundaries on the emitted client and discipline modules."""
from pathlib import Path
import argparse
import re
import subprocess
import tempfile

# Each property quantifies over arbitrary starting registers and inputs.
# A second frame checks the actual writes, including RAM addresses.
PROBES = {
    "client": r"""
    wire [15:0] generation = time_rw[15:0];
    wire fresh_exchange = !generation[15] && rx_epoch == generation &&
                          request_epoch[ix] == generation;
    reg tx, rx;
    reg [1:0] slot;
    reg [15:0] stamp_tx, stamp_rx;
    always @(posedge clk_net) begin
        tx <= !rst_net && (req4_valid || req6_valid);
        slot <= ix;
        stamp_tx <= generation;
        rx <= !rst_net && meta_valid && meta_ready;
        stamp_rx <= meta_data[15:0];
    end
    (* keep *) wire checked =
        (!tx || request_epoch[slot] == stamp_tx) && (!rx || rx_epoch == stamp_rx) &&
        (!auth || (fresh_exchange && rx_confirmed && anchored)) &&
        (samples_valid == (st == 4 && fresh_exchange && samples_ready)) &&
        (!samples_valid || samples_data[379:364] == generation);
""",
    "sync_engine_filter": r"""
    wire admit = st == 0 && samples_valid && samples_data[379:364] >= epoch;
    wire drain_loss = st == 0 && !samples_valid && miss_valid;
    // PollMiss is {peer}, {epoch, peer} or {demobilize, epoch, peer}.
    wire [18:0] full_loss = miss_data;
    wire accept_loss = $bits(miss_data) == 2 || (!epoch[15] && full_loss[17:2] == epoch);
    wire same_point = mcnt != 0 && p_hv[cp] && t40 == p_tlast[cp] &&
                      off0 == p_roff[cp] && dly0 == p_rdly[cp];
    reg after_decision, expect_refresh, need_division, after_refresh;
    reg [1:0] slot;
    reg [63:0] old_t4, old_jitter;
    reg [35:0] old_disp;
    always @(posedge clk_sync) begin
        after_decision <= !rst_sync && st == 8;
        expect_refresh <= same_point;
        need_division <= same_point && mcnt > 1;
        after_refresh <= !rst_sync && st == 12 && refresh;
        slot <= cp;
        old_t4 <= p_tlast[cp];
        old_jitter <= p_rjit[cp];
        old_disp <= p_rdsp[cp];
    end
    (* keep *) wire checked =
        (!after_decision || (refresh == expect_refresh && (!need_division || st == 9))) &&
        (!after_refresh || (p_tlast[slot] == old_t4 && p_rjit[slot] == old_jitter &&
                            p_rdsp[slot] == old_disp)) &&
        (!(stats_valid && refresh) ||
          (stats_data[305:242] == dsum && stats_data[241:178] == q[63:0])) &&
        take_s == admit &&
        miss_ready == drain_loss && take_m == (drain_loss && accept_loss) &&
        samples_ready == (st == 0 && samples_valid) &&
        insert == (admit && !circular && !samples_data[379]) &&
        stats_data[452:437] == epoch;
""",
    "sync_engine_selection": r"""
    wire [15:0] incoming = stats_data[452:437];
    wire admit = st == 0 && stats_valid && incoming >= epoch;
    reg [15:0] expected;
    reg changed;
    reg [3:0] allowed;
    always @(posedge clk_sync) begin
        expected <= rst_sync ? 0 : (admit ? incoming : epoch);
        changed <= !rst_sync && admit && incoming != epoch;
        allowed <= incoming[15] ? 0 : (4'b0001 << stats_data[436:435]);
    end
    (* keep *) wire checked = take == admit && epoch == expected &&
        stats_ready == (st == 0 && stats_valid) && selected_data[508:493] == epoch &&
        (!changed || (!ever && !prev_v && !ok && !({ok3,ok2,ok1,ok0} & ~allowed)));
""",
    "sync_engine_servo": r"""
    wire [15:0] generation = time_rw[15:0];
    wire [63:0] delta = sel_data[63:0] - last_t4;
    wire newer = !last_valid || last_epoch != generation || (delta != 0 && !delta[63]);
    wire eligible_now = !generation[15] && sel_data[508:493] == generation &&
                        (!step_wait || step_epoch != generation);
    (* keep *) wire checked = ev == (ph == 0 && sel_valid && sel_data[492] &&
                                      eligible_now && newer);
""",
    "sync_engine_state": r"""
    (* keep *) wire checked = (sel_ready == sel_valid) &&
        (pop == (sel_valid && !time_rw[15] && sel_data[508:493] == time_rw[15:0]));
""",
}

MUTATIONS = {
    "client": ("rx_epoch == epoch", "rx_epoch[0] == epoch[0]"),
    "sync_engine_filter": ("samples_data[379:364] >= epoch", "samples_data[364] >= epoch[0]"),
    "sync_engine_selection": ("stats_data[452:437] >= epoch", "stats_data[437] >= epoch[0]"),
    "sync_engine_servo": ("sel_data[508:493] == epoch", "sel_data[493] == epoch[0]"),
    "sync_engine_state": ("sel_data[508:493] == epoch", "sel_data[493] == epoch[0]"),
}


def verify(work, rtl, name, mutate):
    top = "arty_top_core_" + name
    body, = re.findall(r"^module " + top + r"\(.*?(?=^endmodule$)", rtl, re.M | re.S)
    probe = PROBES[name]
    if name == "sync_engine_servo" and "leaps_valid" in body:
        probe = probe.replace("!generation[15] &&", "!generation[15] && !(leaps_valid && leaps_data == generation) &&")
    if mutate:
        old, new = MUTATIONS[name]
        if old not in body:
            raise ValueError(f"{name} missing mutation site")
        body = body.replace(old, new)
    (work / "probe.v").write_text(body + probe + "endmodule\n")
    steps = "-seq 2 -prove-skip 1" if name in ("client", "sync_engine_selection", "sync_engine_filter") else "-seq 1"
    script = f"""
read_verilog -noautowire probe.v
hierarchy -top {top}
proc
memory_map
delete -output o:*
setattr -unset init w:*
opt_clean -purge
opt -full
sat -timeout 60 {steps} -prove checked 1
"""
    run = subprocess.run(["yosys", "-p", script], cwd=work, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    expect = "model found: FAIL" if mutate else "no model found: SUCCESS"
    if run.returncode or ("SAT proof finished - " + expect) not in run.stdout:
        raise RuntimeError(f"{name} mutant={mutate}\n{run.stdout[-1800:]}")
    print(name, "mutant rejected" if mutate else "PASS", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    source = args.rtl.read_text()
    with tempfile.TemporaryDirectory() as directory:
        for unit in PROBES:
            verify(Path(directory), source, unit, False)
            if args.mutations:
                verify(Path(directory), source, unit, True)
