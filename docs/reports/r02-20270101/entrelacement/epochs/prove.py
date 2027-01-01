#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""R02 E1. Generate private formal checks from both local top files."""

import hashlib
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2] / "s01-calendar-20270101"
h = runpy.run_path(str(BASE / "prove.py"))
unit = h["unit"]
check = h["check"]
ENGINE = "arty_top_core_sync_engine"


def local(src, name, key):
    return (
        "`undef FORMAL\n"
        + unit(src, name).removesuffix("endmodule")
        + (HERE / f"{key}.svh").read_text()
    )


def once(text, old, new):
    assert text.count(old) == 1
    return text.replace(old, new)


def status(src):
    model = h["status"](src).removesuffix((BASE / "status.svh").read_text())
    for module, port, value, width in (
        ("status_send", "send_epochs", "epochs", 48),
        ("status_receive", "held", "{epoch,sy}", 17),
    ):
        name = f"arty_top_core_sync_{module}"
        old = unit(model, name)
        decl = f" [{width - 1}:0] {port}"
        new = once(old, "input tick,", f"input tick, output{decl},")
        new = once(new, "endmodule", f"assign {port}={value};\nendmodule")
        model = once(model, old, new)
        model = once(
            model,
            f"  {name} {module}(",
            f"  wire{decl};\n  {name} {module}(.{port}({port}),",
        )
    return model + (HERE / "status.svh").read_text()


def chain(src):
    servo = unit(src, ENGINE + "_servo")
    servo = once(
        servo,
        "input rst_sync,",
        "input rst_sync, output spike, startup, accepted, waiting, needs, output [15:0] waiting_tag,",
    )
    servo = once(
        servo,
        "endmodule",
        """
  assign spike=small_spike;
  assign startup=nset;
  assign accepted=proc;
  assign waiting=step_wait;
  assign needs=need_correction;
  assign waiting_tag=step_epoch;
endmodule""",
    )
    engine = unit(src, ENGINE)

    def through_instance(start):
        i = engine.index(start)
        return engine[i : engine.index("  );", i) + 4] + "\n"

    path = (
        through_instance("  wire [15:0] leaps_tx_data;")
        + through_instance(f"  {ENGINE}_servo servo(")
        + through_instance(f"  {ENGINE}_leap_apply leap_apply(")
    )
    path = once(
        path,
        "_servo servo(",
        """_servo servo(
    .spike(spike), .startup(startup), .accepted(accepted),
    .waiting(waiting), .needs(needs), .waiting_tag(waiting_tag),""",
    )
    return "\n".join(
        [
            "`undef FORMAL",
            unit(src, "arty_top_txhdl_chan"),
            servo,
            unit(src, ENGINE + "_leap_apply"),
            (HERE / "chain.svh").read_text().replace("@PATH", path),
        ]
    )


def wiring(src):
    h["wiring"](src)
    core = "arty_top_core"
    sync = core + "_sync"
    for parent, child, pins in (
        (core, "sync", {"sy": "synced"}),
        (core, "client", {f"up{i}_en": f"up{i}_en" for i in range(4)}),
        (core, "server", {"synced": "synced"}),
        (sync, "engine", {"synced": "s"}),
        (ENGINE, "state", {"servo_synced": "ssync", "synced": "synced"}),
    ):
        (inst,) = unit(src, parent).split(f"  {parent}_{child} {child}(")[1:]
        body = inst.split("  );", 1)[0]
        for pin, signal in pins.items():
            assert body.count(f".{pin}({signal})") == 1
    server = unit(src, core + "_server")
    assert "assign clock_ok = (sync | 1'h0);" in server
    assert "assign sync = ((synced & " in server
    assert "reg [95:0] acc = 96'h0;" in unit(src, core + "_clock")
    assert all(f"assign up{i}_en = 1;" in src for i in range(4))
    assert "assign selection_tie6 = 3'b100;" in src
    assert ".n_en(selection_tie6)" in src
    assert "st <= step_en;" in unit(src, core + "_clock")
    assert "assign stepped = st;" in unit(src, core + "_clock")


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for profile, path in (("compact", compact), ("sfd", sfd)):
        print(profile, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
    a, b = compact.read_text(), sfd.read_text()
    for src in (a, b):
        wiring(src)
    inc = 0x2AF89D2459  # clock.svh, proven bound in units of 2**-64 seconds.
    assert 4 * 4 * inc < 1 << 64
    ticks = (31 << 58) // inc + 1
    assert ticks * 10 - 130 == 484_132_810

    for key, suffix, covers, mutation in [
        (
            "servo",
            "servo",
            (3, 7),
            (" & (~hold)) & (~panic_hold)", " & 1'b1) & (~panic_hold)", 6),
        ),
        ("state", "state", (1, 8), None),
        ("leap", "leap_apply", (3, 6), ("(boundary != consumed_boundary)", "1'b1", 6)),
    ]:
        name = f"{ENGINE}_{suffix}"
        model = local(a, name, key)
        assert model == local(b, name, key)
        check(work, key, model, name, 3, covers, mutation)

    name = "arty_top_core_epoch_time"
    model = local(a, name, "epoch")
    assert model == local(b, name, "epoch")
    check(work, "epoch", model, name, 3, (1, 4), None)
    model = status(a)
    assert model == status(b)
    check(
        work,
        "status",
        model,
        "drain",
        3,
        (2, 20),
        ("assign out_sy = (current & sy);", "assign out_sy = sy;", 15),
    )

    # Repeat the client rebase assertion from the acquisition argument against
    # the current profiles. Keep its single source, even if the tops differ.
    previous = (HERE.parent / "acquisition.md").read_text()
    spec = previous.split('name = "arty_top_core_client"')[1].split('"""')[1]
    name = "arty_top_core_client"
    for profile, src in (("compact", a), ("sfd", b)):
        model = "`undef FORMAL\n" + unit(src, name).removesuffix("endmodule") + spec
        check(work, "rebase_" + profile, model, name, 3, None, None)
        check(
            work, "anchor_" + profile, local(src, name, "anchor"), name, 3, None, None
        )

    model = chain(a)
    assert model == chain(b)
    check(
        work,
        "chain",
        model,
        "drain",
        5,
        (3, 24),
        ("assume(arrival || !change || !crossings);", "", 15),
    )

    # Check that the deliberately unphysical excursion actually exercised
    # a second command in flight, not an unrelated invariant.
    lines = (work / "chain_bad/store.sv").read_text().splitlines()
    line = lines.index("    assert(!live || !step_en);") + 1
    assert f"store.sv:{line}." in (work / "chain_bad/test/FAIL").read_text()


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
