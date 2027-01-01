#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check admission after rate limiting and delivery of late ICMP verdicts."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "s01-mux-20270101"
s = runpy.run_path(str(OLD / "prove.py"))
run, once, extract = (s[k] for k in ("run", "once", "extract"))


def verify(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for family, position in [("4", 7), ("6", 12)]:
        name = "arty_top_core_icmp" + family
        producer = extract(a, name)
        assert producer == extract(b, name)
        dst = {"4": "{96'd0,meta_data[191:160]}", "6": "meta_data[288:161]"}[family]
        taps = (HERE / "tap.svh").read_text().replace("@DST@", dst)
        run(
            work / ("tap" + family),
            "`undef FORMAL\n" + once(producer, "endmodule", taps),
            depth=2,
            unit=name,
        )
        name = "arty_top_core_errors" + family
        unit = extract(a, name)
        assert unit == extract(b, name)
        for text in [a, b]:
            top = extract(text, "arty_top_core")
            for wire, source, sink in [
                ("beat", "error_beat", "beat"),
                ("dst", "error_dst", "destination"),
            ]:
                link = "err" + family + wire
                assert top.count(f".{source}({link})") == 1
                assert top.count(f".{sink}({link})") == 1
        check = (HERE / "notice.svh").read_text().replace("@PORT@", str(position))
        model = "`undef FORMAL\n" + once(unit, "endmodule", check)
        run(work / family, model, depth=4, unit=name)
        run(work / (family + "_cover"), model, "cover", 19, covers=2, unit=name)
        bad = once(model, "notice <= deliver;", "notice <= last;")
        run(work / (family + "_bad"), bad, "bmc", 5, True, unit=name)
    unit, rtl = s["model"](a, "mux")
    assert (unit, rtl) == s["model"](b, "mux")
    model = once(rtl, "endmodule", (HERE / "rate.svh").read_text())
    run(work / "limit", model, depth=5, unit=unit)
    bad = once(model, "(cooldown == 24'h0)", "(cooldown == 24'h1)")
    run(work / "limit_bad", bad, "bmc", 6, True, unit=unit)
    for k in ["tap4", "tap6", "4", "6", "limit"]:
        path = work / k / "test"
        assert "successful proof by k-induction" in (path / "PASS").read_text()
        print(
            k,
            (path / "model/design_smt2.smt2").read_text().count("; yosys-smt2-assert "),
            "assertions",
        )


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
