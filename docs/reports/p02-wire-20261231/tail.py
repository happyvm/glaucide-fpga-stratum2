# SPDX-License-Identifier: Apache-2.0
"""Reuse the actual MII tail proof with only the sticky mute lemma."""

import subprocess
import sys
from pathlib import Path

from store import once

DRIVER = Path(__file__).resolve().parents[1] / "tx-expiry-20261230/store/replay.py"


def tail(top, work):
    subprocess.run(
        [
            sys.executable,
            str(DRIVER),
            str(top.resolve()),
            str(work.resolve()),
            "--only",
            "tail",
        ],
        check=True,
    )
    relaxed = work / "sticky"
    relaxed.mkdir()
    original = work / "tail"
    script = (original / "prove.py").read_text().split("def trace(")[0]
    script = once(script, "for gaps in (True, False):", "for gaps in (False,):")
    monitor = (original / "monitor.v").read_text()
    for old, new in [
        (
            "// Contrat prouvé sur les deux horloges par cross.svh.",
            "// Persistence proved in mute.svh on independent clocks.",
        ),
        ("assume(advance!=4 || mute==silenced);", ""),
        ("if (tx_en && !debt && m_len > 1 && mute) assert(!pins_en);", ""),
        ("if (ok) tail_silent<=mute;", "if (ok) tail_silent<=m_muted;"),
        ("advance==4 && m_muted==silenced", "advance==4 && (!m_muted || silenced)"),
        ("assert(m_muted==silenced);", "assert(!m_muted || silenced);"),
        ("assert(mute==m_muted);", "assert(!real_ok || (!m_muted && !silenced));"),
        ("assert(real_ok==!m_muted);", "assert(real_ok==!mute);"),
        ("assert(real_bad==m_muted);", "assert(real_bad==mute);"),
    ]:
        monitor = once(monitor, old, new)
    (relaxed / "monitor.v").write_text(monitor)
    (relaxed / "prove.py").write_text(script)
    subprocess.run(
        [
            sys.executable,
            str(relaxed / "prove.py"),
            str(top.resolve()),
            str(relaxed / "work"),
        ],
        check=True,
    )
    log = (relaxed / "work/continuous.log").read_text()
    if "Induction step proven: SUCCESS!" not in log:
        raise ValueError("missing tail induction")
    print(
        "sticky tail assertions",
        log.rsplit("Setting up time step ", 1)[1].count("Import proof for assert"),
    )
