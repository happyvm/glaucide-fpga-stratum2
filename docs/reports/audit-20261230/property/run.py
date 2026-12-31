# SPDX-License-Identifier: Apache-2.0
"""Drive the compiled Glaucide units through a line protocol, without a network."""
from collections import Counter
from dataclasses import astuple
from datetime import date, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys

from hypothesis import example, given, seed, settings, strategies as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from tools.golden.ntpclient import sync

SEED = int(os.environ.get("GLAUCIDE_PBT_SEED", "20261230"))
Q = 1 << 32
MASK = Q**2 - 1
GRACE = Q // 10
LIMIT = 1024 * Q
REFS = (0xC0000263, 0xB70A6091, 0x11111111, 0x22222222)
ORIGIN = date(2000, 1, 1)
PROPS = []
RUNS = Counter()


class Probe:
    """Bound lifetime of allocations retained by the existing simulator bench."""
    def __init__(self, path):
        self.command = [str(path), "--exact", "generated_probe", "--nocapture", "--test-threads=1"]
        self.process = None
        self.count = 0

    def close(self):
        if self.process is not None:
            self.process.stdin.close()
            self.process.stdout.read()
            if self.process.wait(timeout=10):
                raise RuntimeError("Rust probe failed")
            self.process = None

    def ask(self, *steps):
        if self.count % 256 == 0:
            self.close()
        if self.process is None:
            env = dict(os.environ)
            env.pop("GLAUCIDE_COSIM_DIR", None)
            self.process = subprocess.Popen(self.command, text=True, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, env=env)
        data = ";".join(" ".join(map(str, step)) for step in steps)
        self.process.stdin.write(data + "\n")
        self.process.stdin.flush()
        self.count += 1
        for line in self.process.stdout:
            if line.startswith("RESULT "):
                return [tuple(map(int, row.split())) for row in line[7:].split(";")]
        raise RuntimeError(f"probe closed during {data}")


def property_test(n, strategy, *pinned):
    def register(f):
        def check(value):
            RUNS[f.__name__] += 1
            f(value)
        check.__name__ = f.__name__
        check.__qualname__ = f.__name__
        test = given(value=strategy)(check)
        for value in pinned:
            test = example(value=value)(test)
        opts = settings(max_examples=n, deadline=None, database=None, report_multiple_bugs=False)
        PROPS.append((f.__name__, seed(SEED)(opts(test))))
        return f
    return register


def word(bits, *edges):
    high = (1 << bits) - 1
    return st.one_of(st.sampled_from([0, 1, high - 1, high, *edges]), st.integers(0, high))


def near(*centres):
    return st.sampled_from([n + k for n in centres for k in (-1, 0, 1)])


def timestamp(day, sec=0):
    return ((3155673600 + (day - ORIGIN).days * 86400 + sec) * Q) & MASK


def frame(now, selected=None, *, corrected=None, epoch=0, tag=None, lock=1, prec=232, cycles=40):
    fields = [now, epoch, now if corrected is None else corrected, lock, prec, cycles]
    if selected is not None:
        s = selected
        fields.extend([epoch if tag is None else tag, int(s.valid), s.peer, s.stratum,
                       s.leap, s.t4, s.root_delay, s.root_disp, s.delay, s.disp,
                       s.jitter, s.offset & MASK])
    return fields


def status(*events):
    rows = engine.ask([2], *events)
    assert len(rows) == len(events)
    return rows


def valid(t, peer=0, stratum=1, leap=0):
    return sync.Selected(valid=True, peer=peer, stratum=stratum, leap=leap, t4=t)


def expected(s, t, corrected, precision=232):
    model = sync.pop(sync.State(), s, corrected, now=t)
    out, _ = sync.outputs(model, t, True, precision, REFS)
    return tuple(map(int, astuple(out)))


signed64 = st.integers(-(1 << 63), (1 << 63) - 1)
instant = word(64, Q - 1, Q, MASK - GRACE, MASK - LIMIT)
offset = st.one_of(signed64, near(0, 549755814, -549755814, 1000 * Q, -1000 * Q))


@property_test(2000, st.tuples(instant, signed64, offset),
               (MASK, 1, -(1 << 63)), (0, -1, 549755814), (Q, 0, -1000 * Q))
