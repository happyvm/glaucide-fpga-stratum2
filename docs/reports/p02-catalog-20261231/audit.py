#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Freeze or verify P02 evidence. Never publish generated RTL, logs or traces."""

import argparse
import csv
import hashlib
import io
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE.parent
ROOT = R.parents[1]
QUAL = R / "slices-20261231/tx-depth/density/qualification"
CACHE = R / "p02-cache-20261231"
sys.dont_write_bytecode = True
sys.path[:0] = [str(CACHE), str(QUAL), str(R / "proof-inventory-20261230")]
import control
import inventory
import prove as cache_proof
import units
from focused import extract

GROUPS = {
    "RX": "RxIngress RxEgress32 MiiRxG EthClass32 FcsCheck32 PrefixStrip32 IpClass32 UdpRx32Core NtpDemux32 Csum32 FoldedSumEquiv",
    "SRV": "NtpServer32Of Entropy",
    "CLI": "NtpClient32Of Config",
    "SRC": "ClockFilter Selection RootDistanceEquiv",
    "TIME": "DisciplinedClockOf LeapApply ServoOf ServoThresholdEquiv SyncStateOf",
    "TX": "NtpReplyRoute32 TxArb32 TxSchedule TxWords32G MiiTxG EthPrepend32 FrameBound32 FcsAppend32 FrameCrc CrcEquiv CrcWordEquiv32 Ipv4HdrEquiv IpArb432 IpArb632 Ipv4Tx32 Ipv6Tx32 Udp4Tx32 Udp6Tx32 MetaArb32 UdpArb432 UdpArb632 Pack32 Unpack32",
    "P03": "CommandReceiver CommandSend FastCommandSend TimeSend EventCross",
    "R02": "ArpWord32With Icmp6Unreachable32 IcmpEcho32 Icmpv6Word32With NbrCacheWith",
    "OTHER": "PhyInit Digit",
}
ROUTE = {unit: g for g, items in GROUPS.items() for unit in items.split()}
TX = {
    "top": "route prove PASS 94 assertions",
    "length": "joined PASS base and induction, 109 checks",
    "mac": "ring induction PASS",
    "retire": "retire PASS",
    "wire": "sticky tail assertions 102",
}
LOGS = {
    "decision": ("PASS decision and quota update", 7),
    "generation": ("sync_engine_state PASS", 5),
    "commands": ("PASS step magnitude > 549755814 ticks", 2),
    "panic": ("response PASS", 5),
    "alarm": ("reference PASS", 4),
    "math": ("PASS: server arithmetic equivalence", 0),
    "bucket": ("prove PASS", 4),
    "witness": ("PASS server witnesses 111111", 0),
    "ageing": ("SAT proof finished - no model found: SUCCESS!", 0),
    "restart": ("PASS: reset, generation", 0),
}
# Path, proof method, expected active assertion count or reached covers.
SBY = {
    "bucket/prove/run": ("induction", 8),
    "bucket/cover/run": ("cover", 4),
    "tagged/servo": ("induction", 48),
    "notice/prove": ("pdr", 8),
    "notice/cover": ("cover", 1),
    "focused/state/test": ("induction", 30),
    "focused/servo_cover/test": ("cover", 5),
    "focused/state_cover/test": ("cover", 5),
    "measure/stages_prove": ("induction", 7),
    "measure/stages_cover": ("cover", 6),
    "client/job": ("pdr", 17),
    "client_cover/job": ("cover", 5),
    "server/job": ("pdr", 16),
    "header/test": ("induction", 9),
    "cache/match/test": ("induction", 1),
    "cache/ways/test": ("induction", 25),
    "cache/words/test": ("induction", 9),
    "cache/dates/test": ("induction", 9),
    "threshold/test": ("cover", 7),
    "selection/job": ("cover", 2),
    "filter/job": ("bmc545", 1),
    "clock/prove/test": ("induction", 15),
    "clock/cover/test": ("cover", 2),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(header, rows):
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(rows)
    return f.getvalue()


def normalized(text):
    text = re.sub(
        r"^  output \[\d+:0\] debug_(?:xleave|client_rejects),\n",
        "",
        text,
        flags=re.MULTILINE,
    )
    return re.sub(
        r"^  assign debug_(?:xleave|client_rejects) = .*?;\n",
        "",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )


def equivalent(work, compact, sfd):
    for name in [
        "client",
        "server",
        "sync_engine_selection",
        "sync_engine_filter",
        "sync_engine_servo",
        "sync_engine_state",
        "clock",
    ]:
        body = extract(sfd, name)[1]
        require(normalized(body) == normalized(extract(compact, name)[1]), name)
    for name, sel in [("selection", "selection"), ("filter", "clock_filter")]:
        body = extract(sfd, "sync_engine_" + name)[1].split("(\n", 1)[1]
        actual = (
            body.replace("  input rst_sync,\n  input clk_sync,\n", "  input clk,\n")
            .replace("clk_sync", "clk")
            .replace("rst_sync", "rst")
            .removesuffix("endmodule")
            .strip()
        )
        design = (work / "induction" / sel / (sel + ".v")).read_text()
        expected = (
            design.split("module " + sel + "(")[1]
            .split("// SPDX-License-Identifier")[0]
            .strip()
        )
        require(actual == expected, sel)
    require(
        "assign selection_tie6 = 3'b100;" in sfd
        and re.search(r"assign selection_tie7 = 128'b[01]{128};", sfd)
        and ".n_en(selection_tie6)" in sfd
        and ".peer_ids(selection_tie7)" in sfd,
        "static selection",
    )
    require(
        "-DFORMAL_STATIC_PEER_IDS"
        in (work / "induction/selection/selection.sby").read_text(),
        "missing assumption",
    )


def archive(work):
    rows = units.inventory(work)
    headers = "selector batch mode depth status cover_pass_depth"
    require(
        table(headers, [(name, *rows[name]) for name in sorted(rows)])
        == (QUAL / "units.csv").read_text(),
        "unit verdicts differ",
    )
    labels = {}
    models = []
    for name, (batch, _, _, _, _) in rows.items():
        if name == "crc_word32":
            continue
        base = {
            "induction": "induction",
            "transport": "transport/prove",
            "extra": "extra-units",
            "server": "server/proof",
        }[batch]
        src = work / base / name / (name + ".v")
        require(digest(src) == digest(src.parent / name / "src" / src.name), name)
        models.append((name, digest(src), digest(src.parent / name / "config.sby")))
        labels[name] = set(
            re.findall(
                r"\b(assert|assume|cover) \([^\n]*?\); // ([^\n]*)", src.read_text()
            )
        )
    return labels, models


def source_index(work, sfd):
    _, _, props = next(inventory.build())
    require(set(ROUTE) == inventory.TARGETS.keys(), "review unit routing")
    labels, models = archive(work)
    profiles = []
    for path in (work / "profiles/rtl/arty_top.v", sfd):
        _, mods, _ = inventory.generated(path)
        profiles.append(list(inventory.profile(mods, props)))
    require(profiles[0] == profiles[1], "profile declarations")
    equivalent(work, (work / "profiles/rtl/arty_top.v").read_text(), sfd.read_text())
    instances = defaultdict(list)
    for mod, unit, *_ in profiles[0]:
        instances[unit].append(mod)
    rows = []
    for loc, unit, selectors, kind, msg, cond, *_ in props:
        key = ("assert" if kind == "check" else kind, msg)
        found = " ".join(s for s in selectors.split() if key in labels.get(s, set()))
        scope = ""
        if unit == "NtpServer32Of" and kind == "check":
            scope = {
                cache_proof.MATCH: "cache match induction",
                cache_proof.WORDS: "cache words induction",
                cache_proof.DATES: "cache dates induction",
            }.get(msg, "control PDR")
            if msg in {control.DEFERRED[0], control.DEFERRED[3]}:
                scope = "header induction"
        elif unit == "NtpClient32Of" and kind == "check":
            scope = "configured PDR"
        rows.append(
            (
                loc,
                unit,
                ROUTE[unit],
                kind,
                msg,
                hashlib.sha256(cond.encode()).hexdigest(),
                selectors,
                found,
                len(instances[unit]),
                scope,
            )
        )
    require(
        Counter(row[-1] for row in rows if row[-1])
        == {
            "control PDR": 16,
            "cache match induction": 1,
            "cache words induction": 1,
            "cache dates induction": 1,
            "header induction": 2,
            "configured PDR": 17,
        },
        "profile scope",
    )
    return {
        "units_sha256.csv": table("selector model config", sorted(models)),
        "declarations.csv": table(
            "source unit group kind label condition_sha256 selectors matching_labels instances direct_scope",
            rows,
        ),
        "modules.csv": table(
            "module unit source assertions assumptions covers metadata", profiles[0]
        ),
    }


def cache_evidence(work, source):
    """Check models against today's input and the actual assertion failure lines."""
    for name, label in (
        ("match", cache_proof.MATCH),
        ("ways", cache_proof.MATCH),
        ("words", cache_proof.WORDS),
        ("dates", cache_proof.DATES),
    ):
        folder = work / "cache" / name / "test"
        _, model = cache_proof.server(source, {label})
        if name != "match":
            model = cache_proof.monitor(model, name)
        require(
            (folder / "src/store.sv").read_text() == model, "stale cache model " + name
        )
        design = (folder / "model/design_prep.il").read_text()
        require(
            design.count("cell $assume ") == int(name == "dates"), "hypotheses " + name
        )
    bench = work / "cache_bench"
    original = extract(source, "server")[1]
    require((bench / "server.sv").read_text() == original, "cache stimulus source")
    log = (bench / "server.log").read_text()
    require("ERROR:" not in log and "FATAL:" not in log, "cache stimulus")
    data = []
    for line in log.splitlines():
        if line.startswith("PASS "):
            group, hits, misses, moves, evictions, normal, rate = map(
                int, line.split()[1:]
            )
            require(
                group == len(data)
                and hits == 3
                and misses == 2
                and moves >= 6
                and evictions >= 2
                and normal + rate == 15
                and rate > 0,
                "cache witnesses",
            )
            data.append(
                (
                    4 if group < 2 else 6,
                    "signed" if group % 2 else "plain",
                    hits,
                    misses,
                    moves,
                    evictions,
                    normal,
                    rate,
                )
            )
    require(len(data) == 4, "incomplete cache witnesses")
    for case, label in (
        ("main", cache_proof.MATCH),
        ("secondary", cache_proof.MATCH),
        ("promotion", cache_proof.DATES),
        ("shift", cache_proof.WORDS),
        ("freeze", cache_proof.WORDS),
        ("rollover", cache_proof.DATES),
    ):
        (line,) = [
            n
            for n, s in enumerate(original.splitlines(), 1)
            if s.endswith("// " + label)
        ]
        require(
            f"ERROR: {case}.sv:{line}:" in (bench / (case + ".log")).read_text(), case
        )
    return table(
        "family profile hits explicit_misses promotions evictions ordinary_or_interleaved rate",
        data,
    )


def check_run(work):
    result = []
    rx = (work / "rx.log").read_text()
    require(
        all(
            x in rx
            for x in [
                "induction PASS",
                "rx cover PASS",
                "word prove PASS",
                "word cover PASS",
            ]
        )
        and rx.count("reached cover statement") == 4
        and rx.count("bmc FAIL") == 3,
        "rx",
    )
    result.append(("rx", "induction + cover", "PASS", "28+4", 3))
    control_log = (work / "no_withdraw/job/logfile.txt").read_text()
    require(
        "DONE (FAIL, rc=2)" in control_log and "asserted in frame 543" in control_log,
        "missing negative control",
    )
    result.append(("no_withdraw", "mutation", "expected FAIL", 1, 1))
    for job, (marker, n) in LOGS.items():
        log = (work / (job + ".log")).read_text()
        require(marker in log and log.count("rejected") == n, job)
        if job == "math":
            require("PASS: filter arithmetic equivalence" in log, job)
        if job == "ageing":
            require(log.count(marker) == 2, job)
        if job == "generation":
            require(log.count(" PASS") == 5, job)
        result.append(
            (
                job,
                "simulation"
                if job == "witness"
                else "SAT"
                if job != "bucket"
                else "mutations",
                "PASS",
                "",
                n,
            )
        )
    for job, (mode, n) in SBY.items():
        folder = work / job
        verdict = (folder / "PASS").read_text()
        log = (folder / "logfile.txt").read_text()
        require(
            "DONE (PASS, rc=0)" in log
            and (folder / "status").read_text().split()[0] == "PASS",
            job,
        )
        if mode == "bmc545":
            require("No output asserted in 545 frames" in log, job)
            observed = 1
        elif mode == "cover":
            observed = verdict.count("reached cover statement")
        elif mode == "induction":
            require("successful proof by k-induction" in verdict, job)
            (xml,) = folder.glob("*.xml")
            observed = len(ET.parse(xml).findall('.//testcase[@type="ASSERT"]'))
        else:
            require("(abc pdr) returned PASS" in verdict, job)
            counts = re.findall(
                r"^\s*(\d+)\s+\$assert$",
                (folder / "model/design_aiger.log").read_text(),
                re.MULTILINE,
            )
            observed = int(counts[-1])
        require(n is None or n == observed, (job, observed))
        result.append((job, mode, "PASS", observed, ""))
    result.append(("cache_bench", "simulation", "PASS", 60, 6))
    return table("job method verdict checks_or_witnesses rejected_controls", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qualification", type=Path)
    parser.add_argument("sfd", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("--freeze", action="store_true")
    a = parser.parse_args()
    outputs = source_index(a.qualification, a.sfd)
    outputs["cache.csv"] = cache_evidence(a.replay, a.sfd.read_text())
    outputs["results.csv"] = check_run(a.replay)
    models = []
    for job in sorted([*SBY, "no_withdraw/job"]):
        folder = a.replay / job
        (src,) = (folder / "src").iterdir()
        models.append((job, digest(src), digest(folder / "config.sby")))
    outputs["models_sha256.csv"] = table("job model config", models)
    require(
        (a.replay / "witness/server.sv").read_text()
        == extract(a.sfd.read_text(), "server")[1],
        "witness profile",
    )

    evidence = [
        QUAL / "units.csv",
        QUAL / "units.py",
        R / "proof-inventory-20261230/inventory.py",
        HERE / "catalog.csv",
    ]
    for name, marker in TX.items():
        report = R / ("p02-" + name + "-20261231") / "results.txt"
        require(
            marker in report.read_text() and digest(a.sfd) in report.read_text(), name
        )
        evidence.append(report)
    for folder in (
        ROOT / "rtl/src",
        ROOT / "rtl/hdl",
        ROOT / "tools/formal",
        HERE,
        CACHE,
    ):
        evidence.extend(
            f
            for f in folder.rglob("*")
            if f.suffix in {".rs", ".v", ".vh", ".sv", ".svh", ".py", ".sh", ".txt"}
            and "tests" not in f.parts
        )
    evidence.extend(
        f
        for f in (R / "cdc-20261230/rx").iterdir()
        if f.suffix in {".sby", ".svh", ".ys", ".py"}
    )
    require(
        "PASS TX store, metadata, NTP extensions and MII"
        in (a.qualification / "store.log").read_text(),
        "store",
    )
    evidence.append(R / "store-20261231/README.md")
    evidence.extend(
        R / name
        for name in (
            "qualification-20261231/limit.py",
            "qualification-20261231/bucket.py",
            "qualification-20261231/commands.py",
            "offline-20261231/alarm.py",
            "retry-20261231/panic.py",
            "retry-20261231/panic.svh",
            "discipline-20261230/proof/tagged.sh",
            "discipline-20261230/proof/servo.vh",
            "discipline-20261230/proof/notice.py",
            "discipline-20261230/proof/notice.v",
            "tx-admission-20261230/credits/run.py",
            "tx-admission-20261230/ndp/ndp.py",
            "tx-admission-20261230/arp/arp_bench.py",
            "upstream-step-20261230/check.py",
            "store-20261231/store.py",
            "p02-top-20261231/check.py",
            "cdc-20261230/rx/README.md",
        )
    )
    with (HERE / "catalog.csv").open() as stream:
        obligations = list(csv.DictReader(stream))
    require(
        len({x["id"] for x in obligations}) == len(obligations) == 26
        and all(all(x.values()) and x["status"] == "PROUVE" for x in obligations),
        "catalog",
    )
    known = (
        set(LOGS)
        | set(SBY)
        | set(TX)
        | {
            "cache_bench",
            "rx",
            "store",
            "clock_filter",
            "selection",
            "root_distance_equiv",
        }
    )
    for x in obligations:
        require(
            x["id"].rstrip("0123456789") in GROUPS
            and not (set((x["evidence"] + " " + x["activation"]).split()) - known),
            x["id"],
        )
    rows = [
        ("compact", digest(a.qualification / "profiles/rtl/arty_top.v")),
        ("sfd", digest(a.sfd)),
    ]
    rows.extend((str(f.relative_to(ROOT)), digest(f)) for f in sorted(set(evidence)))
    outputs["inputs.csv"] = table("path sha256", rows)
    for name, data in outputs.items():
        if a.freeze:
            (HERE / name).write_text(data)
        else:
            require(data == (HERE / name).read_text(), "drift " + name)
    print("Catalogue", Counter(row["status"] for row in obligations))


if __name__ == "__main__":
    main()
