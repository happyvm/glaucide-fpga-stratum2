"""Reference model of rtl/src/sync_state.rs (task T4.6), standard library only.

Pure functions of the last usable `Selected`, the clock and the servo flag;
the formulas and roundings are those of the module header of sync_state.rs
(RFC 5905 sections 7.3 and 11). Times are integers in 32.32 seconds, root
delay / dispersion in 16.16.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Optional

PHI_Q32 = 64425                 # 15 ppm in 2^-32 s per second (rtl/src/ntp_types.rs)
MIN_INCREMENT_Q32 = ((1 << 32) + 199) // 200  # Figure 6, 5 ms rounded up
SYNC_TIMEOUT_S = 1024
SYNC_TIMEOUT_Q32 = SYNC_TIMEOUT_S << 32
SELECTION_GRACE_Q32 = (1 << 32) // 10
MAX_SRC_STRATUM = 14
M32 = 0xFFFFFFFF
M64 = (1 << 64) - 1


@dataclass(frozen=True)
class Selected:
    valid: bool = False
    peer: int = 0
    jitter: int = 0
    stratum: int = 0
    root_delay: int = 0
    root_disp: int = 0
    delay: int = 0
    disp: int = 0
    t4: int = 0
    offset: int = 0            # signed 32.32, optionally packed into 64 bits
    leap: int = 0


@dataclass(frozen=True)
class State:
    """The last usable Selected and the servo's last correction time."""
    v: bool = False
    sel: Selected = Selected()
    upd: int = 0
    selection_lost_at: Optional[int] = None
    ref_id: int = 0       # held outputs while unsynchronised
    ref_ts: int = 0
    root_delay: int = 0
    root_disp: int = 0


@dataclass(frozen=True)
class Out:
    synced: bool
    stratum: int
    ref_id: int
    ref_ts: int
    root_delay: int
    root_disp: int
    leap: int


def sat32(x: int) -> int:
    return min(x, M32)


def ceil16(x: int) -> int:
    """32.32 to 16.16, rounding up."""
    return (x + 0xFFFF) >> 16


def ceil48(x: int) -> int:
    """2^-64 s to 16.16, rounding up."""
    return (x + (1 << 48) - 1) >> 48


def prec_floor(pr: int) -> int:
    """2^precision in 32.32; `pr` is the signed log2 as an 8-bit two's complement."""
    p = pr - 256 if pr & 0x80 else pr
    if p >= 0:
        return 1 << 32
    if p < -32:
        return 1
    return 1 << (32 + p)


def usable(sel: Selected) -> bool:
    return sel.valid and 1 <= sel.stratum <= MAX_SRC_STRATUM


def pop(state: State, sel: Selected, corrected_at: int, now=None, servo_synced=True) -> State:
    """Sample the servo's correction time separately from the peer statistics."""
    now = corrected_at if now is None else now
    if not usable(sel):
        empty = not sel.valid and sel.stratum == 0
        if empty and servo_synced and fresh(state, now):
            if state.v:
                return replace(state, v=False, selection_lost_at=now)
            if (state.selection_lost_at is not None
                    and elapsed(now, state.selection_lost_at) < SELECTION_GRACE_Q32):
                return state
        return replace(state, v=False, selection_lost_at=None)
    return replace(state, v=True, sel=sel, upd=corrected_at, selection_lost_at=None)


def elapsed(now: int, then: int) -> int:
    delta = (now - then) & M64
    return 0 if delta >> 63 else delta


def fresh(state: State, now: int) -> bool:
    return elapsed(now, state.upd) <= SYNC_TIMEOUT_Q32


def root_delay_of(sel: Selected) -> int:
    signed = (sel.root_delay ^ 0x80000000) - 0x80000000
    return min(signed + ceil16(sel.delay), 0x7FFFFFFF) & 0xFFFFFFFF


def root_disp_of(sel: Selected, now: int, precision: int) -> int:
    age = elapsed(now, sel.t4)
    j = max(sel.jitter, prec_floor(precision))
    # RFC 5905 Figure 25. Apply the local minimum before continuous
    # ageing. Round only the final sum when forming the wire field.
    theta = ((sel.offset + (1 << 63)) & M64) - (1 << 63)
    increment = max(MIN_INCREMENT_Q32, sel.disp + j + abs(theta))
    total = (increment << 32) + PHI_Q32 * age   # units of 2^-64 s
    return sat32(sel.root_disp + sat32(ceil48(total)))


def leap_window(now: int) -> bool:
    seconds = (now >> 32) & M32
    date = datetime(2000, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=(seconds - 3155673600) & M32)
    return (date + timedelta(days=1)).month != date.month


def outputs(state: State, now: int, servo_synced: bool, precision: int, peer_refs) -> (Out, State):
    """Steady-state outputs and the new held values (ref_id, ref_ts, roots)."""
    discipline_ok = servo_synced and fresh(state, now)
    if state.selection_lost_at is not None and (
            not discipline_ok or elapsed(now, state.selection_lost_at) >= SELECTION_GRACE_Q32):
        state = replace(state, selection_lost_at=None)
    ok = (state.v or state.selection_lost_at is not None) and discipline_ok
    if ok:
        s = state.sel
        held = replace(state, ref_id=peer_refs[s.peer], ref_ts=(state.upd & ~M32 & M64) or 1,
                       root_delay=root_delay_of(s),
                       root_disp=root_disp_of(s, now, precision))
        return Out(True, s.stratum + 1, held.ref_id, held.ref_ts, held.root_delay,
                   held.root_disp, s.leap if s.leap in (1, 2) and leap_window(now) else 0), held
    return Out(False, 16, state.ref_id, state.ref_ts, state.root_delay,
               state.root_disp, 3), state
