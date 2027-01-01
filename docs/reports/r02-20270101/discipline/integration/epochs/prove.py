#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the E1 epoch argument with the integrated service-step controller."""

import hashlib
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E1 = HERE.parents[2] / "entrelacement/epochs"
base = runpy.run_path(str(E1 / "prove.py"))
engine = base["ENGINE"]
unit, once, check = (base[key] for key in ("unit", "once", "check"))
run = base["h"]["run"]


def servo(src):
    model = base["local"](src, engine + "_servo", "servo")
    return once(model, (E1 / "servo.svh").read_text(), (HERE / "servo.svh").read_text())


def chain(src):
    # Reuse the actual instances and interconnect extracted by E1. Only
    # export more internal signals and replace the old single-step monitor.
    ref = base["chain"](src)
    before, after = (E1 / "chain.svh").read_text().split("@PATH")
    start, stop = (HERE / "chain.svh").read_text().split("@PATH")
    ref = once(once(ref, before, start), after, stop)
    ref = once(
        ref,
        "output spike, startup,",
        "output armed, service, blocked, large_spike, "
        "output [31:0] witness, output spike, startup,",
    )
    ref = once(
        ref,
        "assign spike=small_spike;",
        """
  assign armed=armed_step;
  assign large_spike=(st==2 && !small_spike && !panic_hold);
  assign service=confirmed;
  assign blocked=requalify;
  assign witness=witness_second;
  assign spike=small_spike;""",
    )
    return once(
        ref,
        ".spike(spike),",
        ".armed(armed), .service(service), .blocked(blocked), "
        ".large_spike(large_spike), .witness(witness), .spike(spike),",
    )


def rejected(folder, statement):
    lines = (folder / "store.sv").read_text().splitlines()
    line = lines.index("    " + statement) + 1
    assert f"store.sv:{line}." in (folder / "test/FAIL").read_text()


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for profile, path in (("compact", compact), ("sfd", sfd)):
        print(profile, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
    a, b = compact.read_text(), sfd.read_text()
    for src in (a, b):
        base["wiring"](src)
    assert 4 * 4 * 0x2AF89D2459 < 1 << 64

    model = servo(a)
    assert model == servo(b)
    check(
        work,
        "servo",
        model,
        engine + "_servo",
        4,
        (3, 7),
        (" & (~hold)) & (~panic_hold)", " & 1'b1) & (~panic_hold)", 6),
    )
    for key, name, covers, mutation in [
        ("state", engine + "_state", (1, 8), None),
        (
            "leap",
            engine + "_leap_apply",
            (3, 6),
            ("(boundary != consumed_boundary)", "1'b1", 6),
        ),
        ("epoch", "arty_top_core_epoch_time", (1, 4), None),
    ]:
        model = base["local"](a, name, key)
        assert model == base["local"](b, name, key)
        check(work, key, model, name, 3, covers, mutation)
    model = base["status"](a)
    assert model == base["status"](b)
    check(
        work,
        "status",
        model,
        "drain",
        3,
        (2, 20),
        ("assign out_sy = (current & sy);", "assign out_sy = sy;", 15),
    )

    # The guard signal and the synchronised bit cross together. Verify
    # withdrawal on the actual synchronised bit for both clock phases.
    def transport(src):
        path = base["h"]["status"](src)
        guard = (base["BASE"] / "status.svh").read_text()
        return once(path, guard, (HERE.parents[1] / "transport.svh").read_text())

    model = transport(a)
    assert model == transport(b)
    check(work, "withdraw", model, "drain", 55, (2, 54), None)

    previous = (E1.parent / "acquisition.md").read_text()
    spec = previous.split('name = "arty_top_core_client"')[1].split('"""')[1]
    name = "arty_top_core_client"
    for profile, src in (("compact", a), ("sfd", b)):
        model = "`undef FORMAL\n" + unit(src, name).removesuffix("endmodule") + spec
        check(work, "rebase_" + profile, model, name, 3, None, None)
        check(
            work,
            "anchor_" + profile,
            base["local"](src, name, "anchor"),
            name,
            3,
            None,
            None,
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
    rejected(work / "chain_bad", "assert(!live || !step_en);")

    guided = (
        model.split("    cover(had_command")[0]
        + "end\n"
        + (HERE / "guide.svh").read_text()
    )
    run(work / "guided", guided, "cover", 399, covers=1, unit="drain")
    mutant = once(guided, " & (~requalify));", " & 1'b1);")
    run(work / "guided_bad", mutant, "bmc", 335, True, unit="drain")
    rejected(work / "guided_bad", "assert(!blocked || !ssync);")

    # Check the rebase delay and the source of each new majority, including
    # interfaces whose Selected word is now 544 bits wide.
    renew = runpy.run_path(str(E1.parent / "repeat/relock/prove.py"))
    for profile, src in (("compact", a), ("sfd", b)):
        renew["wiring"](src)
        name = "arty_top_core_client"
        check(
            work / "relock",
            profile,
            renew["model"](src, name, "wait"),
            name,
            3,
            None,
            None,
        )
    for suffix, key in (("filter", "source"), ("selection", "majority")):
        name = engine + "_" + suffix
        model = renew["model"](a, name, key)
        assert model == renew["model"](b, name, key)
        check(work / "relock", key, model, name, 3, None, None)


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
