# SPDX-License-Identifier: Apache-2.0
"""Extract the two NTP producers and their paths to the IP request ports."""

import re
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
P02 = runpy.run_path(str(HERE.parent / "p02-top-20261231/check.py"))
only, extract, core = (P02[k] for k in ("only", "extract", "CORE"))
TAPS = {
    "server": "st:3 k:7 length:7 aes_block:7 aes_round:4 aes_column:2 stale:1 tx_guard:1 abort_reply:1 rx_stale:1",
    "client": "st:4 k:7 length:7 s_v6:1 rebase_n:1",
    "route": "st:1 fam:1 delay:8",
    "uarb4": "st:1 gr:1",
    "uarb6": "st:1 gr:1",
    "udp4_tx": "st:3 n:8 len:16 oc:8 abort:1 sport:16 dport:16 hd:64",
    "udp6_tx": "st:3 n:8 len:16 oc:8 abort:1 sport:16 dport:16 hd:64",
}
PAIRS = [("rm", "rp", "route_left")]
for family in "46":
    PAIRS.extend(
        [
            (prefix + "q" + family, prefix + "y" + family, sink + family)
            for prefix, sink in [
                ("", "from_server"),
                ("c", "from_client"),
                ("u", "collect"),
            ]
        ]
    )


def build(source):
    P02["credits"]["verify_wiring"](source)
    parent = extract(source, core)
    defs, body, internal = [], [], []
    signals, driven = {}, set()
    for name, taps in TAPS.items():
        raw = P02["instance"](parent, name)
        module = extract(source, core + "_" + name)
        if name == "client":
            # Use the same fixed four peer slots as the previous proof.
            module = P02["client"](source, monitor=False)
            raw = re.sub(
                r"^    \.(?:up[0-3]_(?:addr|en|v6)|poll_log2)\(\w+\),\n",
                "",
                raw,
                flags=re.MULTILINE,
            )
        header = module.split(f"module {core}_{name}(")[1].split("\n);")[0]
        ports = {
            port: (mode, size)
            for mode, size, port in re.findall(
                r"\b(input|output) (?:\[(\d+):0\] )?(\w+)", header
            )
        }
        for port, net in re.findall(r"\.(\w+)\((\w+)\)", raw):
            mode, size = ports.pop(port)
            if signals.setdefault(net, size) != size:
                raise ValueError(f"width mismatch for {net}")
            if mode == "output":
                if net in driven:
                    raise ValueError(f"duplicate driver {net}")
                driven.add(net)
        if ports:
            raise ValueError(ports)
        suffix = "endmodule\n"
        for tap in taps.split():
            port, width = tap.split(":")
            size = "" if width == "1" else f"[{int(width) - 1}:0] "
            net = f"{name}_{port}"
            internal.append(f"wire {size}{net};")
            raw = raw.removesuffix("\n  );") + f",\n    .tap_{port}({net})\n  );"
            start, end = module.rsplit("\n);\n", 1)
            module = (
                start + f",\n  output {size}tap_{port}\n);\n" + end.removesuffix(suffix)
            )
            module += f"  assign tap_{port} = {port};\n" + suffix
        defs.append(module)
        body.append(raw)

    chan = only(r"^module arty_top_txhdl_chan #.*?^endmodule$", source)
    chan = chan.replace("\n);", ", output [W-1:0] tap_tail\n);", 1)
    defs.append(chan.replace("endmodule", "  assign tap_tail = tail;\nendmodule"))
    for head, pay, _ in PAIRS:
        for link in (head, pay):
            for side in ("tx", "rx"):
                for kind in ("valid", "ready", "data"):
                    net = f"{link}_{side}_{kind}"
                    if net not in signals or (net in driven) != (
                        (side == "tx") != (kind == "ready")
                    ):
                        raise ValueError("bad channel endpoint " + net)
                    driven.add(net)
            raw = only(
                rf"^  arty_top_txhdl_chan #\(\.W\(\d+\)\) {link}_chan\(.*?^  \);",
                parent,
            )
            if f".tx_data({link}_compact_tx_data)" in raw:
                code = only(
                    rf"^  // {link}: \d+ -> \d+ bits per slot\n(.*?)^`ifdef CHECK_METADATA",
                    parent,
                )
                body.append(code)
            if link == pay:
                internal.append(f"wire [37:0] {pay}_tail;")
                raw = raw.removesuffix("\n  );") + f", .tap_tail({pay}_tail)\n  );"
            body.append(raw)
    inputs = []
    for net, size in signals.items():
        decl = (f"[{size}:0] " if size else "") + net
        if net in driven:
            internal.append("wire " + decl + ";")
        else:
            inputs.append("input " + decl)
    header = "module path(\n  " + ",\n  ".join(inputs) + ",\n  output invariant\n);"
    monitor = ""
    for h, y, _ in PAIRS:
        monitor += (HERE / "count.svh").read_text().replace("@H", h).replace("@Y", y)
    monitor += (HERE / "sources.svh").read_text()
    for f in "46":
        length = "[15:0]" if f == "4" else "[23:8]"
        monitor += (
            (HERE / "udp.svh").read_text().replace("@F", f).replace("@LEN", length)
        )
    for h, y, sink in PAIRS:
        monitor += (
            (HERE / "link.svh")
            .read_text()
            .replace("@H", h)
            .replace("@Y", y)
            .replace("@S", sink)
        )
    checks = re.findall(r"^wire (ok_\w+) =", monitor, re.MULTILINE)
    if len(set(checks)) != 109 or len(checks) != 109:
        raise ValueError("unexpected invariant list")
    monitor += "assign invariant = &{" + ", ".join(checks) + "};\n"
    return "\n".join(
        ["`undef FORMAL", *defs, header, *internal, *body, monitor, "endmodule\n"]
    )
