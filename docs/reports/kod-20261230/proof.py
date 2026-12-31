#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local KoD properties of the generated split client and XL server."""
import argparse
from pathlib import Path
import sys
import re
import subprocess
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'upstream-step-20261230'))
import check

# No assumption about RAM contents, active slots, or input stamps. The
# transition invariant only requires that the current slot be in the set.
CLIENT = r"""
    wire [3:0] dead_mask = {dd3,dd2,dd1,dd0};
    wire [3:0] current_bit = 4'b0001 << cs;
    wire reject_x = st == 2 && hdr[119:112] == 0 && hdr[31:24] == 8'h58;
    wire retire_now = st == 5 && kd && server_slots[cs];
    wire [3:0] expect_mask;
    reg after_x, after_capture, after_retire, after_stall;
    reg [3:0] captured, before_set, before_dead, rest;
    reg [1:0] before_slot;
    reg [15:0] prior_generation;
    always @(posedge clk_net) begin
        after_x <= !rst_net && reject_x;
        after_capture <= !rst_net && take_m && m_hit;
        after_retire <= !rst_net && retire_now && miss_ready;
        after_stall <= !rst_net && retire_now && !miss_ready;
        captured <= expect_mask;
        before_set <= server_slots;
        before_slot <= cs;
        before_dead <= dead_mask;
        prior_generation <= miss_epoch;
        rest <= server_slots & ~current_bit;
    end
    (* keep *) wire checked =
        (!reject_x || (!auth && !wait_tx && !fl_we && !miss_valid && !samples_valid)) &&
        (!after_x || (st == 0 && !kd && !kr)) &&
        (!after_capture || (server_slots == captured && server_slots[cs])) &&
        (!retire_now || (miss_valid == miss_ready && !req4_valid && !req6_valid &&
                          (!miss_valid || miss_data == {1'b1,miss_epoch,cs}))) &&
        (!after_stall || (st == 5 && kd && cs == before_slot && dead_mask == before_dead &&
                          server_slots == before_set && miss_epoch == prior_generation)) &&
        (!after_retire || (server_slots == rest &&
            dead_mask == (before_dead | (4'b0001 << before_slot)) &&
            !awaiting_tx[before_slot] && !tx_anchor[before_slot] &&
            m_fl[before_slot] == 11'd60 && !m_port[before_slot] &&
            !m_last_t3[before_slot] &&
            (rest == 0 ? st == 0 :
                (st == 5 && kd && rest[cs] && cs != before_slot && miss_epoch == prior_generation))));
"""
for i in range(4):
    CLIENT += f"""
    assign expect_mask[{i}] = active && up{i}_en && !dead_mask[{i}] &&
        up{i}_v6 == meta_data[432] && up{i}_addr[31:0] == meta_data[335:304] &&
        (!up{i}_v6 || up{i}_addr[127:32] == meta_data[431:336]);
"""

# Decision and word selection are independent predicates. End-to-end
# stability of the nonce is checked by the packet simulations.
SERVER = r"""
    (* keep *) wire checked =
        (!go_k || (!xl_reply && n_rb[63:0] == org && n_rc == {org[63:2],2'b10})) &&
        (!kod || (t3 == {org[63:2],2'b11} && !save_ctx));
"""
check.PROBES = {"client": CLIENT, "server": SERVER}
MUTANTS = [
    ("client", "ignore-x", "(~private_kod)", "1'b1"),
    ("client", "one-slot", "server_slots <= server_slots_w;", "server_slots <= 4'b0001 << m_idx;"),
    ("client", "stop-early", "assign more_deny = (w_deny & (remaining != 4'h0));",
     "assign more_deny = 1'b0;"),
    ("server", "equal-rate", "assign t3 = (kod ? kod_tx :", "assign t3 = (kod ? kod_rx :"),
]


def verify(work, source, unit, mutant):
    if unit == "client":
        check.verify(work, source, unit, mutant)
        return
    # This property is combinational. Free all register outputs before
    # mapping memories, including the 1 024-entry key store outside the cone.
    module, = re.findall(r"^module arty_top_core_server\(.*?(?=^endmodule$)", source, re.M | re.S)
    if mutant:
        old, new = check.MUTATIONS[unit]
        if module.count(old) != 1:
            raise ValueError("unrecognised RATE selection")
        module = module.replace(old, new)
    (work / "server.v").write_text(module + SERVER + "endmodule\n")
    script = """
read_verilog -noautowire server.v
hierarchy -top arty_top_core_server
proc
delete -output o:*
cutpoint t:$dff
opt_clean -purge
opt -full
memory_map
opt_clean -purge
sat -timeout 60 -prove checked 1
"""
    run = subprocess.run(["yosys", "-p", script], cwd=work, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    expected = "model found: FAIL" if mutant else "no model found: SUCCESS"
    if run.returncode or ("SAT proof finished - " + expected) not in run.stdout:
        raise RuntimeError(run.stdout[-1400:])
    print(unit, "mutant rejected" if mutant else "PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    args = parser.parse_args()
    source = args.rtl.read_text()
    with tempfile.TemporaryDirectory() as temp:
        for unit in check.PROBES:
            verify(Path(temp), source, unit, False)
        for unit, name, old, new in MUTANTS:
            if name == "ignore-x" and old not in source:
                old = "(~ignored_kod)"
            print(name, end=" ", flush=True)
            check.MUTATIONS = {unit: (old, new)}
            verify(Path(temp), source, unit, True)


if __name__ == "__main__":
    main()
