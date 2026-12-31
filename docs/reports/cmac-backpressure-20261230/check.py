#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check mandatory upstream authentication under simulated TxHDL backpressure."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/mixed"))
from check_client_cmac import RANDOM, T1, PREDICTED, signed
from check_server_cmac import mac

KEY = [1, 1024, None]
COLUMNS = ["hold", "scenario", "cycles", "polls", "rx_frames", "samples", "misses",
           "verify_cycles", "sign_cycles", "meta_wait", "req_block", "pay_block",
           "sample_block", "miss_block", "full_verify", "full_sample", "rx_words",
           "full_sign", "queued_tx"]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def ts(slot, attempt):
    return T1 + (slot << 30) + (attempt << 33)


def nonce(slot, attempt):
    delay = PREDICTED-T1 if KEY[slot] else 0
    return ((ts(slot, attempt) + delay) ^ RANDOM).to_bytes(8, "big")


def request(slot, attempt, interleaved):
    h = bytes.fromhex("230004e8") + bytes(20)
    if interleaved:
        h += (ts(slot, 0) + 0x10000).to_bytes(8, "big") + RANDOM.to_bytes(8, "big")
    else:
        h += bytes(16)
    h += nonce(slot, attempt)
    return signed(h, KEY[slot]) if KEY[slot] else h


