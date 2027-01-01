#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check NET-domain ND departure guards on the generated clients."""

import hashlib
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
driver = runpy.run_path(str(HERE.parents[2] / "p02-top-20261231/check.py"))
CLIENT = "arty_top_core_client"
ICMP = "arty_top_core_icmp6"
run, extract, only = (driver[k] for k in ("run", "extract", "only"))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def link(source):
    core = extract(source, "arty_top_core")
    cfg = extract(source, "arty_top_core_cfg")
    queue = only(r"^module arty_top_txhdl_chan #\(.*?^endmodule$", source) + "\n"
    cell = only(r"^  arty_top_txhdl_chan #\(\.W\(128\)\) ndres_chan\(\n.*?^  \);", core)
    common = [
        "clk_net",
        "rst_net",
        "rst",
        "local_ll",
        "local_gua",
        "gua_valid",
        "local_mac",
    ]
    shared = common + ["nd_result", "nd_flight"]
    fixed = ["gateway6", "local_ll", "local_gua", "gua_valid"] + [
        f"up{i}_{k}" for i in range(4) for k in ("v6", "addr")
    ]
    for key in fixed:
        only(rf"^  assign {key} = (?:128'b[01]+|[01]);$", cfg)
    for name, pins in {
        "cfg": {k: k for k in fixed},
        "client": {k: k for k in shared + fixed}
        | {f"nd_resolve_{k}": f"ndres_tx_{k}" for k in ("data", "valid", "ready")},
        "icmp6": {k: k for k in shared}
        | {f"resolve_{k}": f"ndres_rx_{k}" for k in ("data", "valid", "ready")},
        "ndres_chan": {"clk": "clk_net", "rst": "rst_net"}
        | {
            f"{d}_{k}": f"ndres_{d}_{k}"
            for k in ("data", "valid", "ready")
            for d in ("tx", "rx")
        },
    }.items():
        body = cell if name == "ndres_chan" else driver["instance"](core, name)
        for pin, net in pins.items():
            if only(rf"\.{pin}\((\w+)\)", body) != net:
                raise ValueError(f"{name}.{pin}")

    client = extract(source, CLIENT)
    icmp = extract(source, ICMP)
    wires = []
    for key in fixed + ["nd_result", "nd_flight", "nd_resolve_ready"]:
        decl = only(rf"input (?:\[\d+:0\] )?{key},", client)
        client = client.replace(decl, "")
        wire = decl.replace("input", "wire").replace(",", ";")
        wires.append(("(* anyconst *) " if key in fixed else "") + wire)
    # The producer runs on the same NET clock. Let all other inputs,
    # including the asynchronous SFD toggle, range freely.
    pins = {}
    for width, name in re.findall(r"\binput (\[\d+:0\] )?(\w+)", icmp.split("\n);")[0]):
        if name in common:
            pins[name] = name
        elif name.startswith("resolve_"):
            pins[name] = "ndres_rx_" + name[8:]
        else:
            pins[name] = "f_in_" + name
            wires.append(f"(* anyseq *) wire {width}{pins[name]};")
    outputs = {
        "f_busy": "waiting || rs0 || rs1 || solicitation",
        "f_busy_ip": "(rs0 || rs1) ? target : resolving",
        "f_sent_ip": "resolving",
        "f_final": "ns_end",
        "f_edge": "sfd_edge",
    }
    for key, expr in outputs.items():
        width = "[127:0] " if key.endswith("_ip") else ""
        wires.append(f"wire {width}{key};")
        icmp = icmp.replace("\n);", f",\n  output {width}{key}\n);", 1)
        icmp = icmp.replace("\nendmodule", f"\n  assign {key} = {expr};\nendmodule")
    pins.update({k: k for k in ["nd_flight", "nd_result", *outputs]})
    pins["resolve_ready"] = "ndres_rx_ready"
    wires.extend(
        ["wire [127:0] ndres_rx_data;", "wire ndres_rx_valid, ndres_rx_ready;"]
    )
    wires.append(cell.replace("ndres_tx_", "nd_resolve_"))
    wires.append(
        ICMP
        + " icmp6(\n    "
        + ",\n    ".join(f".{k}({v})" for k, v in pins.items())
        + "\n);"
    )
    return (
        queue
        + icmp
        + client.replace("\n);", "\n);\n" + "\n".join(wires), 1).removesuffix(
            "endmodule\n"
        )
    )


