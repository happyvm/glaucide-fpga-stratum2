#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the actual generated selection without importing the golden model."""
import argparse
import collections
import csv
import io
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ARCHIVE = HERE.parents[1] / "selection-qualification-20261230"
sys.path.insert(0, str(ARCHIVE))
import correlated as original  # noqa: E402

IDS = original.PEER_IDS
NOW = original.NOW
LINE = original.line
TIED = original.DISTANCE


def correlated(stream):
    """Reuse the original inputs. Only the mutual-reference oracle changes."""
    results = original.generate(stream)
    loops = io.StringIO()
    mutual = original.loops(loops)
    for line in loops.getvalue().splitlines(keepends=True):
        stream.write(LINE("sel", [0] * 13) if line.startswith("sel ") else line)
    for row in mutual.values():
        row["no_selection"] = row.pop("biased")
    results.update(mutual)
    return results


def chains(stream):
    """Exhaust role and input orders. All candidates tie except one primary."""
    results = collections.defaultdict(collections.Counter)
    orders = list(itertools.permutations(range(4)))
    losses = [dict(valid=0), dict(reach=0), dict(leap=3),
              dict(stratum=0), dict(stratum=16)]
    for index, (size, slots, order) in enumerate(itertools.product((1, 2, 3, 4), orders, orders)):
        master = slots[0]
        # Close a cycle on the first 'size' roles. Each remaining role
        # follows its predecessor, hence the same unresolved chain.
        refs = {slot: IDS[slots[(i+1) % size if i < size else i-1]]
                for i, slot in enumerate(slots)}
        label = "".join(map(str, slots)) + "_" + "".join(map(str, order))
        stream.write(f"scenario chain_{size}_{label} 4\n")
        row = results[4, 4, f"cycle_{size}", 0]
        row["cases"] += 1
        row["zero"] += 1

        def update(slot, *, valid=1, reach=255, stratum=2, leap=0, winning_stratum=0):
            row["events"] += 1
            stream.write(LINE("stat", [NOW, slot, valid, 0, 0, 0, 1, reach,
                                       stratum, leap, refs[slot], 0, 0, NOW]))
            # Equal offsets and positive jitter preserve all ties. Only the
            # root can win here, either as a primary or as the incumbent.
            expected = [0] * 13 if not winning_stratum else [
                1, master, 0, 1, TIED, winning_stratum, 0, refs[master], 0, 0, 0, 0, NOW]
            stream.write(LINE("sel", expected))

        for peer in order:
            update(peer)
        # Old descendants were purged. The primary alone cannot win at
        # startup. Restore each role only after its new parent is present.
        children = slots[1:size][::-1] + slots[size:]
        update(master, stratum=1)
        for number, child in enumerate(children, start=2):
            update(child, winning_stratum=1 if number >= 3 else 0)
        # Re-close the loop, including its transitive followers. Even the
        # absence of an incumbent must not reinstate these clocks.
        update(master)
        update(master)
        refs[master] = 0  # external, not one of the four configured identities
        # After the first election, a sole survivor is sufficient. Later
        # ties retain the current peer, even if it is not the lowest index.
        for peer in (master,) + children:
            update(peer, winning_stratum=2)
        update(master, **losses[index % len(losses)])
        update(master, winning_stratum=2)
    return results


def replay(work, generate, expected):
    target = work / original.VECTORS
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w") as stream:
        summary = generate(stream)
    total = sum(summary.values(), collections.Counter())
    if (total["cases"], total["events"]) != expected:
        raise RuntimeError(f"unexpected {generate.__name__} vector count: {total}")
    run = subprocess.run(["vvp", "sim"], cwd=work, text=True, stdout=subprocess.PIPE,
                         timeout=180, preexec_fn=original.limit)
    message = "PASS selection: %d scenarios, %d events" % expected
    if run.returncode or message not in run.stdout.splitlines():
        raise SystemExit(run.stdout or f"vvp returned {run.returncode}")
    print(generate.__name__, message, file=sys.stderr)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("top", type=Path, help="generated BoardFrance split-clock arty_top.v")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(["iverilog", "-g2012", "-s", "selection_tb", "-o", "sim",
                        args.top.resolve(), ROOT / "rtl/hdl/tests/selection_tb.sv"],
                       cwd=work, check=True, timeout=15, preexec_fn=original.limit)
        summary = replay(Path(work), correlated, (492, 2088))
        summary.update(replay(Path(work), chains, (2304, 36864)))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ["cases", "events", "zero", "no_selection", "biased"]
    writer.writerow(["slots", "correlated_slots", "reference_ids", "bias_seconds", *fields])
    for key, row in sorted(summary.items()):
        writer.writerow([*key, *(row[field] for field in fields)])


if __name__ == "__main__":
    main()
