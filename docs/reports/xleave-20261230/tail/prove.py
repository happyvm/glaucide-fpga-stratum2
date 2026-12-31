# SPDX-License-Identifier: Apache-2.0
"""Vérification locale du chemin TX. Depuis la racine, python3 prove.py top.v répertoire."""
import re
import hashlib
import pathlib
import sys
import subprocess

top, work = map(lambda value: pathlib.Path(value).resolve(),sys.argv[1:])
src = top.read_text()
print("top SHA256", hashlib.sha256(top.read_bytes()).hexdigest(), flush=True)
work.mkdir(parents=True,exist_ok=True)
monitor = pathlib.Path(__file__).with_name("monitor.v")
def module(name):
    items = re.findall(r"^module arty_top_" + name + r"\b.*?^endmodule", src, re.M | re.S)
    assert len(items)==1, name
    return items[0]

design = "\n".join(module(name) for name in [
    "core_tx_path", "core_tx_path_store", "core_tx_path_unpack", "txhdl_chan", "mii_tx"])
design += """
module dut(input clk_tx);
  wire rst = 0, rst_tx = 0;
  wire [3:0] txd;
  wire tx_en;
"""
design += src[src.index("  wire [9:0] txf_tx_data;"):src.index("  wire [4:0] phy_tie0;")]
design += src[src.index("  arty_top_mii_tx mii_tx("):src.index("  arty_top_phy phy(")]
design += """
  arty_top_core_tx_path tx_path(
    .clk(1'b0), .rst_tx(rst_tx), .clk_tx(clk_tx), .rst(rst),
    .frames_data(38'd0), .frames_valid(1'b0), .time_rw(96'd0),
    .sfd(tsfd), .underrun(und), .stamps_ready(1'b0),
    .out_data(txf_tx_data), .out_valid(txf_tx_valid), .out_ready(txf_tx_ready)
  );
endmodule
"""
ports = {
    "tx_path.store": "have readq ak2 busy ok bad unres sfd_seen sent_last win read_valid",
    "tx_path": "w_tx_data w_tx_ready w_tx_valid",
    "tx_path.w_chan": "head head_v tail tail_v",
    "tx_path.unpack": "n err last",
    "txf_chan": "head head_v tail tail_v",
    "mii_tx": "state cnt len last err byte_rw end_ok end_err abort start",
    "": "tx_en und tsfd txd",
}
items = {(prefix+'.' if prefix else '')+name:name for prefix, names in ports.items() for name in names.split()}
ports_in = ['tx_path.store.'+key for key in ['have','readq','ak2']]
ports_out = [key for key in items if key not in ports_in]
def selection(names):
    return " ".join("dut/w:"+n for n in names)
def short(path):
    where,_,key=path.rpartition('.')
    return {'tx_path.w_chan':'w_', 'txf_chan':'b_', 'tx_path.unpack':'u_', 'mii_tx':'m_'}.get(where,'')+key
prelude = f"""
read_verilog dut.v
hierarchy -check -top dut
proc
flatten
select -assert-count {len(items)} {selection(items)}
expose -input {selection(ports_in)}
expose {selection(ports_out)}
cd dut
"""
prelude += "".join('rename '+key+' '+short(key)+'\n' for key in items if key!=short(key))
prelude += """
cd ..
opt
read_verilog -formal -sv monitor.v
prep -top check_tail -flatten
chformal -lower
opt_clean
check -assert
"""
(work/'dut.v').write_text(design)
(work/'monitor.v').write_text(monitor.read_text())


def solve(command, stem, *, gaps=True, change=None):
    script = prelude
    if gaps:
        script = script.replace("-formal -sv", "-formal -DGAPS -sv")
    if change:
        old, new = change
        assert design.count(old) == 1, old
        (work / (stem + ".v")).write_text(design.replace(old, new))
        script = script.replace("read_verilog dut.v", f"read_verilog {stem}.v")
    (work / (stem + ".ys")).write_text(script + command + "\n")
    print(stem, end=" ", flush=True)
    with (work / (stem + ".log")).open("w") as log:
        proc = subprocess.run(
            ["yosys", "-Q", stem + ".ys"], cwd=work, stdout=log,
            stderr=subprocess.STDOUT, timeout=100,
        )
    output = (work / (stem + ".log")).read_text()
    if proc.returncode:
        print(output[-1500:])
        raise RuntimeError(f"échec {stem}")
    return output


