#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the real clock, closing and final valid transfer on both generated designs."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
run = runpy.run_path(str(HERE.parent / "store-20261231/store.py"))["run"]


def unit(top, name):
    (rtl,) = re.findall(
        rf"^module {name}\b.*?^endmodule$", top, re.DOTALL | re.MULTILINE
    )
    return rtl


def local(text, name, key):
    return (
        "`undef FORMAL\n"
        + unit(text, name).removesuffix("endmodule")
        + (HERE / (key + ".svh")).read_text()
    )


def check(work, key, model, name, depth, covers, mutation):
    folder = work / key
    run(folder, model, unit=name, depth=depth)
    assert "successful proof by k-induction" in (folder / "test/PASS").read_text()
    print(
        "assertions",
        (folder / "test/model/design_smt2.smt2")
        .read_text()
        .count("; yosys-smt2-assert "),
        flush=True,
    )
    if covers:
        run(
            work / (key + "_cover"),
            model,
            "cover",
            covers[1],
            covers=covers[0],
            unit=name,
        )
    if mutation:
        old, new, steps = mutation
        assert model.count(old) == 1
        run(
            work / (key + "_bad"),
            model.replace(old, new),
            "bmc",
            steps,
            True,
            unit=name,
        )


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a, b = compact.read_text(), sfd.read_text()
    for key, suffix, covers, mutation in [
        (
            "state",
            "sync_engine_state",
            (3, 25),
            ("tx_guard <= 5'b11111", "tx_guard <= 5'b11110", 25),
        ),
        ("clock", "clock", (2, 5), ("inc<=96'h2af89d2459", "inc<96'h2af89d2459", 5)),
        ("server", "server", None, None),
    ]:
        name = "arty_top_core_" + suffix
        model = local(a, name, key)
        if key == "server":
            check(work, "server_sfd", local(b, name, key), name, 1, covers, mutation)
        else:
            assert model == local(b, name, key)
        check(work, key, model, name, 1 if key == "server" else 3, covers, mutation)


def status(top):
    blocks = []
    for label in (
        "arty_top_txhdl_chan_event",
        "arty_top_core_sync_status_send",
        "arty_top_core_sync_status_cross",
        "arty_top_core_sync_status_receive",
    ):
        block = unit(top, label)
        block = block.replace("(\n  input ", "(\n  input tick,\n  input ", 1)
        assert "input tick," in block
        block = re.sub(
            r"always @\(posedge (clk\w*)\)", r"always @(posedge tick) if (\1)", block
        )
        blocks.append(block)
    sync = unit(top, "arty_top_core_sync")
    adapter = (
        sync[sync.index("  wire [216:0] e_tx_data;") : sync.index("  wire s;")]
        + sync[
            sync.index("  arty_top_core_sync_status_send ") : sync.index(
                "  arty_top_core_sync_command_send "
            )
        ]
    )
    adapter = adapter.replace("(\n    .", "(\n    .tick(tick), .")
    assert adapter.count(".tick(tick)") == 5
    header = """module drain(input tick, input [7:0] slow_st, input s, input [31:0] i,i6,slow_dl,slow_ds,
    input [63:0] t, input [95:0] time_rw, net_time);
    wire sy;
    wire [7:0] st;
    wire [31:0] id,id6,dl,ds;
    wire [63:0] ts;
"""
    return "\n".join(
        ["`undef FORMAL", *blocks, header, adapter, (HERE / "status.svh").read_text()]
    )


def enable(block):
    block = block.replace("(\n  input ", "(\n  input tick,\n  input ", 1)
    assert "input tick," in block
    block = block.replace("(\n    .", "(\n    .tick(tick), .")
    return re.sub(
        r"always @\(posedge (clk\w*)\)", r"always @(posedge tick) if (\1)", block
    )


