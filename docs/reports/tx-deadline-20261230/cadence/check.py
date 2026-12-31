#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the signed elapsed cadence error in the actual 100 MHz store."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tx-expiry-20261230/store"))
import proof


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    top, work = (Path(arg).resolve() for arg in sys.argv[1:])
    proof.HERE = HERE
    proof.single(top, work, "cadence", "tick lag_head", horizon=15)
    target = work / "cadence"
    assert (target / "design.smt2").read_text().count("; yosys-smt2-assert ") == 6
    assert "Temporal induction successful." in (target / "induction.log").read_text()
    assert (target / "cover.log").read_text().count("Reached cover statement") == 6
    print("6 assertions, 6 témoins")
    code = (target / "stage.sv").read_text()
    for name, old, new, prop in [
        ("price", "lag - 18'h3", "lag - 18'h4", "lag == partial"),
        ("idle", "lag + 18'h1", "lag + 18'h2", "lag == partial"),
        ("edge", "tick ? lag : last_tick_lag", "last_tick_lag", "anchor == at_tick"),
        ("sign", "(~drift[17])", "1'b1", "late =="),
        ("limit", "drift >= 18'h9", "drift > 18'h9", "late =="),
        ("order", "lag - lag_head", "lag_head - lag", "drift == difference"),
    ]:
        assert code.count(old) == 1, (name, old)
        folder = work / name
        folder.mkdir(exist_ok=True)
        (folder / "stage.sv").write_text(code.replace(old, new))
        proof.run(folder, "design", ["yosys", "-Q", "../cadence/design.ys"])
        log = proof.run(folder, "negative", ["yosys-smtbmc", "-s", "z3", "--presat", "--noprogress",
                        "-t", "8", "--dump-vcd", "trace.vcd", "design.smt2"], expected=1)
        lines = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
        assert any(prop in code.splitlines()[int(n)-1] for n in lines), (name, lines)
        assert "Status: FAILED" in log and (folder / "trace.vcd").stat().st_size


if __name__ == "__main__":
    main()
