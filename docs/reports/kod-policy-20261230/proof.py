#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local safety checks of the generated client. Run at the repository root."""
import argparse
import contextlib
import io
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "upstream-step-20261230"))
import check

CODES = r"""
    wire passive = (st == 2 && hdr[119:112] == 0 &&
                    hdr[31:0] != "RATE" && hdr[31:0] != "DENY" && hdr[31:0] != "RSTR");
    reg dropped;
    always @(posedge clk_net) dropped <= !rst_net && passive;
    (* keep *) wire checked =
        (!passive || (!auth && !wait_tx && !fl_we && !miss_valid && !samples_valid)) &&
        (!dropped || (st == 0 && !kd && !kr));
"""

COMMIT = r"""
    wire real_rate = st == 5 && kr && !kd && server_slots[cs];
    wire [3:0] target = 4'b0001 << cs;
    wire [15:0] rates = {kx3,kx2,kx1,kx0};
    wire [7:0] base = poll_log2 < 4 ? 4 : poll_log2 > 17 ? 17 : poll_log2;
    wire [7:0] old = rates[cs*4+:4] > base ? rates[cs*4+:4] : base;
    reg [3:0] step_up, group_mask, prior_bits, affected;
    reg [15:0] saved_rates;
    reg [31:0] accepted_at;
    reg committed, stalled;
    always @(posedge clk_net) begin
        committed <= !rst_net && real_rate && miss_ready;
        stalled <= !rst_net && real_rate && !miss_ready;
        saved_rates <= rates;
        step_up <= old < 10 ? old + 1 : 10;
        accepted_at <= time_rw[89:58];
        group_mask <= server_slots == target ? 0 : server_slots;
        affected <= server_slots;
        prior_bits <= (rate_prior & ~server_slots) | target;
    end
    (* keep *) wire checked =
        (!real_rate || (miss_valid == miss_ready &&
                         (!miss_valid || miss_data == {1'b0,miss_epoch,cs}))) &&
        (!stalled || (st == 5 && kr && !kd && rates == saved_rates &&
                      server_slots == affected)) &&
        (!committed || (st == 0 && rate_prior == prior_bits
"""
for i in range(4):
    COMMIT += f"""
            && (affected[{i}] ? kx{i} == step_up && rate_set{i} == group_mask &&
                               rate_at{i} == accepted_at : kx{i} == saved_rates[{4*i}+:4])
"""
COMMIT += "        ));\n"

# Independent round robin. Enumerate the four possible predecessors and
# the no-predecessor case. Arbitrary masks need not be contiguous.
GATE = r"""
    wire [3:0] served = rate_prior & group_w;
    wire legal_turn = served == 0 || served == 1 || served == 2 || served == 4 || served == 8;
    wire [7:0] floor_poll = poll_log2 < 4 ? 4 : poll_log2 > 17 ? 17 : poll_log2;
    wire [15:0] rates = {kx3,kx2,kx1,kx0};
    wire [7:0] bound = rates[ix*4+:4] > floor_poll ? rates[ix*4+:4] : floor_poll;
    wire [31:0] age = time_rw[89:58] - group_at;
    wire [31:0] minimum = 32'd64 << bound;
    wire permitted = age >= minimum && !(|(awaiting_tx & group_w));
    wire [1:0] chosen =
"""
for last in range(4):
    order = [(last + i + 1) % 4 for i in range(4)]
    picks = " : ".join([f"group_w[{i}] ? 2'd{i}" for i in order[:-1]] + [f"2'd{last}"])
    GATE += f"        served == {1 << last} ? ({picks}) :\n"
GATE += r"""
        (group_w[0] ? 0 : group_w[1] ? 1 : group_w[2] ? 2 : 3);
    wire admitted = sc_fire_n || sc_lkp_n;
    wire coherent = exponent == bound;
    (* keep *) wire checked =
        (group_w != 0 || rate_open) &&
        (!admitted || group_w == 0 || (permitted && (!legal_turn || ix == chosen))) &&
        (!legal_turn || !coherent || group_w == 0 ||
            rate_open == (permitted && ix == chosen));
"""

