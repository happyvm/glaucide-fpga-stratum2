#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Observe the four plain NTP rewind deltas, one Icarus simulation at a time."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(HERE.parents[1] / "clock-step-20261230")]
import step_mii as bench


def observe(log, version, vote, ticks, old):
    events, replies = bench.decode(log, version, False)
    assert len(replies) == 1 and replies[0].orig_ts == bench.FIRST + 1
    assert (replies[0].li, replies[0].stratum) == (3, 16)
    assert len(events["rx_sfd"]) == 2 and len(events["commit_ntp"]) == 1
    assert events["commit_ntp"][0] > events["rx_sfd"][1] and not events["save"]
    epoch, = events["epoch"]
    abort, = events["abort"]
    rewind, = events["rewind"]
    path = 1 if version == 4 else 2
    probes = defaultdict(list)
    for line in log.splitlines():
        if line.startswith("D "):
            _, t, name, value = line.split()
            if epoch <= int(t) <= rewind:
                probes[name].append((int(t), int(value)))

    def hits(name, channel):
        return [t for t, value in probes[name] if value == channel]

    slot = 2 if old else 0
    poll = hits("fire", slot)[0]
    lookup = hits("lookup", slot)[0]
    resolve = hits("resolve", slot)[0]
    assert probes["resolve"][0][1] == slot and poll < lookup < resolve
    arp_in = hits("arp_in", 0)[0]
    header = hits("arp_header", 0)[0]
    assert resolve < arp_in < header
    arp = hits("grant", 0)[0]
    request = hits("pending", path)[0]
    grant, = hits("grant", path)
    last, = hits("bad_last", path)
    fcs_abort, = hits("fcs_abort", 0)
    assert probes["rollback"] == [(rewind, 22 if version == 4 else 27)]
    assert last + 80 == fcs_abort == rewind - 60
    words = len(hits("word", path))
    blocked = len(hits("blocked", path))
    assert not hits("empty", path) and words == (19 if version == 4 else 24)
    assert last - grant == 20 * (words + blocked)
    prefix = next(t for t, _ in probes["prefix"] if t > grant)
    assert header < arp
    if old:
        assert not probes["rebase"] and arp < request < grant
        assert hits("last", 0)[0] + 20 == grant
        assert [v for _, v in probes["short"]] == [42]
        assert [v for _, v in probes["pad"]] == [44, 48, 52, 56]
        assert [v for _, v in probes["fcs"]] == [60]
        assert prefix - grant == 40 and len(probes["p_full"]) == 4 and blocked == 8
    else:
        assert [v for _, v in probes["rebase"]] == [1, 2, 3, 0]
        assert probes["rebase"][-1][0] < poll
        assert request == grant < header and arp == last + 20
        assert not probes["pad"] and not probes["fcs"]
        assert prefix - grant == 20 and not probes["p_full"] and blocked == 3
    return dict(ip=version, vote=vote, ticks=ticks, version="four-step" if old else "upstream-step",
                epoch=epoch, t3=events["t3"][0], abort=abort, rebased=len(probes["rebase"]),
                slot=slot, poll=poll, lookup=lookup, resolve=resolve, arp_input=arp_in,
                arp_header=header, arp_grant=arp, ip_pending=request, ip_grant=grant,
                prefix=prefix, ip_words=words, blocked_cycles=blocked,
                prefix_full_cycles=len(probes["p_full"]), bad_last=last,
                fcs_abort=fcs_abort, rewind=rewind, next_commit=events["commit_ntp"][0])


def run(root, generator, old):
    keys = root / "public.keys"
    keys.write_text(f"1 AES128 HEX:{bench.KEYS[1]}\n")
    subprocess.run([generator.resolve(), root, "--with-client", "--native32", "--split-clocks",
                    "--fr-upstream", f"--cmac-server-keys={keys}"], check=True, stdout=sys.stderr)
    subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", "-s", "arty_channels_tb",
                    "-s", "observe", "-s", "path_events", "-s", "diag", "-o", "sim",
                    "arty_top.v", bench.TB, bench.LEAP, bench.HERE / "step_mii.sv",
                    HERE / "observe.sv"], cwd=root, check=True)
    for version, ticks in ((4, 5974), (6, 6134)):
        bench.stimulus(root / "mii.hex", version, False)
        for vote in (1, 2):
            log = subprocess.check_output(["vvp", "sim", f"+li={vote}", f"+ticks={ticks}"],
                                          cwd=root, text=True, timeout=120)
            yield observe(log, version, vote, ticks, old)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions must be enabled")
    versions = []
    for generator, old in ((args.before, True), (args.after, False)):
        with tempfile.TemporaryDirectory() as work:
            versions.append(list(run(Path(work), generator, old)))
    writer = csv.DictWriter(sys.stdout, fieldnames=versions[0][0], lineterminator="\n")
    writer.writeheader()
    for before, after in zip(*versions):
        for name in ("ip", "vote", "ticks", "epoch", "t3", "abort", "ip_pending", "next_commit"):
            assert before[name] == after[name], name
        saved = before["ip_grant"] - after["ip_grant"]
        assert saved == (200 if before["ip"] == 4 else 180)
        assert before["rewind"] - after["rewind"] == saved + 100
        writer.writerows((before, after))


if __name__ == "__main__":
    main()
