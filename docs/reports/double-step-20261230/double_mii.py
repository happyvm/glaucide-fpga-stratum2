# SPDX-License-Identifier: Apache-2.0
"""Exercise two clock commands between T2 capture and request metadata on MII."""
import argparse
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SINGLE = HERE.parent / "clock-step-20261230"
sys.path.insert(0, str(SINGLE))
import step_mii as base


def scenarios(ip):
    # Fast clock edges between commands. In the last case the second clock
    # tag first reaches the network on the very edge accepting the metadata.
    yield "control", 0, 0, 0
    for name, gap in [("merged", 1), ("adjacent", 1), ("spaced", 80),
                      ("at_take", 446 if ip == 4 else 608)]:
        for first, second in product((1, -1), repeat=2):
            yield name, gap, first, second


def simulate(folder, ip, signed, reference, scenario):
    mode, gap, a, b = scenario
    args = ["vvp", "../sim", "+li=0", "+ticks=5970", f"+gap={gap}",
            f"+visible={int(mode != 'merged')}", f"+back1={int(a < 0)}", f"+back2={int(b < 0)}"]
    log = subprocess.check_output(args, cwd=folder, text=True, timeout=120)
    events, replies = base.decode(log, ip, signed)
    tags = defaultdict(list)
    for line in log.splitlines():
        if line.startswith("TAG "):
            _, signal, stamp, tag = line.split()
            tags[signal].append((int(stamp), int(tag)))

    assert len(events["capture"]) == len(events["take"]) == len(events["done"]) == 2
    capture, next_capture = events["capture"]
    take, next_take = events["take"]
    assert capture < take < events["done"][0] < next_capture < next_take < events["done"][1]
    end = 1 if reference or not gap else 3
    assert tags["capture"] == [(capture, 1), (next_capture, end)]
    assert tags["meta"] == [(take, 1), (next_take, end)]
    assert tags["network"] == [(take, end), (next_take, end)]

    applied, epochs = events["applied"], events["epoch"]
    if gap:
        assert len(applied) == 2 and capture < applied[0] < applied[1] < take
        assert applied[1] - applied[0] == gap * 10
        assert events["forward"] == [t for t, step in zip(applied, (a, b)) if step > 0]
        assert events["backward"] == [t for t, step in zip(applied, (a, b)) if step < 0]
        assert tags["applied"] == [(applied[0], 0 if reference else 2), (applied[1], end)]
        assert (applied[0] in events["sampled"]) == (mode != "merged")
        expected = 0 if reference else 1
        assert len(epochs) == (expected if mode == "merged" else 2)
        assert all(capture < t <= take for t in epochs)
        assert (take in epochs) == (mode == "at_take")
    else:
        assert not applied and not epochs

    silent = bool(gap) and not reference
    assert [r.orig_ts for r in replies] == ([base.FIRST + 1] if silent else [base.FIRST, base.FIRST + 1])
    for event in ("meta", "t3", "ready", "commit_ntp"):
        assert len(events[event]) == len(replies)
        assert (events[event][0] > next_capture) == silent
    assert not events["consume"] and not events["abort"] and not events["rewind"]
    if silent:
        assert not events["save"]
        assert (replies[-1].li, replies[-1].stratum) == (3, 16)
    elif not gap:
        assert len(events["save"]) == 2
        assert all((r.li, r.stratum) == (0, 2) for r in replies)
    if not silent:
        delta = base.delta(replies[0])
        if a + b < 0:
            assert delta == 1
        else:
            assert 9 < (delta / 2**32 - (a + b)) * 1e6 < 19
    assert 9 < base.delta(replies[-1]) * 1e6 / 2**32 < 19

    return dict(ip=ip, cmac=int(signed), phase=mode, step1_s=a, step2_s=b,
                capture=capture, first=applied[0] if gap else "", second=applied[1] if gap else "",
                net_changes=len(epochs), last_change=epochs[-1] if epochs else "",
                take=take, rx_tag=tags["meta"][0][1], net_tag=tags["network"][0][1],
                action="silent" if silent else "sent", delta_ticks="" if silent else delta,
                saves=len(events["save"]), commits=len(replies), next_li=replies[-1].li,
                next_stratum=replies[-1].stratum, next_delta=base.delta(replies[-1]))