REFRESH = r"""
    wire [3:0] tick_members = (confirmed ? hits : 4'd0) |
        ((w_t40 || (fail && give_up)) ? (4'b0001 << ix) : 0);
    reg [31:0] event_tick;
    reg [3:0] updates, saved_prior, saved_group, saved_slot;
    reg rotated;
    always @(posedge clk_net) begin
        event_tick <= time_rw[89:58];
        rotated <= !rst_net && (w_t40 || (fail && give_up)) && group_w[ix];
        saved_group <= group_w;
        saved_slot <= 4'b0001 << ix;
        saved_prior <= rate_prior;
"""
for i in range(4):
    REFRESH += f"""
        updates[{i}] <= !rst_net && (time_rw[15:0] != last_epoch ||
                                  (|(rate_set{i} & tick_members)));
"""
REFRESH += r"""
    end
    (* keep *) wire checked = (!rotated || rate_prior == ((saved_prior & ~saved_group) | saved_slot))
        && (!updates[0] || rate_at0 == event_tick) && (!updates[1] || rate_at1 == event_tick)
        && (!updates[2] || rate_at2 == event_tick) && (!updates[3] || rate_at3 == event_tick);
"""

FIXED = r"""
    wire [3:0] pending_slots = {m_fl[3][0],m_fl[2][0],m_fl[1][0],m_fl[0][0]};
    wire [3:0] possible = {same3,same2,same1,same0} & pending_slots;
    (* keep *) wire checked = m_hit == (p_ok && possible != 0) &&
        (!m_hit || m_idx == (possible[0] ? 0 : possible[1] ? 1 : possible[2] ? 2 : 3));
"""


def gate_probe(unit):
    """Keep the original guard contract for pre-R02 generated clients."""
    legacy = "assign rate_open = ((group_w == 4'h0) | group_ready);"
    guarded = "assign rate_open = (({{3{1'b0}}, exponent} >= ecur) & ((group_w == 4'h0) | group_ready));"
    if unit.count(legacy) == 1:
        return GATE
    if unit.count(guarded) != 1:
        raise ValueError("unrecognised RATE admission guard")
    # A solo peer also waits for the registered exponent. Preserve all
    # period, pending confirmation and round-robin checks for aliases.
    return GATE.replace("(group_w != 0 || rate_open)",
                        "(group_w != 0 || (rate_open == (exponent >= bound)))")


def refresh_parts():
    """Prove the same five conjuncts separately to bound local SAT costs."""
    prefix, expression = REFRESH.split("wire checked = ")
    terms = expression.strip().removesuffix(";").split("&&")
    if len(terms) != 5:
        raise ValueError("unexpected refresh checks")
    return [prefix + "wire checked = " + term.strip() + ";\n" for term in terms]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("--fixed", action="store_true", help="use a top with fixed source port")
    args = parser.parse_args()
    source = args.top.read_text()
    unit, = re.findall(r"^module arty_top_core_client\(.*?(?=^endmodule$)", source, re.S | re.M)
    cases = [
        ("codes", CODES, [("consume", "(~ignored_kod)", "1'b1")]),
        ("commit", COMMIT, [("partial", "kx3 <= enew;", "kx3 <= kx3;"),
                            ("step", "4'b1010);", "4'b1011);")]),
        ("gate", gate_probe(unit), [("fire", "& due) & rate_open", "& due) & 1'b1"),
                        ("retry", "& rt_ok) & rate_open", "& rt_ok) & 1'b1"),
                        ("turn", "(group_w == 4'h0) | group_ready",
                         "(group_w == 4'h0) | (group_ready && ix != 2)")]),
        ("refresh", REFRESH, [("stamp", "assign refresh = (anchors |", "assign refresh = (4'd0 |")]),
    ]
    if args.fixed:
        cases.append(("fixed", FIXED, [("shadow", "assign m_idx = (mt0 ?", "assign m_idx = (same0 ?")]))
    with tempfile.TemporaryDirectory() as work:
        for label, probe, mutations in cases:
            print(label, end=" ", flush=True)
            parts = refresh_parts() if label == "refresh" else [probe]
            with contextlib.redirect_stdout(io.StringIO()):
                for part in parts[:-1]:
                    check.PROBES = {"client": part}
                    check.verify(Path(work), source, "client", False)
            check.PROBES = {"client": parts[-1]}
            check.verify(Path(work), source, "client", False)
            check.PROBES = {"client": probe}
            for name, old, new in mutations:
                if unit.count(old) != 1:
                    raise ValueError(f"{name} expected one mutation site, found {unit.count(old)}")
                check.MUTATIONS = {"client": (old, new)}
                print(label, name, end=" ", flush=True)
                check.verify(Path(work), source, "client", True)


if __name__ == "__main__":
    main()
