# SPDX-License-Identifier: Apache-2.0
"""Run single-site mutations against isolated copies of the Rust sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RTL = ROOT / "rtl"
PROP = HERE.parent / "property"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GLAUCIDE_")}
ENV["CARGO_MANIFEST_DIR"] = str(RTL)


def mutations():
    sync = "sync_state"
    yield "B", sync, "", ""
    for i in range(1, 49):
        day = (date(2000 + i // 12, 1 + i % 12, 1) - date(2000, 1, 1)).days - 1
        yield f"M{i:02}", sync, f"day == {day}u16", f"day == {day - 1}u16"
    for i, (old, new) in enumerate([
        ("since_2000 >= 3160771200u32", "since_2000 > 3160771200u32"),
        ("until_boundary <= 86400u32", "until_boundary < 86400u32"),
        ("until_boundary != 0u8", "until_boundary == 0u8"),
        ("s.stratum <= U::<8>::from(MAX_SRC_STRATUM)", "s.stratum < U::<8>::from(MAX_SRC_STRATUM)"),
        ("upd) <= U::<64>::from(SYNC_TIMEOUT_Q32)", "upd) < U::<64>::from(SYNC_TIMEOUT_Q32)"),
        (">= U::<64>::from(SELECTION_GRACE_Q32)", "> U::<64>::from(SELECTION_GRACE_Q32)"),
        ("peer_ref3.get(), peer_ref2.get()", "peer_ref2.get(), peer_ref2.get()"),
        ("leap_vote: s.leap,", "leap_vote: U::<2>::from(1u8),"),
        ("self.stored_epoch.get() == epoch", "self.stored_epoch.get() != epoch"),
        ("jit > floor", "jit >= floor"),
        ("Bit::from(until_boundary != 0u8)", "Bit::One"),
    ], 1):
        yield f"S{i:02}", sync, old, new
    for i, term in enumerate(["root_disp >> 17", "disp >> 33", "phi >> 33", "jitter >> 33"], 1):
        yield f"D{i}", "root_distance", term + "u32", term[:-2] + str(int(term[-2:]) + 1) + "u32"
    for i, term in enumerate(["STEPT_Q", "PANICT_Q"], 1):
        yield f"T{i}", "servo", f"th > U::<64>::from({term})", f"th >= U::<64>::from({term})"
    yield "G1", "bin/top_gen", "split_board::<BoardFrance>", "split_board::<BoardAconet>"
    old = 'std::fs::write(out.join("arty_top.v"), &v)'
    def addr(ip):
        return f"assign up0_addr = 128'b{ip:0128b};"
    yield "G2", "bin/top_gen", old, old[:-3] + f'v.replace("{addr(0x52417c88)}", "{addr(0xc000027b)}"))'


def rustc_args():
    artifacts = subprocess.check_output(
        ["cargo", "build", "--release", "--lib", "--locked", "--offline",
         "-p", "ntp_fpga", "--message-format=json"], text=True, cwd=ROOT, env=ENV)
    args = ["rustc", "--edition=2021", "-Cdebug-assertions=no", "-Coverflow-checks=no",
            "-A", "dead_code", "-A", "unused_macros", "-A", "unused_imports"]
    for obj in map(json.loads, artifacts.splitlines()):
        if obj["reason"] != "compiler-artifact":
            continue
        for filename in obj["filenames"]:
            path = Path(filename)
            if path.suffix not in (".rlib", ".so"):
                continue
            args.append(f"-Ldependency={path.parent}")
            name = obj["target"]["name"]
            if name in ("txhdl", "txhdl_macros", "txhdl_parts"):
                args.extend(["--extern", f"{name}={path}"])
    return args


def run(item, work, rustc):
    key, module, old, new = item
    start = time.monotonic()
    dest = work / key
    dest.mkdir()
    src = dest / "src"
    shutil.copytree(RTL / "src", src)
    if key == "B" or module.startswith("bin/"):
        shutil.copytree(RTL / "hdl", dest / "hdl")
    file = src / (module + ".rs")
    code = file.read_text()
    if old:
        if code.count(old) != 1:
            raise ValueError((key, old, code.count(old)))
        file.write_text(code.replace(old, new))
    lib = (work / "B" if module.startswith("bin/") else dest) / "libntp_fpga.rlib"
    linked = [*rustc, "--extern", f"ntp_fpga={lib}"]

    def call(args, log, check=True):
        with (dest / log).open("a") as out:
            return subprocess.run(args, cwd=dest, env=ENV, check=check, timeout=180,
                                  stdout=out, stderr=subprocess.STDOUT).returncode

    if not module.startswith("bin/"):
        call([*rustc, "--crate-name", "ntp_fpga", "--crate-type=rlib", src / "lib.rs"], "build.log")
    if key == "B" or module.startswith("bin/"):
        call([*linked, src / "bin/top_gen.rs", "-o", "generator"], "build.log")
    suites = ["sync_state", "servo", "root_distance", "bin/top_gen"] if key == "B" else [module]
    counts, failures = [], []
    for suite in suites:
        test = (src if suite.startswith("bin/") else RTL / "tests") / (suite + ".rs")
        if suite == "sync_state":
            test = work / "sync_audit.rs"
        call([*linked, "--test", test, "-o", "tests"], "build.log")
        log = Path(suite).name + ".log"
        rc = call(["./tests", "--skip", "generated_probe", "--test-threads=2"], log, False)
        result = (dest / log).read_text()
        match = re.search(r"test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored", result)
        failed = re.findall(r"^test (\S+) \.\.\. FAILED$", result, re.M)
        if not match or rc != (101 if failed else 0) or int(match[2]) != len(failed):
            raise RuntimeError((key, log, rc))
        counts.append(int(match[1]) + len(failed))
        failures.extend(failed)
    if failures and key == "B":
        raise RuntimeError(failures)
    if not failures and module in ("root_distance", "servo"):
        call([*linked, "--test", work / "sync_audit.rs", "-o", "tests"], "build.log")
    if key == "B":
        call([*linked, "--test", work / "sync_audit.rs", "-o", "tests"], "build.log")
    elif not module.startswith("bin/"):
        lib.unlink()
    line = code[:code.index(old)].count("\n") + 1 if old else ""
    print(key, counts, len(failures), "failed", round(time.monotonic()-start, 1), "s", flush=True)
    return (key, module, line, old, new, "+".join(map(str, counts)), " ".join(sorted(failures)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("-j", type=int, default=4)
    options = parser.parse_args()
    work = options.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    items = sorted(mutations(), key=lambda item: (item[0] != "B", item[0]))
    for key, module, old, new in items[1:]:
        assert (RTL / "src" / (module + ".rs")).read_text().count(old) == 1, key
    shutil.copytree(RTL / "tests/support", work / "support")
    (work / "sync_audit.rs").write_text((RTL / "tests/sync_state.rs").read_text()
                                        + "\n" + (PROP / "probe.rs").read_text())
    rustc = rustc_args()
    with (work / "rust.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["id", "module", "line", "before", "after", "tests", "failed"])
        writer.writerow(run(items[0], work, rustc))
        stream.flush()
        with ThreadPoolExecutor(options.j) as pool:
            for row in pool.map(lambda item: run(item, work, rustc), items[1:]):
                writer.writerow(row)
                stream.flush()