def frame(slot, attempt, label, ident):
    # A unique RefID binds the emitted sample to its accepted frame.
    key = KEY[slot]
    base = ts(slot, attempt)
    h = bytes.fromhex("240104e8") + bytes(8) + ident.to_bytes(4, "big") + bytes(8)
    h += nonce(slot, attempt) + (base+0x10000).to_bytes(8, "big") + (base+0x20000).to_bytes(8, "big")
    if label == "bad-deny":
        h = h[:1] + bytes(1) + h[2:12] + b"DENY" + h[16:]
    if label in ("good", "bad-mtu") and key:
        size = (1384 if slot else 1404) if label == "bad-mtu" else 20
        h += b"\xf5\x01" + size.to_bytes(2, "big") + bytes((i+slot) % 256 for i in range(size-4))
    packet = h
    verifies = False
    if key and label != "plain":
        other = KEY[1-slot]
        packet = signed(h, key)
        verifies = True
        if label == "wrong-key":
            packet = packet[:-16] + mac(h, other)
        elif label == "wrong-id":
            packet = h + other.to_bytes(4, "big") + packet[-16:]
            verifies = False
        elif label == "truncated":
            packet = packet[:-4]
            verifies = False
        elif label.startswith("bad-"):
            packet = packet[:-1] + bytes([packet[-1] ^ 1])
    elif label == "foreign":
        packet = signed(h, 1)
    return slot, packet, label == "good", ident, base + 0x30000, ((len(h)+15)//16)*40 if verifies else 0


def emit(stream, row):
    slot, packet, ok, ident, t4, _ = row
    print(slot, len(packet), int(ok), ident, f"{t4:016x}", file=stream)
    print(" ".join(packet[i:i+4].hex() for i in range(0, len(packet), 4)), file=stream)


def inputs(path):
    expected = []
    polls = {}
    ident = 0
    with path.open("w") as stream:
        for scenario, slots in enumerate(((0, 1, 2), (0,), (1,))):
            rx = verify = samples = words = 0
            for attempt in (0, 1):
                for slot in slots:
                    polls[scenario, attempt, slot] = request(slot, attempt, scenario==0 and attempt==1)
                if scenario and attempt:
                    # Held in front of the input while a deadline miss waits.
                    ident += 1
                    stale = frame(slots[0], 0, "plain", ident)
                    emit(stream, stale)
                    words += len(stale[1])//4
                    rx += 1
                rows = []
                for label in ["plain", "wrong-id", "wrong-key", "bad-tag", "truncated",
                              "bad-deny", "bad-mtu", "plain"] * 2:
                    for slot in slots:
                        ident += 1
                        rows.append(frame(slot, attempt, label if slot != 2 else "foreign", ident))
                if not scenario or attempt:
                    for slot in ((0, 2, 1) if not scenario else slots):
                        ident += 1
                        good = frame(slot, attempt, "good", ident)
                        rows.append(good)
                        # Immediate duplicate of a consumed response.
                        rows.append((slot, good[1], False, ident, good[4], 0))
                        samples += 1
                if not scenario:
                    # The first slot 0 reply arrives while slot 1 transmits.
                    concurrent = rows.pop(0)
                    emit(stream, concurrent)
                    rx += 1
                    words += len(concurrent[1])//4
                    verify += concurrent[-1]
                print(len(rows), file=stream)
                for row in rows:
                    emit(stream, row)
                    verify += row[-1]
                    words += len(row[1])//4
                rx += len(rows)
            signed_polls = 2*sum(KEY[s] is not None for s in slots)
            expected.append([2*len(slots), rx, samples, int(scenario!=0), verify, signed_polls*120, words])
    return expected, polls


def validate(work, hold, expected, polls):
    result = subprocess.run(["vvp", "pressure.vvp", f"+hold={hold}"], cwd=work, text=True,
                            stdout=subprocess.PIPE, timeout=90)
    require(result.returncode == 0 and "ERROR:" not in result.stdout, result.stdout)
    out = []
    seen = set()
    for line in result.stdout.splitlines():
        if line.startswith("POLL "):
            _, scenario, attempt, slot, payload = line.split()
            idx = int(scenario), int(attempt), int(slot)
            want = polls[idx].ljust(68, b"\0")
            require(idx not in seen and bytes.fromhex(payload) == want,
                    f"wrong TX {idx} hold={hold}: {payload} expected {want.hex()}")
            seen.add(idx)
        if line.startswith("RESULT "):
            values = list(map(int, line.split()[1:]))
            scenario = values[0]
            counts = expected[scenario]
            require(values[2:8] + [values[15]] == counts, f"scenario {scenario}: {values} expected {counts}")
            q, _, samples, misses, _, sign, _ = counts
            blocks = [q*hold, (q+sign//120)*hold, samples*hold, misses*hold]
            require(values[9:13] == blocks, f"backpressure {values[9:13]} expected {blocks}")
            require(values[8] >= samples*hold and values[8] > 0, "input never queued")
            require(values[13] > 0 and values[14] == samples*hold, "missing saturation witness")
            if scenario == 0:
                require(values[16:] == [240, 6*hold], f"missing overlap witness {values[16:]}")
            out.append([hold, *values])
    require(seen == set(polls) and [r[1] for r in out] == [0, 1, 2], "incomplete run")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path, help="public two-key xleave upstream arty_top.v")
    parser.add_argument("--output", type=Path, help="CSV results")
    args = parser.parse_args()
    rtl = args.client.resolve()
    module = re.search(rb"^module arty_top_core_client\(.*?^endmodule\n", rtl.read_bytes(), re.M | re.S)
    require(module and b"output [379:0] samples_data" in module[0], "expected 380-bit client")
    print("arty_top_core_client SHA256", hashlib.sha256(module[0]).hexdigest(), flush=True)
    channel = re.search(rb"^module arty_top_txhdl_chan #.*?^endmodule\n", rtl.read_bytes(), re.M | re.S)
    print("arty_top_txhdl_chan SHA256", hashlib.sha256(channel[0]).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        expected, polls = inputs(path/"stream.hex")
        # The historical fixture predates generation tags on missed polls.
        # Epoch zero, no withdrawal. Compare the entire word in all three formats.
        upper, = re.findall(rb"output \[(\d+):0\] miss_data\b", module[0])
        width = int(upper) + 1
        require(width in (2, 18, 19), f"unexpected PollMiss width {width}")
        subprocess.run(["iverilog", "-g2012", f"-Ppressure.MISS_WIDTH={width}", "-s", "pressure", "-o", "pressure.vvp", rtl,
                        HERE/"pressure.sv"], cwd=path, check=True)
        results = []
        for hold in (0, 17, 257, 4096):
            results.extend(validate(path, hold, expected, polls))
            print(f"PASS hold={hold}, mixed and both timeouts", flush=True)
    if args.output:
        with args.output.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS)
            writer.writerows(results)


if __name__ == "__main__":
    main()