def negative(work, model, clause):
    # The four-entry client memories are mapped for these long guided traces.
    # Require the actual counterexample at the intended assertion.
    work.mkdir(parents=True)
    source = "`undef FORMAL\n" + model
    (line,) = [
        i for i, s in enumerate(source.splitlines(), 1) if f"assert ({clause});" in s
    ]
    (work / "model.sv").write_text(source)
    (work / "check.sby").write_text("""[options]
mode bmc
depth 66
timeout 240

[engines]
smtbmc z3

[script]
read_verilog -formal -sv -noautowire model.sv
hierarchy -check -top f_trial
proc
flatten
prep -top f_trial
memory_map
opt
select -assert-none t:$assume r:FLAVOR=assume

[files]
model.sv
""")
    with (work / "run.log").open("w") as log:
        proc = subprocess.run(
            ["sby", "check.sby"],
            check=False,
            cwd=work,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    if proc.returncode != 2 or (work / "check/status").read_text().split()[0] != "FAIL":
        raise ValueError(work / "run.log")
    text = (work / "run.log").read_text()
    if not re.search(rf"Assert failed.*model.sv:{line}\.", text):
        raise ValueError(work / "run.log")
    step = only(rf"failed assertion .*? at model.sv:{line}\.[^\n]+ step (\d+)", text)
    print(work.name, "bmc FAIL expected at step", step, flush=True)


def guided(linked):
    producer = runpy.run_path(str(HERE.parents[1] / "confirmed/formal/prove.py"))
    packet = only(
        r"localparam \[255:0\] NA = (256'h[0-9a-f]+);", producer["guide"](1, group=True)
    )
    guide = (HERE / "guide.svh").read_text().replace("@DATA@", packet)
    body = re.sub(
        r"^\(\* any(?:seq|const) \*\) wire .*?;\n", "", linked, flags=re.MULTILINE
    )
    body = body.replace("wire f_busy;\n", guide + "wire f_busy;\n")
    pins = driver["inputs"](linked)
    pins.update(
        clk_net="clk_net",
        up0_en="1'b1",
        up1_en="1'b1",
        up2_en="1'b1",
        poll_log2="8'd6",
        time_rw="{6'd0, f_tick, 42'd0, f_epoch}",
        nd_lookup_ready="1'b1",
        nd_rsp_valid="1'b1",
        local_mac="48'h024e54500001",
    )
    wrapper = (HERE.parents[1] / "client/guide.svh").read_text().replace("@STEP@", "0")
    wrapper = wrapper.replace(
        "@PINS@", ",\n    ".join(f".{key}({value})" for key, value in pins.items())
    )
    return body, wrapper.replace("f_t < 30 ? 0 : 16;", "f_t < 45 ? 0 : 32;")


def witnesses(work, linked):
    body, wrapper = guided(linked)
    checks = (HERE / "cover.svh").read_text()
    model = body + checks + wrapper
    print("witness", digest(model), flush=True)
    prior = runpy.run_path(str(HERE.parents[1] / "client/prove.py"))
    prior["cover"](work / "handover", model, checks.count("cover ("))

    owner = "assign nd_owner = ((nd_held != 4'h0) ? nd_held : nd_active);"
    for label, old, new, monitor, clause in (
        (
            "short",
            "(arm0 | nd_held[0]) ? 4'b1000",
            "(arm0 | nd_held[0]) ? 4'b0111",
            "client",
            "f_left == 8",
        ),
        ("reload", "(arm0 | nd_held[0])", "arm0", "client", "f_left == 8"),
        (
            "forget",
            owner,
            "assign nd_owner = nd_active;",
            "product",
            "!nd_flight || nd_held || f_busy",
        ),
        (
            "mix",
            owner,
            "assign nd_owner = nd_active ? nd_active : nd_held;",
            "product",
            "!nd_held || nd_held == f_snapshot",
        ),
    ):
        if body.count(old) != 1:
            raise ValueError(f"{label} mutation mismatch")
        checks = (HERE / f"{monitor}.svh").read_text()
        mutant = body.replace(old, new) + checks + wrapper
        if label == "reload":
            # Arrange a divider tick while the first NS is still in flight.
            # Only the negative control needs the different initial phase.
            mutant = mutant.replace(
                "reg [22:0] res_div = 23'h0;", "reg [22:0] res_div = 23'h7fffd4;"
            )
        negative(work / label, mutant, clause)


def main(compact, sfd, work):
    os.umask(0o077)
    if not __debug__ or not work.resolve().is_relative_to(HERE.parents[4] / "out"):
        raise ValueError("use a new private directory below out/ and enable assertions")
    for profile, path in (("compact", compact), ("sfd", sfd)):
        source = path.read_text()
        raw = extract(source, CLIENT)
        checks = (HERE / "client.svh").read_text()
        model = raw.removesuffix("endmodule\n") + checks
        print(profile, digest(raw), "monitor", digest(model), flush=True)
        run(
            work / (profile + "-client"),
            model,
            CLIENT,
            depth=3,
            count=checks.count("assert ("),
        )

        product = link(source)
        checks = (HERE / "product.svh").read_text()
        lemmas = (HERE / "producer.svh").read_text()
        boundary = "endmodule\nmodule " + CLIENT
        if product.count(boundary) != 1:
            raise ValueError("unexpected module boundaries")
        model = product.replace(boundary, lemmas + boundary) + checks
        print(profile, "linked monitor", digest(model), flush=True)
        run(
            work / (profile + "-product"),
            model,
            CLIENT,
            depth=2,
            count=(checks + lemmas).count("assert ("),
        )
    witnesses(work, link(compact.read_text()))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
