#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the real DAD timer and admission gate on generated France servers."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parents[1] / "confirmed/formal/prove.py"))
base = runpy.run_path(str(HERE.parents[2] / "s01-calendar-20270101/prove.py"))


def model(top):
    body = prior["model"](top)
    (tie,) = re.findall(r"\.dad_transmits\((icmp6_tie[0-9]+)\)", top)
    for pin in [
        ".online(online)",
        ".phy_online(online)",
        ".phy_online(phy_online)",
        "assign online = (ready & link);",
        ".dad_status(dad_status)",
        f"assign {tie} = 8'b00000001;",
        ".assigned(dad_status)",
        ".assigned(assigned)",
    ]:
        assert pin in top, pin
    # BoardFrance uses four enabled IPv4 peers and one NS per address.
    cfg = base["unit"](top, "arty_top_core_cfg")
    for slot in range(4):
        assert f"assign up{slot}_v6 = 0;" in cfg
    for old, new in [
        ("  input [7:0] dad_transmits,\n", ""),
        ("input resolve_valid, ", ""),
        ("\n);", "\n);\n  wire [7:0] dad_transmits = 1;\n  wire resolve_valid = 0;"),
    ]:
        body = prior["replace_once"](body, old, new)
    props = (HERE / "dad.svh").read_text()
    if "input nud_valid," in body:
        props = prior["replace_once"](
            props,
            "  assert (f_link ==",
            "  assert (!nud_tx && !nud_flight && !nud_start);\n  assert (f_link ==",
        )
    return "`undef FORMAL\n" + body + props


def main(work, *tops):
    models = [model(top.read_text()) for top in tops]
    assert len(models) == 3 and len(set(models)) == 1
    name = "arty_top_core_ipv6_rx_core"
    classifiers = [base["unit"](t.read_text(), name) for t in tops]
    assert len(set(classifiers)) == 1
    gate = (
        "`undef FORMAL\n"
        + classifiers[0].removesuffix("endmodule")
        + (HERE / "admission.svh").read_text()
    )
    base["check"](
        work, "admission", gate, name, 2, None, ("(assigned[0] & own_ll)", "own_ll", 3)
    )
    base["check"](work, "dad", models[0], prior["UNIT"], 3, None, None)
    # The proof above has free inputs. Drive only the negative control:
    # link up, no RX traffic, TX accepted and SFD still withheld.
    mutate = prior["replace_once"]
    bad = mutate(
        models[0],
        "assign dad_armed = (dad_waiting & (~in_flight));",
        "assign dad_armed = dad_waiting;",
    )
    for pin, value in (
        ("rst_net", 0),
        ("rst", 0),
        ("phy_online", 1),
        ("nd_sfd", 0),
        ("meta_valid", 0),
        ("payload_valid", 0),
        ("req_ready", 1),
        ("out_ready", 1),
    ):
        bad = mutate(bad, f"input {pin},", "")
        bad = mutate(bad, "\n);", f"\n);\n  wire {pin} = 1'b{value};")
    base["run"](work / "dad_bad", bad, "bmc", 19, True, unit=prior["UNIT"])


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(*map(Path, sys.argv[1:]))
