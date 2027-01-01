#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the generated IPv4 receiver, its mask wiring and two negative controls."""

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(text, name):
    (body,) = re.findall(rf"^module {name}\(.*?^endmodule$", text, re.M | re.S)
    return body


def wiring(path, rx):
    """Match both generated logic blocks and the split-clock connections."""
    text = path.read_text()
    top = module(text, "arty_top_core")
    cfg = module(text, "arty_top_core_cfg")
    front = module(text, "arty_top_core_ipv4_rx")

    def pins(body, unit, instance, ip_port, ip_signal):
        (block,) = re.findall(
            rf"^  {unit} {instance}\(.*?^  \);$", body, re.M | re.S
        )
        for pin, signal in [
            (ip_port, ip_signal),
            ("netmask", "netmask"),
            ("clk_net", "clk_net"),
            ("rst_net", "rst_net"),
        ]:
            assert block.count(f".{pin}({signal})") == 1, (path, instance, pin)

    pins(top, "arty_top_core_cfg", "cfg", "local_ip4", "local_ip4")
    pins(top, "arty_top_core_client", "client", "local_ip4", "local_ip4")
    pins(top, "arty_top_core_ipv4_rx", "ipv4_rx", "ip", "local_ip4")
    pins(front, "arty_top_core_ipv4_rx_core", "core", "ip", "ip")
    assert f"assign netmask = 32'b{0xFFFFFF00:032b};" in cfg
    for part in ("prefix", "core"):
        name = "arty_top_core_ipv4_rx_" + part
        unit = "ipv4_rx_datagrams_" + part
        body = module(text, name)
        # Extra reset input on the split clock top is unused in both blocks.
        assert len(re.findall(r"\brst\b", body)) == 1
        body = body.replace(name, unit).replace(
            "  input rst_net,\n  input clk_net,\n  input rst,",
            "  input clk,\n  input rst,",
        )
        body = body.replace("clk_net", "clk").replace("rst_net", "rst")
        assert body == module(rx, unit), (path, part)


def run(directory, text, task, expected="PASS"):
    directory.mkdir()
    for filename in ("admission.sv", "admission.sby"):
        shutil.copyfile(HERE / filename, directory / filename)
    (directory / "ipv4_rx.v").write_text(text)
    with (directory / "sby.log").open("w") as log:
        proc = subprocess.run(
            ["sby", "admission.sby", task],
            cwd=directory,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=180,
        )
    work = directory / ("admission_" + task)
    assert proc.returncode == (0 if expected == "PASS" else 2), directory
    assert (work / "status").read_text().split()[0] == expected, directory
    summary = (work / expected).read_text()
    if expected == "FAIL":
        assert re.search(r"failed assertion .* at admission\.sv:", summary)
        assert (work / "engine_0/trace.vcd").stat().st_size > 0
    if task == "cover":
        lines = re.findall(r"reached cover statement .* at admission\.sv:(\d+)", summary)
        assert len(set(lines)) == 12, directory


def main(gen, tops, work):
    work.mkdir(parents=True, exist_ok=True)
    rx = subprocess.check_output([gen, "ipv4_rx"], text=True)
    print("ipv4_rx.v sha256", hashlib.sha256(rx.encode()).hexdigest())
    for name in ("rtl", "synth/rtl", "plain"):
        wiring(tops / name / "arty_top.v", rx)
        print(name, "mask=/24 cfg -> client + ipv4_rx, prefix + core match PASS")
    run(work / "bmc", rx, "bmc")
    print("ipv4_rx BMC depth=22 PASS")
    run(work / "cover", rx, "cover")
    print("ipv4_rx COVER 12/12 PASS")
    for name, old, new in [
        ("ttl", "assign src4 =", "assign src4 = (hop != 0) &"),
        ("mask", "(~directed)", "1'b1"),
    ]:
        assert rx.count(old) == 1
        run(work / name, rx.replace(old, new), "bmc", "FAIL")
        print(name, "negative control FAIL as expected, assertion failure and VCD present")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