for gaps in (True, False):
    verdict = solve(
        "sat -set-assumes -verify -tempinduct -maxsteps 3 -prove-asserts",
        "gaps" if gaps else "continuous", gaps=gaps,
    )
    assert "Induction step proven: SUCCESS!" in verdict
    k = re.findall(r"\[induction step (\d+)\]", verdict)[-1]
    print(f"induction k={k}", flush=True)


def trace(name, length, *, final=None, mutation=None):
    # Le mot de sortie est {32 bits nuls, nombre d'octets - 1, last}.
    # Les 23 cycles de silence initial laissent le premier octet entrer
    # au pas 24 et le SFD être pris au pas 40. Le dernier mot entre en
    # régime établi au pas 16 + 2 * longueur, ou à la date imposée.
    normal = 16 + 2 * length
    terminal = final or normal
    stop = max(terminal + 18, normal + 25)
    holes = "".join(f" -set-at {i} have 0" for i in range(normal, terminal))
    late = "".join(f" -set-at {i} have 0" for i in range(terminal + 1, stop + 1))
    negative = " -falsify -prove interrupted 0" if mutation else ""
    # Couper uniquement les cellules formelles pour lire la trace à entrées fixées.
    # Le fan-in des deux sondes est conservé dans le circuit.
    result = solve(
        "chformal -remove\nopt_clean -purge\ntechmap\nopt -full\nopt_clean -purge\n"
        f"sat -seq {stop} -set have 1 -set ak2 0 -set readq 6"
        f" -set-at {terminal} readq 3{holes}{late} -show signals,interrupted{negative}",
        name, change=mutation,
    )
    if mutation:
        assert "SAT proof finished - model found: FAIL!" in result
    else:
        assert "SAT solving finished - model found:" in result
    names = "sfd word last ok en end abort err und bad".split()
    signals = {signal: [] for signal in names + ["interrupted"]}
    samples = re.findall(r"^\s*(\d+)\s+\\(signals|interrupted)\s+\d+\s+\w+\s+([01]+)$", result, re.M)
    assert len(samples) == 2 * stop, len(samples)
    for step, probe, bits in samples:
        for signal, value in zip(names if probe == "signals" else [probe], bits, strict=True):
            if value == "1":
                signals[signal].append(int(step))
    assert signals["sfd"] == [40]
    assert signals["last"] == [terminal]
    assert len(signals["word"]) == (length + 3) // 4
    assert signals["word"][-1] == terminal
    if mutation:
        assert signals["ok"] and signals["interrupted"][0] > signals["ok"][0]
    else:
        assert not signals["interrupted"]
    print(" ".join(f"{key}={value[0]}" for key, value in signals.items()
                   if value and key not in ["word", "en"]), flush=True)
    return signals


def good(length, final=None):
    record = trace("late" if final else f"frame{length}", length, final=final)
    assert record["ok"] == [record["last"][0] + 16]
    assert record["end"] == [40 + 2 * length]
    assert record["en"] == list(range(25, record["end"][0] + 1))
    assert not any(record[k] for k in ["abort", "err", "und", "bad"])


for length in [94, 114, 134]:
    good(length)
good(94, 221)
starved = trace("starved", 94, final=222)
assert starved["abort"] == [224] and starved["und"] == starved["bad"] == [225]
assert not starved["ok"] and not starved["end"]

# Copies temporaires uniquement. Chaque contre-exemple doit violer précisément
# la continuité d'une trame déjà confirmée aux cycles indiqués.
early = trace("early", 94, final=222, mutation=(
    "assign ok = ((armed & (win == 4'hf)) & (~bad));",
    "assign ok = ((armed & (win == 4'h0)) & (~bad));",
))
assert early["ok"] == [223] and early["abort"] == [224] and early["und"] == [225]
assert not early["bad"] and early["interrupted"][0] == 224
cut = trace("cut", 94, mutation=(
    "assign abort = ((is_hi & (~last)) & (~got));",
    "assign abort = (is_hi && len == 92) | ((is_hi & (~last)) & (~got));",
))
assert cut["ok"] == [220] and cut["abort"] == [224] and cut["und"] == [225]
assert cut["interrupted"][0] == 224
odd = trace("odd", 94, mutation=(
    "assign end_err = ((is_lo & last) & err);",
    "assign end_err = (is_lo & last);",
))
assert odd["ok"] == [220] and odd["err"] == [227] and not odd["und"]
assert odd["interrupted"][0] == 227 and not odd["end"]
