#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Rebuild P01 from Rust and Git. No elaboration, simulation or solver."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/formal"))
import contracts

MIGRATION = "b9d9c52"
SFD = "73712ac"
GENERATOR = "rtl/src/bin/formal_gen.rs"

# Static review of wrappers, aliases and subunits. A selector is an entry
# point, not evidence that a const-generic branch survived elaboration.
TARGETS = {
    "ArpWord32With": "arp", "DisciplinedClockOf": "disciplined_clock",
    "ClockFilter": "clock_filter", "Config": "cfg", "FrameCrc": "frame_crc",
    "CrcEquiv": "crc_equiv", "CrcWordEquiv32": "crc_word32",
    "Csum32": "csum csum32 udp4_rx udp6_rx udp_rx32", "FoldedSumEquiv": "csum16_equiv",
    "Entropy": "entropy", "EthClass32": "eth_rx", "EthPrepend32": "eth_tx",
    "FrameBound32": "eth_tx", "FcsAppend32": "eth_tx", "FcsCheck32": "fcs_check",
    "Digit": "formal_smoke", "Icmp6Unreachable32": "", "IcmpEcho32": "icmp_echo",
    "Icmpv6Word32With": "icmpv6", "IpArb432": "ip_arb4", "IpArb632": "ip_arb6",
    "IpClass32": "ipv4_rx ipv6_rx", "Ipv4HdrEquiv": "ipv4_hdr_equiv",
    "Ipv4Tx32": "ipv4_tx", "Ipv6Tx32": "ipv6_tx", "MiiRxG": "mii_rx",
    "MiiTxG": "mii_tx", "RxEgress32": "rx_egress", "NbrCacheWith": "nbr_cache",
    "NtpClient32Of": "ntp_client", "NtpDemux32": "ntp_demux",
    "NtpReplyRoute32": "ntp_reply_route", "NtpServer32Of": "ntp_server",
    "PhyInit": "phy_init", "PrefixStrip32": "eth_rx ipv4_rx ipv6_rx",
    "RootDistanceEquiv": "root_distance_equiv", "RxIngress": "rx_ingress",
    "Selection": "selection", "ServoOf": "servo", "LeapApply": "",
    "ServoThresholdEquiv": "servo_thresholds", "CommandReceiver": "",
    "CommandSend": "", "FastCommandSend": "", "TimeSend": "", "EventCross": "",
    "Pack32": "pack32", "Unpack32": "", "SyncStateOf": "sync_state",
    "TxSchedule": "", "TxArb32": "tx_arb", "TxWords32G": "tx_path", "Udp4Tx32": "udp4_tx",
    "Udp6Tx32": "udp6_tx", "MetaArb32": "meta_arb", "UdpArb432": "udp_arb4",
    "UdpArb632": "udp_arb6", "UdpRx32Core": "udp4_rx udp6_rx udp_rx32",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def stock():
    """Track complete source changes separately from changes in property text."""
    dirs = ["rtl/src", "rtl/hdl", "tools/formal"]
    paths = set(git("ls-files", "-co", "--exclude-standard", "--", *dirs).decode().splitlines())
    for ref in (MIGRATION, SFD):
        paths.update(git("ls-tree", "-r", "--name-only", ref, "--", *dirs).decode().splitlines())
    paths = sorted(p for p in paths if "/tests/" not in p and
                   Path(p).suffix in {".rs", ".v", ".vh", ".sv", ".sh", ".py", ".txt"})
    changes = []
    for span in ([MIGRATION, SFD], [SFD]):
        changes.append(set(git("diff", "--name-only", *span, "--", *dirs).decode().splitlines()))
    changes[1].update(git("ls-files", "-o", "--exclude-standard", "--", *dirs).decode().splitlines())
    return paths, changes


def scan(path, ref=None):
    if ref:
        if not git("ls-tree", ref, "--", path):
            return []
        source = git("show", f"{ref}:{path}").decode()
    else:
        source = (ROOT / path).read_text() if (ROOT / path).is_file() else ""
    return contracts.scan_source(path, source)


def key(s):
    return s.unit, s.kind, s.condition, s.message


def location(s):
    return f"{s.file}:{s.line}"


def build():
    paths, (historical, local) = stock()
    sources, statements, delta = [], [], []
    for path in paths:
        f = ROOT / path
        now = scan(path) if path.endswith(".rs") else []
        statements.extend(now)
        previous = now
        for ref, changed, span in [(SFD, local, "73712ac..local"),
                                   (MIGRATION, historical, "b9d9c52..73712ac")]:
            if path not in changed or not path.endswith(".rs"):
                continue
            old = scan(path, ref)
            for sign, a, b in [("-", old, previous), ("+", previous, old)]:
                unmatched = Counter(map(key, b))
                for s in a:
                    if unmatched[key(s)]:
                        unmatched[key(s)] -= 1
                    else:
                        delta.append([span, sign, location(s), s.unit, s.kind, s.message, s.condition])
            previous = old
        kinds = Counter(s.kind for s in now)
        sources.append([path, int(path in historical), int(path in local),
                        kinds["check"], kinds["assume"], kinds["cover"],
                        sha256(f.read_bytes()).hexdigest() if f.exists() else "deleted"])
    selector = {}
    for line, text in enumerate((ROOT / GENERATOR).read_text().splitlines(), 1):
        m = re.search(r'Some\("(\w+)"\)\s*=>', text)
        if m:
            selector[m[1]] = line
    if set(TARGETS) != {s.unit for s in statements} or set(selector) != set(" ".join(TARGETS.values()).split()):
        raise SystemExit("Review TARGETS after changes to Rust units or formal_gen")
    allow = contracts.load_allowlist(contracts.ALLOW_FILE)
    report = contracts.analyze(contracts.collect_sources(str(ROOT)), allow)
    if report.errors:
        raise SystemExit("\n".join(report.errors))
    units = defaultdict(set)
    checks = defaultdict(list)
    for s in statements:
        if s.kind == "check":
            checks[s.message].append(s)
        for name in TARGETS[s.unit].split():
            units[name].add(s.file)
    properties = []
    for s in statements:
        other = same = environment = ""
        if s.kind == "assume":
            other = " ".join(location(c) for c in checks[s.message] if c.unit_id != s.unit_id)
            same = " ".join(location(c) for c in checks[s.message] if c.unit_id == s.unit_id)
            environment = allow.get(s.message, "")
            if not other and not environment:
                raise SystemExit(f"Unmatched assumption at {location(s)}")
        properties.append([location(s), s.unit, TARGETS[s.unit], s.kind, s.message,
                           s.condition, other, same, environment])
    with (HERE.parent / "word-formal-migration/proofs.csv").open() as f:
        proofs = {p["unit"]: p for p in csv.DictReader(f)}
    if set(proofs) - set(selector):
        raise SystemExit("Missing historical selectors")
    targets = []
    for name in sorted(selector):
        p = proofs.get(name, {})
        files = units[name]
        if name in {"ipv4_rx", "ipv6_rx", "udp4_rx"}:
            files.add("rtl/src/rx_layers32.rs")
        if name == "cfg":
            files.add("rtl/src/config.rs")
        targets.append([name, f"{GENERATOR}:{selector[name]}", " ".join(sorted(files)),
                        " ".join(sorted(files & historical)), " ".join(sorted(files & local)),
                        *[p.get(k, "") for k in ("mode", "depth", "solver", "result")]])
    print(len(statements), "statements", Counter(s.kind for s in statements),
          "in", len(TARGETS), "units,", len(selector), "selectors")
    print(len(report.guaranteed), "external matches,", len(report.allowed),
          "environment assumptions,", len(report.warnings), "warnings")
    yield "properties", "source unit selectors kind message tokens external_checks self_checks environment", properties
    yield "targets", "selector entry sources changed_to_73712ac changed_locally mode_b9d9c52 depth solver result_b9d9c52", targets
    yield "sources", "path changed_to_73712ac changed_locally check assume cover sha256", sources
    yield "changes", "span change source unit kind message tokens", delta


def generated(path):
    data = path.read_bytes()
    modules = re.findall(rb"^module (\w+)\b(.*?^endmodule\b)", data, re.M | re.S)
    blocks = {name.decode(): sha256(b"module " + name + body).hexdigest()
              for name, body in modules}
    if not blocks or len(blocks) != len(modules) or len(blocks) != len(re.findall(rb"^endmodule\b", data, re.M)):
        raise SystemExit(f"Incomplete or ambiguous module list in {path}")
    digest = sha256(data).hexdigest()
    print(path, digest, len(blocks), "modules")
    for kind in (b"", b"_event", b"_selected", b"_chain"):
        widths = re.findall(rb"^  arty_top_txhdl_chan" + kind + rb" #\(\.W\((\d+)\)\)", data, re.M)
        print(kind.decode().lstrip("_") or "standard", len(widths), "instances",
              sorted(set(map(int, widths))))
    return blocks, modules, digest


def profile(modules, properties):
    """Match complete multisets, never emit data signals or key material."""
    catalog = defaultdict(Counter)
    paths = {}
    for location, unit, _, kind, message, *_ in properties:
        catalog[unit]["assert" if kind == "check" else kind, message] += 1
        paths[unit] = location.split(":")[0]
    # These units have identical statement labels. Resolve by the wiring in top_split32.rs.
    arbiter = {"cmerge": "MetaArb32", "uarb4": "UdpArb432", "uarb6": "UdpArb632",
               "arb4": "IpArb432", "arb6": "IpArb632"}
    for name, body in modules:
        mod = name.decode()
        text = body.decode()
        labels = Counter(re.findall(r"\b(assert|assume|cover) \([^\n]*?\); // ([^\n]*)", text))
        meta = sum(blk.count("assert (") for blk in re.findall(
            r"`ifdef CHECK_METADATA\b(.*?)`endif", text, re.S))
        counts = Counter(kind for kind, _ in labels.elements())
        if sum(counts.values()) + meta != len(re.findall(r"\b(?:assert|assume|cover) \(", text)):
            raise SystemExit(f"Unclassified statement in {mod}")
        if not labels and not meta:
            continue
        matched = [u for u, group in catalog.items() if group == labels]
        if len(matched) > 1:
            chosen = arbiter.get(mod.removeprefix("arty_top_core_"))
            matched = [u for u in matched if u == chosen]
        if labels and len(matched) != 1:
            raise SystemExit(f"Check emitted property labels against Rust for {mod}")
        unit = matched[0] if labels else ""
        source = paths.get(unit, "rtl/src/bin/top_gen/metadata.rs")
        yield [mod, unit, source, counts["assert"], counts["assume"],
               counts["cover"], meta]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare instead of writing CSV")
    parser.add_argument("--rtl", type=Path, nargs=2, metavar=("BEFORE", "AFTER"))
    options = parser.parse_args()
    outputs = list(build())
    if options.rtl:
        (before, _, old_sha), (after, modules, new_sha) = map(generated, options.rtl)
        delta = [[name, before.get(name), after.get(name)] for name in sorted(before.keys() | after.keys())
                 if before.get(name) != after.get(name)]
        outputs.append(("rtl-delta", "module before_sha256 after_sha256", delta))
        properties = next(rows for name, _, rows in outputs if name == "properties")
        rows = list(profile(modules, properties))
        print("RTL (check, assume, cover, CHECK_METADATA)", *map(sum, list(zip(*rows))[3:]))
        outputs.append(("rtl-profile", "module unit source check assume cover check_metadata", rows))
        if options.check:
            recorded = re.findall(r"`([0-9a-f]{64})`", (HERE / "README.md").read_text())
            if recorded != [old_sha, new_sha]:
                raise SystemExit("RTL hashes differ from README.md or are in the wrong order")
    drift = []
    for name, header, rows in outputs:
        path = HERE / (name + ".csv")
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([header.split(), *rows])
        data = buf.getvalue().encode()
        if options.check:
            if not path.exists() or path.read_bytes() != data:
                drift.append(path.name)
        else:
            path.write_bytes(data)
        print(path.name, len(rows), "rows")
    if drift:
        raise SystemExit("Inventory changed: " + ", ".join(drift))


if __name__ == "__main__":
    main()
