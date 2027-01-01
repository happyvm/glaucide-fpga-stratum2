# SPDX-License-Identifier: Apache-2.0
"""Build a NET control cone from the actual instances and registered FIFOs."""

import re
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
tail = runpy.run_path(str(HERE.parent / "tx-admission-20261230/tails/run.py"))
only, core_name = tail["only"], tail["CORE"]
extract = tail["CREDITS"]["extract"]
links = ["q4", "uq4", "ut4r", "a4r", "h1", "q6", "uq6", "ut6r", "a6r", "h2"]


def family(f, h):
    # q, uq, UDP collecting, ut, a, h. A control grant enters at a;
    # the client enters at uq. IP transfers its header at request acceptance.
    sequence = [f"q{f}", f"uq{f}", None, f"ut{f}r", f"a{f}r", f"h{h}"]
    result = []
    total = 0
    inc = f"{{4'd0,q{f}_tx_valid && q{f}_tx_ready}}"
    previous = "5'd0"
    for i, link in enumerate(sequence):
        if i == 1:
            inc += f" + (poll{f} != 0)"
        if i == 4:
            inc += f" + control{f}"
        name = f"v{f}_count{i}"
        if link:
            occupancy = f"{link}_rx_valid + !{link}_tx_ready"
            pop = f"{link}_rx_valid && {link}_rx_ready"
            result.append(
                f"always @(posedge clk_net) assert ({link}_tx_ready || {link}_rx_valid);"
            )
            total += 2
        else:
            occupancy = f"(udp{f}_tx_st != 0 && udp{f}_tx_st != 3)"
            pop = f"ut{f}r_tx_valid && ut{f}r_tx_ready"
            total += 1
        result.append(f"""
reg [4:0] {name} = 0;
always @(posedge clk_net) begin
    assert ({name} == {previous} + {occupancy});
    assert ({name} <= {total});
    if (rst_net) {name} <= 0;
    else {name} <= {name} + {inc} - ({pop});
end""")
        previous = name
    return "\n".join(result)


def route(source):
    blocks = tail["blocks"](source)  # includes the existing wiring checks
    model = tail["build"](blocks)
    core = blocks[core_name]
    definitions, objects = [], []
    known = {"clk_net", "rst_net", "rst", "mac", "arp_grant", "b_rx_valid", "b_rx_data"}
    known.update(f"{p}{i}_rx_ready" for i in range(4) for p in "hp")
    signals, driven = {}, set()

    def connect(raw, module, outputs=()):
        for port, net in re.findall(r"\.(\w+)\((\w+)\)", raw):
            if port == "W" or net in known:
                continue
            direction, width = only(
                rf"\b(input|output) (?:\[([\d]+):0\] )?{port}\b", module
            )
            if net in signals and signals[net] != width:
                raise ValueError(f"width mismatch {net}")
            signals[net] = width
            if direction == "output":
                if net in driven:
                    raise ValueError(f"duplicate driver {net}")
                driven.add(net)
        taps = []
        for port, width in outputs:
            name = raw.split("(")[0].split()[-1] + "_" + port
            module = module.replace(
                "\n);", f",\n  output [{width - 1}:0] tap_{port}\n);", 1
            )
            module = module.replace(
                "endmodule", f"  assign tap_{port} = {port};\nendmodule"
            )
            taps.append(f".tap_{port}({name})")
            signals[name] = str(width - 1)
            driven.add(name)
        if taps:
            raw = raw.removesuffix("\n  );") + ",\n    " + ", ".join(taps) + "\n  );"
        definitions.append(module)
        objects.append(raw)

    for name in [
        "route",
        "uarb4",
        "uarb6",
        "udp4_tx",
        "udp6_tx",
        "arb4",
        "arb6",
        "ipv4_tx",
        "ipv6_tx",
        "idle_h3",
        "eth_tx_fcs",
    ]:
        label = "fcs" if name == "eth_tx_fcs" else name
        parent = blocks[tail["ETH"]] if label == "fcs" else core
        raw = only(rf"^  {core_name}_{name} {label}\(\n.*?^  \);", parent)
        outputs = {
            "route": [("pending", 7), ("outstanding", 8)],
            "udp4_tx": [("st", 3)],
            "udp6_tx": [("st", 3)],
            "fcs": [("st", 3)],
        }
        connect(raw, extract(source, core_name + "_" + name), outputs.get(label, ()))
    for link in links + ["h3"]:
        raw = only(
            rf"^  arty_top_txhdl_chan #\(\.W\(\d+\)\) {link}_chan\(\n.*?^  \);", core
        )
        # Descriptor values cannot affect FIFO occupancy. Free the decoded
        # input to each consumer, leaving all handshake links intact.
        raw = re.sub(r"\.(tx|rx)_data\(\w+\)", r".\1_data()", raw)
        raw = raw.replace(".tx_data()", ".tx_data('0)")
        objects.append(raw)
        for side in ["tx", "rx"]:
            for key in ["valid", "ready"]:
                net = f"{link}_{side}_{key}"
                if net in known:
                    continue
                signals[net] = ""
                if net.endswith(("tx_ready", "rx_valid")):
                    driven.add(net)
    objects.append(only(r"^  assign route_tie\d+ = 1'b1;$", core))
    driven.add(only(r"^  assign (route_tie\d+) = 1'b1;$", core))
    # The Ethernet cone already contains tx_arb. Bind its descriptor inputs,
    # reservation and FCS handshake to the original drivers above.
    body = model.split("module tails(", 1)[1].split("\n);", 1)[1]
    inputs = ["input clk_net, rst_net, rst", "input [47:0] mac"]
    for i in range(4):
        for bus, size in [("h", 64), ("p", 38)]:
            if bus == "h" and i:  # connected FIFO or idle lane
                signals[f"h{i}_rx_data"] = str(size - 1)
                continue
            inputs += [
                f"input [{size - 1}:0] {bus}{i}_rx_data",
                f"input {bus}{i}_rx_valid",
            ]
    internal = []
    for net, width in signals.items():
        decl = (f"[{width}:0] " if width else "") + net
        if net in driven:
            internal.append("wire " + decl + ";")
        else:
            inputs.append("input " + decl)
    for link in links:
        for side in ["rx", "tx"]:
            for kind in ["ready", "valid"]:
                net = f"{link}_{side}_{kind}"
                if net not in known | driven:
                    raise ValueError("floating handshake " + net)
    if (
        not {
            "reserve",
            "finished",
            "b_rx_ready",
            "h3_rx_valid",
            "h3_tx_valid",
            "poll4",
            "poll6",
            "control4",
            "control6",
        }
        <= driven
    ):
        raise ValueError("missing feedback")
    header = "module joined(\n  " + ",\n  ".join(inputs) + "\n);"
    checks = (
        (HERE / "route.svh")
        .read_text()
        .replace("@FAMILIES@", family(4, 1) + "\n" + family(6, 2))
    )
    return "\n".join(
        [
            model.split("module tails(")[0],
            *definitions,
            header,
            *internal,
            body.removesuffix("endmodule\n"),
            *objects,
            checks,
            "endmodule\n",
        ]
    )
