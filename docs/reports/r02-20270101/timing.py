#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Match the R02 capture points and the seven reviewed synchronizer pairs."""

import csv
import re
import runpy
import sys
from pathlib import Path

from diagnostics import check_outputs

HERE = Path(__file__).resolve().parent


def check(work):
    base = work / "floor39"
    reports = HERE / "floor39"
    verify = runpy.run_path(str(HERE.parent / "qualification-20261231/timing.py"))
    verify["main"](
        base / "route",
        base / "paths",
        base / "gray",
        reference=reports / "gray.tsv",
        sync_reference=reports / "sync.tsv",
        r02=True,
    )
    drc = (base / "final/electrical.rpt").read_text()
    for before, after in [
        ("642 net(s)", "641 net(s)"),
        ("errors4/notice", "client/notice"),
        ("last_kind[15:0]", "last_kind[14:0]"),
    ]:
        assert before in drc
        try:
            check_outputs(drc.replace(before, after))
        except ValueError:
            continue
        raise AssertionError(before)
    assert (base / "signoff.txt").read_text().endswith("PASS\n")
    assert set(
        re.findall(
            r"Total control sets\s*\|\s*(\d+)", (base / "controls.rpt").read_text()
        )
    ) == {"841"}
    for rel in [
        "resets/resets.csv",
        "released/release.csv",
        "notice.csv",
        "floor39/metrics.csv",
        "floor39/signoff.txt",
    ]:
        assert (work / rel).read_bytes() == (reports / Path(rel).name).read_bytes(), rel
    with (work / "notice.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {
        "notice": 1,
        "error_count": 16,
        "last_kind": 16,
        "last_remote": 128,
        "last_local": 128,
        "last_ports": 32,
        "last_info": 32,
    }
    assert len(rows) == 14 and {
        (r["family"], r["register"]): int(r["flops"]) for r in rows
    } == {(f, k): n for f in ("4", "6") for k, n in expected.items()}
    with (work / "resets/resets.csv").open() as stream:
        resets = list(csv.DictReader(stream))
    assert {r["domain"] for r in resets} == {"root", "sys", "net", "sync"}
    assert all(float(r[c]) > 0 for r in resets for c in ("setup_ns", "hold_ns"))
    with (work / "released/release.csv").open() as stream:
        (release,) = csv.DictReader(stream)
    assert (
        release["rows"],
        release["prohibited_before"],
        release["prohibited_after"],
    ) == ("39", "3198", "0")
    with (base / "metrics.csv").open() as stream:
        metrics = {r[0]: r[1] for r in csv.reader(stream)}
    assert int(release["occupied"]) <= 12680 and release["occupied"] == metrics["Slice"]
    assert all(
        float(release[k + "_ns"]) == float(metrics[k]) > 0 for k in ("setup", "hold")
    )
    print(
        "PASS 841 control sets, 706 diagnostic FF, 3 RTSTAT-10 controls, release, resets"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check(Path(sys.argv[1]))
