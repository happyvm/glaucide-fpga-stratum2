# SPDX-License-Identifier: Apache-2.0
"""Only accept the unconnected diagnostic outputs in the reviewed R02 build."""

import re


def check_outputs(report):
    rows = re.findall(
        r"^RTSTAT-10#.*?^Related violations: <none>$", report, re.MULTILINE | re.DOTALL
    )
    if len(rows) != 1:
        raise ValueError("RTSTAT-10 inventory")
    fields = [
        "last_info[31:0]",
        "last_kind[15:0]",
        "last_local[127:0]",
        "last_remote[127:0]",
        "notice",
    ]
    expected = [f"u_top/core/errors{n}/{key}" for n in (4, 6) for key in fields]
    expected.append("u_top/core/errors6/last_ports[31:0]")
    line = " ".join(rows[0].split())
    prefix = "RTSTAT-10#1 Warning No routable loads 642 net(s) have no routable loads. The problem bus(es) and/or net(s) are "
    if not line.startswith(prefix) or sorted(
        line[len(prefix) :].removesuffix(". Related violations: <none>").split(", ")
    ) != sorted(expected):
        raise ValueError("unreviewed dangling output")
