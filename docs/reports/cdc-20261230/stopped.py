# SPDX-License-Identifier: Apache-2.0
"""Replay exhausted-epoch MII recovery with independently stopped PHY clocks."""
import argparse
import csv
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "four-step-20261230"))
import four_mii as four


def restore_old_reset(root):
    """Reconstruct the original wrapper connection on a temporary top."""
    previous = subprocess.check_output(["git", "show", "73712ac:rtl/hdl/arty_reset.v"])
    top = root / "arty_top.v"
    rtl = top.read_text()
    for old, new in (("  input rst_phy,\n", ""), (".rst(rst_phy)", ".rst(rst)"),
                     ("\n`define GLAUCIDE_SEPARATE_PHY_RESET\n", "")):
        assert rtl.count(old) == 1, old
        rtl = rtl.replace(old, new)
    top.write_text(rtl)
    (root / "arty_reset.v").write_bytes(previous)


def compile_tb(root):
    harness = four.board_harness(root)
    tb = harness[-1]
    source = tb.read_text()
    if "input rst_phy," in (root / "arty_top.v").read_text():
        harness.insert(0, "-DACK_BARRIER")
    else:
        source = source.replace("  arty_reset reset_dut(", "  wire phy_reset = rst_sys;\n  arty_reset reset_dut(")
    for clock in ("rx", "tx"):
        old = f"forever #20 {clock} = !{clock};"
        assert source.count(old) == 1
        source = source.replace(old, f"forever #20 if (!pause_{clock}) {clock} = !{clock};")
    tb.write_text(source.replace("  always #5 clk", "  reg pause_rx = 0, pause_tx = 0;\n  always #5 clk"))
    original = (four.HERE / "four_mii.sv").read_text()
    start = original.index('  initial if ($test$plusargs("recover"))')
    end = original.index("  integer gap", start)
    reset = (HERE / "stopped.sv").read_text()
    (root / "phases.sv").write_text(original[:start] + reset + original[end:])
    subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", "-s", "arty_channels_tb",
                    "-s", "observe", "-s", "path_events", "-s", "four_step", "-o", "sim",
                    "arty_top.v", *harness, four.base.LEAP, four.SINGLE / "step_mii.sv",
                    "phases.sv"], cwd=root, check=True)


def replay(folder, ip, signed, cookie, phase, mask):
    cmd = ["vvp", "../sim", "+li=0", "+start=32764", "+gap=1", "+tail=1",
           "+visible=0", "+backward=10", f"+stop={mask}",
           "+recover_idle" if phase == "idle" else "+recover"]
    cmd += ["+ticks=9970", "+xleave"] if cookie is not None else ["+ticks=5970"]
    log = subprocess.check_output(cmd, cwd=folder, text=True, timeout=30)
    events, replies = four.base.decode_wire(log, ip, signed)
    (start,), (end,) = events["reset_on"], events["reset_off"]
    (first,), (last,) = events["first_release"], events["last_release"]
    assert end - start == 12_800 and end < first < last and last - first > 2000
    applied = [int(line.split()[3]) for line in log.splitlines() if line.startswith("TAG applied ")]
    assert applied == list(range(0x7ffd, 0x8001))
    idx = int(cookie is not None)
    if idx:
        assert replies[0].recv_ts == cookie and events["confirmed"][0][0] == cookie
        assert replies[0].orig_ts == four.base.FIRST - 1
    tx = [list(map(int, line.split()[1:])) for line in log.splitlines() if line.startswith("FIFO ")]
    empty = [t for t, wr, rd, _, ok, bad, _, _ in tx if t > end and (ok or bad) and wr == rd]
    over = [t for t, wr, rd, _, ok, bad, _, _ in tx if t > end and (wr - rd) % 128 > 64]
    confirmed = [tag for tag, _ in events["confirmed"]]
    wire = [r.recv_ts for r in replies]
    valid = (len(replies) == idx + 1 and replies[-1].orig_ts == four.base.FIRST + 1
             and (replies[-1].li, replies[-1].stratum) == (3, 16)
             and 9 < four.base.delta(replies[-1]) * 1e6 / 2**32 < 19)
    assert not events["consume"] and not events["abort"] and not events["rewind"]
    (last_state,) = [line.split()[1:] for line in log.splitlines() if line.startswith("FINAL ")]
    wr, rd = map(int, last_state)
    counts = [len(events[ev]) - idx for ev in ("capture", "take", "done", "commit_ntp")]
    expected = 1 + (phase == "idle")
    clean = counts == [2, expected, expected, 1] and len(events["save"]) == idx
    return dict(ip=ip, cmac=int(signed), xleave=idx, phase=phase, stopped={
        1: "tx", 2: "rx", 3: "rx_then_tx", 7: "tx_then_rx"}[mask],
        first_release=first, last_release=last, empty_pops=len(empty),
        first_empty=empty[0] if empty else "", overflow=int(bool(over)), wr=wr, rd=rd,
        captures=counts[0], takes=counts[1], decisions=counts[2], commits=counts[3],
        wire=int(valid), exact_stamps=int(wire == confirmed), extra_saves=len(events["save"]) - idx,
        result="PASS" if (valid and clean and wire == confirmed and not empty and not over and wr == rd)
        else "FAIL")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--before", action="store_true", help="verify the pre-fix failure count")
    args = parser.parse_args()
    failures = 0
    if not __debug__:
        parser.error("enable Python assertions")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        keys = root / "public.keys"
        keys.write_text(f"1 AES128 HEX:{four.base.KEYS[1]}\n")
        cmd = [args.generator.resolve(), root, "--with-client", "--native32", "--split-clocks",
               "--fr-upstream", f"--cmac-server-keys={keys}"]
        if args.full:
            cmd.append("--full-metadata")
        subprocess.run(cmd, check=True, stdout=sys.stderr)
        if args.before:
            restore_old_reset(root)
        compile_tb(root)
        writer = None
        for ip, signed, xleave in product((4, 6), (False, True), (False, True)):
            folder = root / f"{ip}-{int(signed)}-{int(xleave)}"
            folder.mkdir()
            path = folder / "mii.hex"
            cookie = None
            if xleave:
                four.base.stimulus(path, ip, signed, 0)
                _, preliminary, _ = four.run(folder, ip, signed, True, (1, "control", 0, 0, ""))
                cookie = preliminary[0].recv_ts
            four.base.stimulus(path, ip, signed, cookie)
            before, after = path.read_text().rsplit("00\n" * 600, 1)
            path.write_text(before + "00\n" * 1800 + after)
            for phase, mask in product(("in_flight", "idle"), (1, 2, 3, 7)):
                row = replay(folder, ip, signed, cookie, phase, mask)
                failures += row["result"] != "PASS"
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                sys.stdout.flush()
    print(f"{failures}/64 failures", file=sys.stderr)
    if failures != (56 if args.before else 0):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
