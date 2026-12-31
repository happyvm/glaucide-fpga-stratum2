#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Rejeu local du magasin TX après ajout de l'expiration."""
import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from proof import HERE, single, crossing as cross, summary, controls

sys.path.insert(0, str(HERE.parents[1] / "tx-launch-20261230/store"))
import run as previous


def signature(top):
    source = top.read_text()
    for node, link in [
        ("arty_top_core_tx_path_store store", ".mute(mute)"),
        ("arty_top_core_tx_path tx_path", ".mute(tx_mute)"),
        ("arty_top_core core", ".tx_mute(mute)"),
        ("arty_top_mii_tx mii_tx", ".mute(mute)"),
    ]:
        instance, = re.findall(rf"^  {node}\((.*?)\n  \);", source, re.M | re.S)
        assert instance.count(link) == 1, (node, link)
    return previous.path_signature(top)


def template_for(work, name):
    template = work / "templates"
    template.mkdir(exist_ok=True)
    previous.prepare(template)
    directory = work / name
    shutil.copytree(template / name, directory, dirs_exist_ok=True)
    return directory


def change(path, edits):
    text = path.read_text()
    for before, after in edits:
        if text.count(before) != 1:
            raise ValueError(f"{path}, modèle inattendu pour {before!r}")
        text = text.replace(before, after)
    path.write_text(text)


def queue(top, work):
    cuts = "ok_e bad_e sfd_e full cookie_data quarantine ntp"
    single(top, work, "queue", cuts)
    single(top, work, "queue", cuts, horizon="64:68", wrap=True)


def timing(top, work):
    cross(top, work, "heartbeat")
    single(top, work, "watchdog", "tick", depth=10)
    single(top, work, "watchdog", "tick", horizon="407:410", wrap=True)


def capture(top, work):
    directory = template_for(work, "capture")
    change(directory / "prove.py", [
        ("init w:cookie_head", "init w:cookie_head w:expire"),
        ("cutpoint w:have", "cutpoint w:expire w:have"),
        ("read_verilog -formal", """read_verilog -formal {'-DDIRECTED' if mode == 'cover' else ''}"""),
    ])
    change(directory / "monitor.svh", [
        ("assert(marked && !underrun);", "assert(marked && !underrun && !invalid);"),
        ("assert(outstanding == unres);", """assert(outstanding == unres);
    assert(mute == (cancel2 && outstanding));
    assert(ok == (resolved && !mute && !underrun));
    assert(bad == ((underrun && outstanding) || (resolved && mute)));
    assert(!resolved || (outstanding && marked && sent_last && win == 15));"""),
        ("endmodule", """always @(posedge clk_tx) cover(bad && resolved && mute && !underrun);
`ifdef DIRECTED
// Uniquement pour trouver des témoins, dont l'arrivée commune du SFD et du succès.
reg [7:0] step = 0;
always @($global_clock) begin
    assume(clk_tx == step[0]);
    assume(clk == (step[0] && (step < 20 || step >= 62)));
    step <= step + 1;
end
`endif
endmodule"""),
    ])
    previous.check(top, work, "capture")


def tail(top, work):
    directory = template_for(work, "tail")
    change(directory / "prove.py", [
        (".sfd(tsfd), .underrun(und),", ".sfd(tsfd), .underrun(und), .mute(mute),"),
        ("have readq ak2 take_sfd busy", "have readq ak2 expire resolved take_sfd busy"),
        ("byte_rw o_sfd end_ok", "byte_rw o_sfd muted end_ok"),
        ("tx_en und tsfd txd", "tx_en und tsfd txd mute"),
        ("['have','readq','ak2']", "['have','readq','ak2','expire']"),
        ("final=None, mutation=None", "final=None, mutation=None, expire_at=None"),
        ("negative = ", """cancel = "-set expire 0"
    if expire_at:
        cancel = "-set expire 1" + "".join(f" -set-at {i} expire 0" for i in range(1,expire_at))
    negative = """),
        ("-set have 1", "{cancel} -set have 1"),
        ("assign ok = ((armed & (win == 4'hf)) & (~bad));", "assign resolved = (armed & (win == 4'hf));"),
        ("assign ok = ((armed & (win == 4'h0)) & (~bad));", "assign resolved = (armed & (win == 4'h0));"),
    ])
    with (directory / "prove.py").open("a") as out:
        out.write((HERE / "expiry.inc").read_text())
    change(directory / "monitor.v", [
        ("input ak2);", "input ak2, input expire);"),
        ("dut path(.*);", """wire real_ok, real_bad, pins_en, resolved, m_muted, mute;
dut path(.tx_en(pins_en),.ok(real_ok),.bad(real_bad),.*);
// Les propriétés héritées suivent le créneau interne en reconstituant
// le succès nominal et l'échec par sous-alimentation.
assign tx_en=(m_state==1 || m_state==2 || m_state==3);
assign ok=resolved && !und;
assign bad=und && unres;"""),
        ("tx_en==(preamble || low || high)", "pins_en==(tx_en && !m_muted)"),
        ("!tsfd || (tx_en", "!tsfd || m_muted || (tx_en"),
        ("!m_o_sfd || (tx_en", "!m_o_sfd || m_muted || (tx_en"),
        ("!low || txd==", "!low || m_muted || txd=="),
        ("!high || txd==", "!high || m_muted || txd=="),
        ("w_tx_valid,terminal,ok,tx_en,m_end_ok,m_abort,m_end_err,und,bad",
         "w_tx_valid,terminal,real_ok,pins_en,m_end_ok,m_abort,m_end_err,und,real_bad"),
        ("endmodule", (HERE / "tail.svh").read_text() + "endmodule"),
    ])
    previous.check(top, work, "tail")
    previous.tail_results(work)
    shutil.copyfile(directory / "work/expiry.csv", work / "expiry.csv")


def main():
    if not __debug__:
        raise RuntimeError("Les contrôles Python doivent être actifs.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--same", type=Path, action="append", default=[])
    stages = {"timing": timing, "queue": queue, "capture": capture, "tail": tail, "cross": cross}
    parser.add_argument("--only", choices=stages)
    args = parser.parse_args()
    work = args.work.resolve()
    top = args.top.resolve()
    work.mkdir(parents=True, exist_ok=True)
    result = []
    design = signature(top)
    for profile in [top] + args.same:
        if profile != top:
            assert signature(profile) == design, profile
        result.append(f"{hashlib.sha256(profile.read_bytes()).hexdigest()}  {profile.parent.name}/{profile.name}")
    for which, stage in stages.items():
        if args.only is None or which == args.only:
            stage(top, work)
    if not args.only:
        result.extend(summary(work))
        result.extend(previous.tail_results(work))
        overlap, = re.findall(r"^overlap .*", (work / "tail/run.log").read_text(), re.M)
        result.append(overlap)
        result.extend(controls(work))
        result.extend(previous.controls(work))
        (work / "results.txt").write_text("\n".join(result) + "\n")
        print(*result, sep="\n")


if __name__ == "__main__":
    main()
