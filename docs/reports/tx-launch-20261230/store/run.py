#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Rejouer les preuves de capture et de fin de trame sur le profil SFD au lancement."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys

LEGACY = Path(__file__).resolve().parents[2] / "xleave-20261230"


def path_signature(top):
    """Vérifier le câblage repris dans le banc et comparer son périmètre entre profils."""
    src = top.read_text()
    parts = []
    for name in ("core_tx_path", "core_tx_path_store", "core_tx_path_unpack",
                 "txhdl_chan", "mii_tx"):
        module, = re.findall(rf"^module arty_top_{name}\b.*?^endmodule", src, re.M | re.S)
        parts.append(module)
    parts += [src[src.index("  wire [9:0] txf_tx_data;"):src.index("  wire [4:0] phy_tie0;")],
              src[src.index("  arty_top_mii_tx mii_tx("):src.index("  arty_top_phy phy(")]]
    for node, nets in [
        ("arty_top_core core", {"tx_sfd": "tsfd", "tx_underrun": "und",
                               "tx_frames": "txf_tx"}),
        ("arty_top_core_tx_path tx_path", {"sfd": "tx_sfd", "underrun": "tx_underrun",
                                           "out": "tx_frames", "time_rw": "fast_time"}),
    ]:
        instance, = re.findall(rf"^  {node}\((.*?)\n  \);", src, re.M | re.S)
        for port, net in dict(nets, clk_tx="clk_tx", rst_tx="rst_tx", clk="clk", rst="rst").items():
            for suffix in ("_data", "_valid", "_ready") if port in ("out", "tx_frames") else ("",):
                assert instance.count(f".{port}{suffix}({net}{suffix})") == 1, (node, port)
    return parts


def adapt(name, changes):
    """Refuser toute adaptation devenue ambiguë si le banc X02 évolue."""
    text = (LEGACY / name).read_text()
    for before, after in changes:
        if text.count(before) != 1:
            raise ValueError(f"{name}, modèle inattendu pour {before!r}")
        text = text.replace(before, after)
    return text


def prepare(work):
    tail = work / "tail"
    tail.mkdir(exist_ok=True)
    (tail / "prove.py").write_text(adapt("tail/prove.py", [
        ("have readq ak2 busy", "have readq ak2 take_sfd busy"),
        ("last err byte_rw end_ok", "last err byte_rw o_sfd end_ok"),
        ("sfd word last ok", "launch take sfd word last ok"),
        ('assert signals["sfd"] == [40]',
         'assert signals["launch"] == signals["take"] == [39]\n'
         '    assert signals["sfd"] == [40]'),
        ("le SFD être pris au pas 40", "o_sfd être visible au pas 40"),
    ]))
    (tail / "monitor.v").write_text(adapt("tail/monitor.v", [
        ("wire tx_en, und, tsfd;", """wire tx_en, und, tsfd, take_sfd, m_o_sfd;
reg was_take=0;
always @(posedge clk_tx) was_take<=take_sfd;"""),
        ("assert(tsfd==(preamble && m_cnt==16));", """assert(m_o_sfd==(preamble && m_cnt==16));
    assert(tsfd==(preamble && m_cnt==15));
    assert(!tsfd || (tx_en && txd==5));
    assert(!m_o_sfd || (tx_en && txd==13));
    assert(take_sfd==tsfd);
    assert(was_take==m_o_sfd);"""),
        ("was_sfd<=tsfd;", "was_sfd<=m_o_sfd;"),
        ("assert(!terminal || !age);", """assert(!terminal || !age);
    // Une trame en attente de son propre SFD peut côtoyer la fin de la précédente.
    if(busy && (age || (!tx_en && !drain) || (preamble && m_cnt<16)))
        assert(unres && !sfd_seen);"""),
        ("[9:0] signals={tsfd,w_tx_valid", "[11:0] signals={tsfd,take_sfd,m_o_sfd,w_tx_valid"),
    ]))
    capture = work / "capture"
    capture.mkdir(exist_ok=True)
    (capture / "prove.py").write_text(adapt("capture/prove.py", [
        ("'sby', '-f',", "'sby', '-f', '-j', '1',"),
        ("depth 86", """depth 86
{'skip 66' if mode == 'cover' else ''}"""),
    ]))
    (capture / "monitor.svh").write_text(adapt("capture/monitor.svh", [
        ("64'd258", "64'd86"),
        ("assert(outstanding == unres);", """assert(outstanding == unres);
    assert(take_sfd == (outstanding && !marked && sfd));"""),
        ("reg [63:0] capture = 0;", """reg [63:0] capture = 0;
reg [1:0] seen_sfd = 0, seen_ok = 0, seen_end = 0;
always @(posedge clk) begin
    seen_sfd <= {seen_sfd[0], sampled};
    seen_ok <= {seen_ok[0], successful};
    seen_end <= {seen_end[0], closed};
    assert(sfd_e == (seen_sfd[1] ^ consumed_sfd));
    assert(ok_e == (seen_ok[1] ^ consumed_success));
    assert((ok_e || bad_e) == (seen_end[1] ^ retired));
end"""),
        ("assert(queued == pend);", """assert(queued == pend);
    assert(now == corrected);
    if (available) assert(cap == capture);
    if (ok_e) assert(capv == (sfd_e ? corrected : capture));"""),
        ("cover(send && saw_error", """cover(ok_e && sfd_e && now != cap);
    cover(send && stamps_data[139] && |stamps_data[127:64]);
    cover(send && !stamps_data[139] && |stamps_data[127:64]);
    cover(send && saw_error"""),
    ]))