def time_and_servo(case):
    then, delta, theta = case
    got, = engine.ask([0, (then + delta) & MASK, then, theta & MASK])
    want = (max(0, delta), int(abs(theta) > (128 * Q + 500) // 1000),
            int(abs(theta) > 1000 * Q))
    assert got == want, (case, got, want)


terms = st.tuples(word(32, 1 << 31), word(64, Q, 4 * Q), word(34),
                  word(32, 1 << 17), word(64, 2 * Q), word(64, 2 * Q), word(33), word(52))


@property_test(2000, terms, (0, 0, 0, 0, 0, 0, 0, 0),
               (1 << 31, 0, 1, 0, 2 * Q - 1, 1, 0, 0))
def distance(case):
    rdl, delay, floor, rds, disp, jitter, rho, phi = case
    got, = engine.ask([1, *case])
    signed = int.from_bytes(rdl.to_bytes(4, "big"), "big", signed=True)
    half = max(floor, signed * 65536 + delay) // 2
    base = rds * 65536 + disp
    noise = jitter + rho
    want = tuple(min(2 * Q - 1, x) for x in (half, base, noise, half + base + noise + phi))
    assert got == want, (case, got, want)


@st.composite
def samples(draw):
    t = draw(instant)
    since_update = draw(st.one_of(near(0, LIMIT), st.integers(-Q, LIMIT + Q)))
    age = draw(st.one_of(near(0, GRACE, LIMIT), signed64))
    duration = st.one_of(word(64), st.integers(0, 2 * Q))
    return (t, since_update, age, draw(st.integers(0, 3)), draw(st.integers(1, 14)),
            draw(word(8, 128, 224, 232)), draw(word(32, 1 << 31)), draw(word(32)),
            draw(duration), draw(duration), draw(duration), draw(offset), draw(st.integers(0, 1)))


@property_test(1500, samples(),
               (0, LIMIT, 1, 3, 14, 232, 0, 0, 0, 0, 0, 0, 1),
               (0, LIMIT + 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0))
def stable_status(case):
    t, delta, age, peer, level, pr, rd, ds, delay, disp, jitter, off, epoch = case
    s = sync.Selected(valid=True, peer=peer, stratum=level, t4=(t - age) & MASK,
                      root_delay=rd, root_disp=ds, delay=delay, disp=disp,
                      jitter=jitter, offset=off)
    corrected = (t - delta) & MASK
    got, = status(frame(t, s, epoch=epoch, corrected=corrected, prec=pr))
    want = expected(s, t, corrected, pr)
    assert got == want, (case, got, want)


# Sample the last and penultimate day of each month, plus the following day.
@st.composite
def calendar(draw):
    month = draw(st.integers(1, 1632))
    edge = date(2000 + month // 12, 1 + month % 12, 1)
    return ((edge - ORIGIN).days, draw(st.integers(-172800, 1)), draw(st.integers(1, 2)))


def march(year):
    return (date(year, 3, 1) - ORIGIN).days


@property_test(1000, calendar(), (march(2100), -86400, 1), (march(2036), -1, 2),
               (march(2000), -86401, 1))
def leap_calendar(case):
    days, sec, vote = case
    t = timestamp(ORIGIN + timedelta(days=days), sec)
    got, = status(frame(t, valid(t, leap=vote)))
    want = vote if -86400 <= sec < 0 else 0
    assert got[:2] == (1, 2) and got[-1] == want, (case, got, want)


@st.composite
def gaps(draw):
    end = draw(st.one_of(near(GRACE), st.integers(0, 2 * GRACE)))
    repeats = draw(st.lists(st.integers(0, min(end, GRACE - 1)), max_size=5))
    return draw(instant), sorted(repeats), end, draw(st.integers(0, 1))


@property_test(600, gaps(), (MASK - GRACE // 2, [1, GRACE - 1], GRACE, 1))
def selection_grace(case):
    t, repeats, end, epoch = case
    def step(dt, selection):
        return frame((t + dt) & MASK, selection, corrected=t, epoch=epoch, cycles=9)
    last = (t + end) & MASK
    events = [step(0, valid(t)), step(0, sync.Selected())]
    events += [step(dt, sync.Selected()) for dt in repeats]
    events += [step(end, None), frame(last, valid(last, peer=1), epoch=epoch)]
    trace = status(*events)
    assert all(r[:3] == (1, 2, REFS[0]) for r in trace[:-2]), (case, trace)
    assert trace[-2][:2] == ((1, 2) if end < GRACE else (0, 16)), (case, trace)
    assert trace[-1][:3] == (1, 2, REFS[1]), (case, trace)


@property_test(500, st.tuples(instant, st.integers(0, 1), st.integers(1, 14),
                              st.integers(1, Q * 3600)), (MASK, 0, 1, 1))
def epoch_change(case):
    t, epoch, level, amount = case
    after = (t + amount) & MASK
    other = 1 - epoch
    trace = status(frame(t, valid(t, stratum=level), epoch=epoch),
                   frame(after, None, epoch=other),
                   frame(after, valid(t, peer=1), epoch=other, tag=epoch),
                   frame(after, valid(after, peer=2), epoch=other),
                   frame(after, valid(t, peer=1), epoch=other, tag=epoch))
    want = [(1, level + 1, REFS[0]), (0, 16, REFS[0]), (0, 16, REFS[0]),
            (1, 2, REFS[2]), (1, 2, REFS[2])]
    assert [r[:3] for r in trace] == want, (case, trace, want)


def vote_trace(case):
    days, sec, a, b, level = case
    t = timestamp(ORIGIN + timedelta(days=days), sec)
    first, last = valid(t, 0, 1, a), valid(t, 1, level, b)
    trace = status(frame(t, first), frame(t, last, cycles=0),
                   *(frame(t, cycles=1) for _ in range(8)))
    return trace, expected(first, t, t), expected(last, t, t)


@st.composite
def vote_changes(draw):
    days = draw(st.integers(1, 1632))
    boundary = date(2000 + days // 12, days % 12 + 1, 1)
    a, b = draw(st.sampled_from([(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)]))
    return (boundary - ORIGIN).days, draw(st.integers(-86400, -1)), a, b, draw(st.integers(1, 14))


@property_test(300, vote_changes())
def atomic_vote(case):
    trace, old, new = vote_trace(case)
    assert trace[0] == old and trace[-1] == new, (case, trace, old, new)
    mixed = [i for i, row in enumerate(trace[1:]) if row not in (old, new)]
    assert not mixed, (case, mixed, trace, old, new)


@property_test(300, vote_changes())
def vote_control(case):
    days, sec, a, b, level = case
    for control in ((days, sec, a, a, level), (days - 5, sec, a, b, level)):
        trace, old, new = vote_trace(control)
        assert old != new and old[-1] == new[-1], (control, old, new)
        assert trace[0] == old and trace[-1] == new, (control, trace)
        assert all(row in (old, new) for row in trace), (control, trace)


def withdrawal_trace(case, pending, lose_lock):
    days, sec, vote, epoch = case
    t = timestamp(ORIGIN + timedelta(days=days), sec)
    selected = valid(t, leap=vote)
    start = [frame(t, selected, epoch=epoch)]
    if pending:
        start.append(frame(t, sync.Selected(), epoch=epoch))
    start.append(frame((t + GRACE - 1) & MASK, corrected=t, epoch=epoch, cycles=8))
    # Stay on the same UTC second. Advance a single tick or drop servo lock.
    now = (t + GRACE - int(lose_lock)) & MASK
    edge = frame(now, corrected=t, epoch=epoch, lock=int(not lose_lock), cycles=1)
    trace = status(*start, *([edge] * 8))
    # Track alarm, stratum, RefID and LI. Ordinary ageing of the roots is allowed.
    return [(s[0], s[1], s[2], s[6]) for s in trace[len(start) - 1:]]


def check_withdrawal(case, pending, lose_lock):
    trace = withdrawal_trace(case, pending, lose_lock)
    before = (1, 2, REFS[0], case[2])
    after = (0, 16, REFS[0], 3) if pending or lose_lock else before
    assert trace[0] == before and trace[-1] == after, (case, trace)
    mixed = [i for i, row in enumerate(trace[1:], 1) if row not in (before, after)]
    assert not mixed, (case, mixed, trace)


withdrawals = st.tuples(st.sampled_from([march(2036), march(2100), march(2000)]),
                        st.integers(-86400, -1), st.integers(1, 2), st.integers(0, 1))


@property_test(300, withdrawals)
def no_pending_control(case):
    check_withdrawal(case, False, False)
    check_withdrawal(case, False, True)


@property_test(300, withdrawals)
def grace_expiry_vote(case):
    check_withdrawal(case, True, False)


@property_test(300, withdrawals)
def grace_lock_vote(case):
    check_withdrawal(case, True, True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Python assertions must be enabled")
    engine = Probe(Path(sys.argv[1]).resolve())
    if sys.argv[2:] == ["--replay"]:
        cases = json.loads((HERE / "examples.json").read_text())
        checks = [(name, lambda name=name: globals()[name](cases[name])) for name in cases]
    elif len(sys.argv) == 2:
        print("SEED", SEED, flush=True)
        checks = PROPS
    else:
        raise SystemExit("usage: run.py PROBE [--replay]")
    failed = []
    try:
        for name, run in checks:
            try:
                run()
            except AssertionError as error:
                failed.append(name)
                print("FAIL", name, json.dumps(error.args), flush=True)
            else:
                print("PASS", name, RUNS[name] or 1, flush=True)
    finally:
        engine.close()
    if failed:
        raise SystemExit(1)