def interleaved(folder, ip, signed, reference):
    """Inject cancelling steps after a confirmed exchange, before the next take."""
    def run(prime, sign):
        base.stimulus(folder / "mii.hex", ip, signed, prime)
        args = ["vvp", "../sim", "+xleave", "+li=0", "+ticks=9970", "+visible=0",
                f"+gap={abs(sign)}", f"+back1={int(sign < 0)}", f"+back2={int(sign > 0)}"]
        log = subprocess.check_output(args, cwd=folder, text=True, timeout=120)
        return base.decode(log, ip, signed)

    _, initial = run(0, 0)
    cookie = initial[0].recv_ts
    rows = []
    for sign in (0, 1, -1):
        events, replies = run(cookie, sign)
        assert events["confirmed"][0][0] == replies[0].recv_ts == cookie != 0
        assert len(events["take"]) == len(events["done"]) == len(events["capture"]) == 3
        assert events["save"][0] < events["capture"][1]
        assert len(events["commit_ntp"]) == len(replies)
        assert not events["abort"] and not events["rewind"]
        if sign:
            first, second = events["applied"]
            assert events["capture"][1] < first < second < events["take"][1]
            assert second - first == 10 and events["sampled"] == [second]
            assert events["forward"] == [first if sign > 0 else second]
            assert events["backward"] == [second if sign > 0 else first]
            assert len(events["epoch"]) == int(not reference)
        else:
            assert not events["applied"] and not events["epoch"]
        silent = bool(sign) and not reference
        if silent:
            assert not events["consume"] and len(events["save"]) == 1
            assert [r.orig_ts for r in replies] == [base.FIRST - 1, base.FIRST + 1]
            assert (replies[-1].li, replies[-1].stratum) == (3, 16)
        else:
            assert len(events["save"]) == 3 and events["consume"] == [events["done"][1]]
            assert [r.orig_ts for r in replies] == [base.FIRST - 1, base.CLIENT_RX, base.FIRST + 1]
            assert replies[1].xmit_ts == events["confirmed"][0][1]
            assert (replies[-1].li, replies[-1].stratum) == (0, 2)
        assert 9 < base.delta(replies[-1]) * 1e6 / 2**32 < 19
        rows.append(dict(ip=ip, cmac=int(signed), step1_s=sign, step2_s=-sign,
                         consume=len(events["consume"]), saves=len(events["save"]),
                         commits=len(replies), next_li=replies[-1].li,
                         next_stratum=replies[-1].stratum))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    parser.add_argument("--reference", action="store_true", help="use previous single-bit generator")
    parser.add_argument("--epoch-width", type=int, choices=(2, 16), default=2,
                        help="width of the candidate clock generation")
    parser.add_argument("--full", action="store_true", help="use uncompressed metadata channels")
    parser.add_argument("--xleave", action="store_true", help="prime and reuse a confirmed cookie")
    args = parser.parse_args()
    if not __debug__:
        parser.error("enable Python assertions")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        keys = root / "public.keys"
        keys.write_text(f"1 AES128 HEX:{base.KEYS[1]}\n")
        cmd = [args.generator.resolve(), root, "--with-client", "--native32", "--split-clocks",
               "--fr-upstream", f"--cmac-server-keys={keys}"]
        if args.full:
            cmd.append("--full-metadata")
        subprocess.run(cmd, check=True, stdout=sys.stderr)
        width = 1 if args.reference else args.epoch_width
        top = root / "arty_top.v"
        flags = base.servo_startup_flags(top)
        if "reg [4:0] tx_guard " in top.read_text():
            flags.append("-DORDINARY_DAY")
        subprocess.run(["iverilog", "-g2012", *flags, "-DCHECK_METADATA", f"-DEPOCH_WIDTH={width}",
                        "-s", "arty_channels_tb", "-s", "observe", "-s", "path_events",
                        "-s", "double_step", "-o", "sim", "arty_top.v", base.TB, base.LEAP,
                        SINGLE / "step_mii.sv", HERE / "double_mii.sv"], cwd=root, check=True)
        jobs = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            for ip, signed in product((4, 6), (False, True)):
                folder = root / f"{ip}-{int(signed)}"
                folder.mkdir()
                if args.xleave:
                    jobs.append(pool.submit(interleaved, folder, ip, signed, args.reference))
                    continue
                base.stimulus(folder / "mii.hex", ip, signed)
                for case in scenarios(ip):
                    jobs.append(pool.submit(simulate, folder, ip, signed, args.reference, case))
            rows = [job.result() for job in jobs]
            if args.xleave:
                rows = [row for group in rows for row in group]
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
