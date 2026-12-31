# SPDX-License-Identifier: Apache-2.0
"""Drive four real clock corrections before the server takes the T2 metadata."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SINGLE = HERE.parent / "clock-step-20261230"
sys.path.insert(0, str(SINGLE))
import step_mii as base


def scenarios(ip, xleave, limit):
    if limit:
        # The first exchange cannot prime the cache in an already exhausted epoch.
        for start in ((0x7ffb, 0x7ffc) if xleave else (0x7ffb, 0x7ffc, 0xfffc)):
            yield start, "control", 0, 0, ""
            yield start, "merged", 1, 1, "+-+-"
        return
    yield 1, "control", 0, 0, ""
    patterns = ("+-+-", "-+-+") if xleave else ("++++", "----", "+-+-", "-+-+")
    # Intervals are in fast clock cycles. For at_take, the last corrected
    # network snapshot appears on the same edge as the metadata handshake.
    for phase, gap, tail in (("merged", 1, 1), ("adjacent", 1, 1), ("spaced", 80, 80),
                             ("at_take", 80, 286 if ip == 4 else 448)):
        for pattern in patterns:
            yield 1, phase, gap, tail, pattern


def run(folder, ip, signed, xleave, case, recover=None):
    start, phase, gap, tail, pattern = case
    backward = sum(1 << i for i, sign in enumerate(pattern) if sign == "-")
    cmd = ["vvp", "../sim", "+li=0", f"+start={start}", f"+gap={gap}", f"+tail={tail}",
           f"+visible={int(phase != 'merged')}", f"+backward={backward}"]
    cmd += ["+ticks=9970", "+xleave"] if xleave else ["+ticks=5970"]
    if recover:
        cmd.append("+recover_idle" if recover == "idle" else "+recover")
    log = subprocess.check_output(cmd, cwd=folder, text=True, timeout=120)
    tags = defaultdict(list)
    for line in log.splitlines():
        if line.startswith("TAG "):
            _, signal, stamp, tag = line.split()
            tags[signal].append((int(stamp), int(tag)))
    if not recover and start + len(pattern) >= 0x8000:
        # There is no wire reply from which to decode the alarm. Observe
        # the held status at each decision after the priming exchange.
        decisions = [line.split("done, ")[1] for line in log.splitlines()
                     if line.startswith("EV ") and " done, " in line]
        assert decisions[int(xleave):] == ["sync=0 stratum=10"] * 2
    return *base.decode(log, ip, signed), tags


def board_harness(root):
    """Route the generated arty_reset.v to the five DUT ports in a testbench copy."""
    tb = base.TB.read_text()
    # Preload the test selection only once the slow domain has left reset.
    # The DUT always receives the five distinct outputs of arty_reset.
    wiring = """  wire rst_sys, rst_net, rst_sync, rst_rx, rst_tx;
  wire [4:0] resets = {rst_sys, rst_net, rst_sync, rst_rx, rst_tx};
  wire rst = |resets;
  arty_reset reset_dut(
    .clk_sys(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .locked(locked), .rst_sys(rst_sys), .rst_net(rst_net), .rst_sync(rst_sync),
    .rst_rx(rst_rx), .rst_tx(rst_tx)
  );
  arty_top dut("""
    changes = [(", rst = 1;", ", locked = 0;"), ("    rst = 0;", "    locked = 1;"),
               (".rst(rst)", ".rst(rst_sys)")]
    for domain in ("net", "sync", "rx", "tx"):
        changes.append((f".rst_{domain}(rst)", f".rst_{domain}(rst_{domain})"))
    for old, new in changes + [("  arty_top dut(", wiring)]:
        assert tb.count(old) == 1, old
        tb = tb.replace(old, new)
    if "input rst_phy," in (root / "arty_top.v").read_text():
        tb = tb.replace("  arty_reset reset_dut(", "  wire phy_reset;\n  arty_reset reset_dut(\n    .rst_phy(phy_reset),")
        tb = tb.replace(".rst_phy(rst)", ".rst_phy(phy_reset)")
        assert tb.count(".rst_phy(phy_reset)") == 2
    path = root / "board_tb.sv"
    path.write_text(tb)
    return ["-DBOARD_RESET", "arty_reset.v", path]


def recovery(folder, ip, signed, cookie, phase, board):
    """Cross the threshold, reset all domains, then check the next wire reply."""
    case = (0x7ffc, "merged", 1, 1, "+-+-")
    idx = int(cookie is not None)
    events, replies, tags = run(folder, ip, signed, bool(idx), case, phase)
    (start,), (end,) = events["reset_on"], events["reset_off"]
    capture, following = events["capture"][idx:]
    assert tags["capture"][idx:] == [(capture, 0x7ffc), (following, 0)]
    assert [tag for _, tag in tags["applied"]] == list(range(0x7ffd, 0x8001))
    assert capture < events["applied"][0] < events["applied"][-1] < start < end < following
    assert end - start == 12_800
    release = {}
    if board:
        (first,), (last,) = events["first_release"], events["last_release"]
        assert end < first < last < following
        release = dict(first_release=first, last_release=last)
    if phase == "idle":
        assert tags["network"][idx] == (events["take"][idx], 0x8000)
        assert events["take"][idx] < events["done"][idx] < start
    assert len(events["take"]) == len(events["done"]) == idx + 1 + (phase == "idle")
    assert tags["meta"][-1] == tags["network"][-1] == (events["take"][-1], 0)
    assert following < events["take"][-1] < events["done"][-1]
    assert not events["consume"] and not events["abort"] and not events["rewind"]
    assert len(events["save"]) == idx
    if idx:
        assert events["confirmed"][0][0] == cookie and events["save"][0] < capture
        assert (replies[0].li, replies[0].stratum) == (0, 2)
    assert [r.orig_ts for r in replies] == ([base.FIRST - 1] if idx else []) + [base.FIRST + 1]
    for event in ("meta", "t3", "ready", "commit_ntp"):
        assert len(events[event]) == len(replies) and events[event][-1] > following
        assert not any(capture < t < following for t in events[event])
    reply = replies[-1]
    assert (reply.li, reply.stratum) == (3, 16)
    assert 9 < base.delta(reply) * 1e6 / 2**32 < 19
    return dict(ip=ip, cmac=int(signed), phase=phase, capture=capture,
                fourth=events["applied"][-1], reset_on=start, reset_off=end,
                next_capture=following, next_take=events["take"][-1],
                next_li=reply.li, next_stratum=reply.stratum, next_delta=base.delta(reply), **release)


def check(folder, ip, signed, reference, cookie, case):
    start, phase, gap, tail, pattern = case
    xleave = cookie is not None
    events, replies, tags = run(folder, ip, signed, xleave, case)
    idx = int(xleave)
    assert len(events["capture"]) == len(events["take"]) == len(events["done"]) == idx + 2
    capture, following = events["capture"][idx:]
    take, next_take = events["take"][idx:]
    assert capture < take < events["done"][idx] < following < next_take < events["done"][-1]

    def epoch(n):
        if reference:
            return (start + n) % 4
        # The high bit latches on exhaustion. The remaining counter can still wrap.
        count = start + n
        return (count & 0x7fff) | (0x8000 if count >= 0x8000 else 0)

    end = epoch(len(pattern))
    assert tags["capture"][idx:] == [(capture, start), (following, end)]
    assert tags["meta"][idx:] == [(take, start), (next_take, end)]
    assert tags["network"][idx:] == [(take, end), (next_take, end)]
    applied, epochs = events["applied"], events["epoch"]
    if pattern:
        assert len(applied) == 4 and capture < applied[0] < applied[-1] < take
        assert [b - a for a, b in zip(applied, applied[1:])] == [gap * 10, gap * 10, tail * 10]
        assert events["forward"] == [t for t, sign in zip(applied, pattern) if sign == "+"]
        assert events["backward"] == [t for t, sign in zip(applied, pattern) if sign == "-"]
        assert tags["applied"] == [(t, epoch(i)) for i, t in enumerate(applied, 1)]
        assert events["sampled"] == (applied[1::2] if phase == "merged" else
                                     applied[::2] if phase == "adjacent" else applied)
        assert len(epochs) == {"merged": 2, "adjacent": 3, "spaced": 4, "at_take": 4}[phase]
        assert all(capture < t <= take for t in epochs)
        assert (take in epochs) == (phase == "at_take")
    else:
        assert not applied and not epochs

    exhausted = bool(end & 0x8000)
    silent = exhausted or (bool(pattern) and not reference)
    expected = []
    if xleave:
        assert events["confirmed"][0][0] == replies[0].recv_ts == cookie != 0
        assert events["save"][0] < capture
        expected.append(base.FIRST - 1)
    interleaved = xleave and not pattern
    if not silent:
        expected.append(base.CLIENT_RX if interleaved else base.FIRST)
    if not exhausted:
        expected.append(base.FIRST + 1)
    assert [r.orig_ts for r in replies] == expected, (case, expected, replies)
    for event in ("meta", "t3", "ready", "commit_ntp"):
        assert len(events[event]) == len(replies)
        assert sum(capture < t < following for t in events[event]) == int(not silent)
        assert sum(t > following for t in events[event]) == int(not exhausted)
    assert not events["abort"] and not events["rewind"]
    assert events["consume"] == ([events["done"][idx]] if interleaved else [])
    delta = ""
    if silent:
        assert len(events["save"]) == idx
    elif interleaved:
        assert replies[idx].xmit_ts == events["confirmed"][0][1]
    else:
        delta = base.delta(replies[idx])
        change = pattern.count("+") - pattern.count("-")
        if change < 0:
            assert delta == 1
        else:
            assert 9 < (delta / 2**32 - change) * 1e6 < 19
    if not exhausted:
        if not pattern:
            assert len(events["save"]) == len(replies)
            assert all((r.li, r.stratum) == (0, 2) for r in replies)
        elif reference:
            # A four-second backward adjustment also trips the timeout check.
            status = (3, 16) if pattern == "----" else (0, 2)
            assert (replies[-1].li, replies[-1].stratum) == status
        else:
            assert (replies[-1].li, replies[-1].stratum) == (3, 16)
        assert 9 < base.delta(replies[-1]) * 1e6 / 2**32 < 19

    return dict(ip=ip, cmac=int(signed), phase=phase, steps=pattern, capture=capture,
                first=applied[0] if applied else "", fourth=applied[-1] if applied else "",
                net_changes=len(epochs), last_change=epochs[-1] if epochs else "",
                take=take, rx_tag=start, net_tag=end, action="silent" if silent else "sent",
                delta_ticks=delta, consume=len(events["consume"]),
                saves=len(events["save"]), commits=len(replies), next_li="" if exhausted else replies[-1].li,
                next_stratum="" if exhausted else replies[-1].stratum,
                next_delta="" if exhausted else base.delta(replies[-1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    parser.add_argument("--full", action="store_true", help="use uncompressed metadata channels")
    parser.add_argument("--xleave", action="store_true", help="prime and reuse a confirmed cookie")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--reference", action="store_true", help="use the previous two-bit generator")
    modes.add_argument("--limit", action="store_true", help="check the exhaustion threshold")
    modes.add_argument("--reset", action="store_true", help="reset during or after the exhausted request")
    modes.add_argument("--board-reset", action="store_true", help="drop lock and use Arty local resets")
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
        harness = board_harness(root) if args.board_reset else [base.TB]
        top = root / "arty_top.v"
        flags = base.servo_startup_flags(top)
        if "reg [4:0] tx_guard " in top.read_text():
            flags.append("-DORDINARY_DAY")
        subprocess.run(["iverilog", "-g2012", *flags, "-DCHECK_METADATA", "-s", "arty_channels_tb",
                        "-s", "observe", "-s", "path_events", "-s", "four_step", "-o", "sim",
                        "arty_top.v", *harness, base.LEAP, SINGLE / "step_mii.sv", HERE / "four_mii.sv"],
                       cwd=root, check=True)
        jobs = []
        for ip, signed in product((4, 6), (False, True)):
            folder = root / f"{ip}-{int(signed)}"
            folder.mkdir()
            cookie = None
            if args.xleave:
                base.stimulus(folder / "mii.hex", ip, signed, 0)
                _, preliminary, _ = run(folder, ip, signed, True, (1, "control", 0, 0, ""))
                cookie = preliminary[0].recv_ts
            base.stimulus(folder / "mii.hex", ip, signed, cookie)
            if args.reset or args.board_reset:
                # Leave enough idle symbols to finish the reset and restart the cache.
                path = folder / "mii.hex"
                before, after = path.read_text().rsplit("00\n" * 600, 1)
                path.write_text(before + "00\n" * 1800 + after)
                for phase in ("in_flight", "idle"):
                    jobs.append((folder, ip, signed, cookie, phase, args.board_reset))
                continue
            for case in scenarios(ip, args.xleave, args.limit):
                jobs.append((folder, ip, signed, args.reference, cookie, case))
        with ThreadPoolExecutor(max_workers=2) as pool:
            verify = recovery if args.reset or args.board_reset else check
            rows = list(pool.map(lambda job: verify(*job), jobs))
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