def timing(top, network):
    prefix = "arty_top_core_time_" + ("network" if network else "sync")
    slow = "clk_net" if network else "clk_sync"
    blocks = [enable(unit(top, "arty_top_txhdl_chan"))]
    for suffix in ("send", "cdc", "receive"):
        mod = unit(top, prefix + "_" + suffix)
        if suffix == "cdc":
            mod = mod.replace(
                "input clk,", "input clk, output [3:0] depth, output capacity,"
            )
            mod = mod.replace(
                "endmodule", "assign depth=wbin-rbin; assign capacity=!full;\nendmodule"
            )
        blocks.append(enable(mod))
    parent = unit(top, prefix)
    parent = parent.replace(
        "input clk,", "input clk, output [3:0] depth, output capacity,"
    )
    parent = parent.replace(
        " cdc(\n    .", " cdc(\n    .depth(depth), .capacity(capacity), ."
    )
    blocks.append(enable(parent))
    monitor = (HERE / "timing.svh").read_text().replace("@MODULE", prefix)
    monitor = monitor.replace("@SLOW", slow).replace(
        "@RESET", slow.replace("clk", "rst")
    )
    monitor = monitor.replace("@BITS", "1" if network else "2")
    monitor = monitor.replace("@LAG1", "9" if network else "17").replace(
        "@LAG0", "10" if network else "20"
    )
    return "\n".join(["`undef FORMAL", *blocks, monitor])


def command(top):
    blocks = []
    for label in (
        "arty_top_txhdl_chan",
        "arty_top_core_sync_command_send",
        "arty_top_core_command_cross",
        "arty_top_core_command_receive",
    ):
        blocks.append(enable(unit(top, label)))
    core = unit(top, "arty_top_core")
    sync = unit(top, "arty_top_core_sync")
    channels = core[
        core.index("  wire [128:0] commands_tx_data;") : core.index(
            "  wire [128:0] fast_commands_tx_data;"
        )
    ]
    channels += re.search(
        r"^  wire \[128:0\] fast_commands_tx_data;.*?^  \);",
        core,
        re.DOTALL | re.MULTILINE,
    )[0]
    for parent, label in [
        (sync, "sync_command_send"),
        (core, "command_cross"),
        (core, "command_receive"),
    ]:
        channels += (
            re.search(
                rf"^  arty_top_core_{label} .*?^  \);", parent, re.DOTALL | re.MULTILINE
            )[0]
            + "\n"
        )
    channels = channels.replace("(\n    .", "(\n    .tick(tick), .")
    assert channels.count(".tick(tick)") == 5
    for term in ("data", "valid", "ready"):
        channels = channels.replace(
            f".out_{term}(commands_{term})", f".out_{term}(commands_tx_{term})"
        )
    return "\n".join(
        [
            "`undef FORMAL",
            *blocks,
            (HERE / "command.svh").read_text().replace("@PATH", channels),
        ]
    )