def check(top, work, stage):
    folder = work / stage
    log = folder / "run.log"
    print(f"{stage} → {log}", flush=True)
    with log.open("w") as stream:
        subprocess.run([sys.executable, "prove.py", top, folder / "work"],
                       cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True)


def tail_results(work):
    tail = work / "tail"
    log = (tail / "run.log").read_text()
    lines = []
    for case in ("gaps", "continuous"):
        output = (tail / "work" / f"{case}.log").read_text()
        checks = output.rsplit("Setting up time step ", 1)[1].count("Import proof for assert")
        proof, = re.findall(rf"^{case} induction k=\d+$", log, re.M)
        lines.append(f"{proof}, {checks} assertions")
    with (LEGACY / "tail/results.csv").open() as reference:
        reader = csv.DictReader(reference)
        fields = reader.fieldnames[:3] + ["launch", "take"] + reader.fieldnames[3:]
        with (work / "tail.csv").open("w") as out:
            writer = csv.DictWriter(out, fields, lineterminator="\n")
            writer.writeheader()
            for old in reader:
                row, = re.findall(rf"^{old['case']} (launch=.*)$", log, re.M)
                signals = dict(item.split("=") for item in row.split())
                for key in fields[5:]:
                    assert signals.get(key, "") == old[key], (old["case"], key)
                writer.writerow(dict(old, **signals))
    return lines


def capture_results(work):
    data = work / "capture/work"
    for mode in ("prove", "cover"):
        assert (data / mode / "status").read_text().split()[0] == "PASS"
    design = (data / "prove/model/design.il").read_text()
    checks = design.count('parameter \\FLAVOR "assert"')
    assert checks == 26 and design.count('parameter \\FLAVOR "assume"') == 1
    lines = [f"capture ABC PDR, {checks} assertions"]
    stage = (data / "stage.sv").read_text().splitlines()
    log = (data / "cover/logfile.txt").read_text()
    hits = re.findall(r"summary: +reached cover statement .*? at stage.sv:(\d+)\..*? step (\d+)", log)
    assert len(set(line for line, _ in hits)) == 4
    for line, step in sorted(hits, key=lambda hit: int(hit[0])):
        lines.append(f"pas {step}, {stage[int(line) - 1].strip()}")
    return lines


def controls(work):
    """Exiger la violation prévue sur deux copies isolées du magasin."""
    data = work / "capture/work"
    monitor = (data / "stage.sv").read_text()
    config = (data / "cover.sby").read_text().replace("mode cover", "mode bmc\nexpect fail")
    config = config.replace("depth 86\nskip 66", "depth 16")
    lines = []
    for name, old, new, target in [
        ("bias", "time_rw[95:32] - bias", "time_rw[95:32] - 64'd258", "assert(now == corrected)"),
        ("early", "sfd_e = (sf2 ^ sf3)", "sfd_e = (sf1 ^ sf2)", "assert(sfd_e =="),
    ]:
        assert monitor.count(old) == 1
        folder = work / "capture" / name
        folder.mkdir(exist_ok=True)
        (folder / "stage.sv").write_text(monitor.replace(old, new))
        (folder / "check.sby").write_text(config)
        with (folder / "run.log").open("w") as stream:
            subprocess.run(["sby", "-f", "-j", "1", "check.sby"], cwd=folder, check=True,
                           stdout=stream, stderr=subprocess.STDOUT)
        assert (folder / "check/status").read_text().split()[0] == "FAIL"
        assert (folder / "check/engine_0/trace.vcd").stat().st_size
        log = (folder / "run.log").read_text()
        failures = re.findall(r"Assert failed in .*?: stage.sv:(\d+)\.", log)
        match, = [monitor.splitlines()[int(n)-1].strip() for n in failures
                  if target in monitor.splitlines()[int(n)-1]]
        lines.append(f"contre-exemple {name}, {match}")
    return lines


def main():
    if not __debug__:
        raise RuntimeError("Les contrôles Python doivent être actifs.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[])
    args = parser.parse_args()
    work = args.work.resolve()
    top = args.top.resolve()
    work.mkdir(parents=True, exist_ok=True)
    signature = path_signature(top)
    result = []
    for profile in [top] + args.same:
        if profile != top:
            assert path_signature(profile) == signature, profile
        result.append(f"{hashlib.sha256(profile.read_bytes()).hexdigest()}  {profile.parent.name}/{profile.name}")
    prepare(work)
    for name in ("tail", "capture"):
        check(top, work, name)
    result.extend(tail_results(work))
    result.extend(capture_results(work))
    result.extend(controls(work))
    (work / "results.txt").write_text("\n".join(result) + "\n")
    print(*result, sep="\n")


if __name__ == "__main__":
    main()
