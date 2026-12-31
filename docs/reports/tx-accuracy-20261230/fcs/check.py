#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the two control inputs can only change a discarded FCS bit."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tx-expiry-20261230/store"))
import proof


def extract(path):
    unit, = re.findall(r"^module arty_top_core_eth_tx_fcs\(.*?^endmodule", path.read_text(), re.M | re.S)
    return unit


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    top, full, plain, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    source = extract(top)
    assert source == extract(full) == extract(plain)
    # Expose both complete register vectors to strengthen induction.
    assert source.count("  output finished") == 1
    assert len(re.findall(r"^  reg ", source, re.M)) == 6
    source = source.replace("  output finished", "  output finished, output [86:0] state")
    source = source.replace("endmodule", "  assign state = {st, count, crc, data, n, error};\nendmodule")
    model = "`undef FORMAL\n" + source + "\n" + (HERE / "miter.svh").read_text()
    for name, old, new in [
        ("reference", "", ""),
        ("allow_warp", "real_time & compare_t3", "compare_t3"),
        ("allow_history", "real_time & compare_t3", "real_time"),
        ("inside_crc", ") | mark)", ") | (mark << 16))"),
    ]:
        folder = work / name
        folder.mkdir(parents=True, exist_ok=True)
        assert not old or source.count(old) == 1
        (folder / "stage.sv").write_text(model.replace(old, new, 1) if old else model)
        (folder / "design.ys").write_text("""read_verilog -formal -sv -noautowire stage.sv
hierarchy -check -top miter
proc
flatten
opt
chformal -lower
dffunmap
opt_clean
check -assert
write_smt2 -wires design.smt2
chformal -cover -remove
chformal -assume -remove
techmap
opt
opt_clean
sat -verify -prove-asserts -tempinduct -maxsteps 2 -seq 1
""")
        script = folder / "design.ys"
        if old:
            script.write_text(script.read_text().split("chformal -cover")[0])
        design = proof.run(folder, "design", ["yosys", "-Q", "design.ys"])
        if not old:
            assert "Induction step proven: SUCCESS!" in design
        args = ["yosys-smtbmc", "-s", "z3", "--presat", "--noprogress"]
        if old:
            log = proof.run(folder, "negative", [*args, "-t", "24", "--dump-vcd", "bad.vcd",
                                                 "design.smt2"], expected=1)
            assert "Status: FAILED" in log and (folder / "bad.vcd").stat().st_size
            failed = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
            assert any("normal ^ tagged_word" in model.splitlines()[int(n)-1] for n in failed)
            continue
        log = proof.run(folder, "cover", [*args, "-c", "-t", "24", "--dump-vcd",
                                          "trace%.vcd", "design.smt2"])
        assert "Status: PASSED" in log
        assert log.count("Reached cover statement") == 5


if __name__ == "__main__":
    main()