def pdr(work, label, model):
    import subprocess

    folder = work / label
    folder.mkdir(parents=True)
    (folder / "store.sv").write_text(model)
    (folder / "test.sby").write_text("""[options]
mode prove
timeout 240
[engines]
abc pdr
[script]
read_verilog -formal -sv -noautowire store.sv
hierarchy -top drain
flatten
proc
delete -output w:*
opt_clean -purge
prep -top drain
memory_map
opt -full
check -assert
[files]
store.sv
""")
    with (folder / "log").open("w") as log:
        subprocess.run(
            ["sby", "test.sby"],
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    assert "engine_0 (abc pdr) returned PASS" in (folder / "test/PASS").read_text()
    print(
        label,
        "PASS PDR",
        model.split("// SPDX-License-Identifier: Apache-2.0")[-1].count("assert ("),
        "assertions",
        flush=True,
    )


def wiring(top):
    def ports(parent, name, **expected):
        (body,) = re.findall(
            rf"^  {parent}_{name} {name}\((.*?)^  \);",
            unit(top, parent),
            re.MULTILINE | re.DOTALL,
        )
        got = dict(re.findall(r"\.(\w+)\((\w+)\)", body))
        assert all(got[k] == v for k, v in expected.items()), name
        for signal in ("clk", "rst", "clk_net", "rst_net", "clk_sync", "rst_sync"):
            assert signal not in got or got[signal] == signal

    base = "arty_top_core"
    ports(
        base,
        "clock",
        time_rw="fast_time",
        stepped="stepped",
        step="step",
        step_en="step_en",
    )
    ports(
        base,
        "epoch_time",
        time_rw="fast_time",
        stepped="stepped",
        snapshot="epoch_snapshot",
    )
    ports(base, "time_network", time_rw="epoch_snapshot", out_rw="time_rw")
    ports(base, "time_sync", time_rw="epoch_snapshot", out_rw="slow_time")
    ports(
        base,
        "sync",
        time_rw="slow_time",
        net_time="time_rw",
        st="stratum",
        commands_data="commands_tx_data",
        commands_valid="commands_tx_valid",
        commands_ready="commands_tx_ready",
    )
    ports(
        base,
        "server",
        stratum="stratum",
        time_rw="time_rw",
        reply_valid="rp_tx_valid",
        reply_data="rp_tx_data",
        reply_ready="rp_tx_ready",
        reply_meta_valid="rm_tx_valid",
    )
    ports(
        base + "_sync",
        "engine",
        time_rw="time_rw",
        stratum="slow_st",
        step_en="en",
        step="ste",
    )
    ports(
        base + "_sync_engine",
        "state",
        time_rw="time_rw",
        stratum="raw_stratum",
        leap_boundary="boundary",
        clock_leap="clock_li",
    )
    ports(
        base + "_sync_engine",
        "leap_apply",
        time_rw="time_rw",
        stratum="raw_stratum",
        boundary="boundary",
        clock_li="clock_li",
        status="stratum",
        pulse="step_en",
        step="step",
    )
    assert "assign snapshot = {time_rw[95:16], epoch_w};" in unit(
        top, base + "_epoch_time"
    )
    assert (
        "assign epoch_w = ((epoch + {{15{1'b0}}, stepped}) | (epoch & 16'b1000000000000000));"
        in unit(top, base + "_epoch_time")
    )
    # Data words move together. In particular neither ready nor valid
    # depend on data, so a symbolic marker on bit 0 suffices for age.
    for stem in ("time_sync", "time_network"):
        path = base + "_" + stem
        assert "assign out_data = time_rw;" in unit(top, path + "_send")
        cdc = unit(top, path + "_cdc")
        assert (
            "mem[wbin[2:0]] <= inp_data;" in cdc
            and "assign out_data = mem[rbin[2:0]];" in cdc
        )
        assert "value <= inp_data;" in unit(top, path + "_receive")
        assert "assign out_rw = value;" in unit(top, path + "_receive")
        for suffix in ("", "_send", "_cdc", "_receive"):
            assert not re.search(
                r"\b(time_rw|\w*_data|value|out_rw)\[", unit(top, path + suffix)
            )


def paths(compact, sfd, work):
    a, b = compact.read_text(), sfd.read_text()
    for rtl in (a, b):
        wiring(rtl)
    assert unit(a, "arty_top_core_sync_engine_leap_apply") == unit(
        b, "arty_top_core_sync_engine_leap_apply"
    )
    assert status(a) == status(b)
    print("both profiles wiring PASS", flush=True)
    check(
        work,
        "status",
        status(a),
        "drain",
        55,
        (3, 54),
        ("8'b00010000 | guard", "8'b00010000", 54),
    )
    for label, make, depth in [
        ("command", command, 24),
        ("network", lambda top: timing(top, True), 36),
        ("sync", lambda top: timing(top, False), 66),
    ]:
        model = make(a)
        assert model == make(b)
        pdr(work, label, model)
        run(work / (label + "_cover"), model, "cover", depth, covers=2, unit="drain")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    args = list(map(Path, sys.argv[1:]))
    paths(*args)
    main(*args)
