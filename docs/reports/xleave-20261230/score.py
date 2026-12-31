# SPDX-License-Identifier: Apache-2.0
"""Independent wire and history checks for the split MII bench in watch.sv.

One service interval, complete MII bursts, fixed IPv4/IPv6 headers, NTP
payloads of 48 or 68 bytes. The driver checks scenario-specific counts,
IP and UDP checksums, and CMAC. No stimulus, network or RTL dependencies.
"""
from collections import defaultdict
from dataclasses import dataclass
from zlib import crc32

MASK = (1 << 64) - 1
PREAMBLE = b"\x55" * 7 + b"\xd5"


def _events(lines):
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    events = defaultdict(list)
    for line in lines:
        if line.startswith(("ERROR:", "FATAL:")):
            raise ValueError(line)
        if line.startswith("X02 "):
            _, kind, t, *fields = line.split()
            events[kind].append((int(t), *(int(x, 16) for x in fields)))
    assert len(events["BOOT"]) == len(events["FINAL"]) == 1, "incomplete X02 trace"
    return events


def _wire(rows, tx):
    """Recover SFD position and launch time from the MII pins alone."""
    data = []
    end = None
    for t, symbol in rows:
        if symbol & 16:
            if not data:
                start = t
                assert end is None or t >= end + 24 * 40, ("IFG", t)
            assert t == start + 40 * len(data), ("gap", t)
            assert (symbol >> 5) == int(tx and len(data) == 15), ("SFD strobe", t)
            data.append(symbol & 15)
        else:
            assert data and t == start + 40 * len(data) and not symbol >> 5
            assert len(data) % 2 == 0
            raw = bytes(lo | (hi << 4) for lo, hi in zip(data[::2], data[1::2]))
            assert raw.startswith(PREAMBLE), ("preamble", t)
            frame = raw[8:]
            assert 64 <= len(frame) <= 1518
            assert crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little"), ("FCS", t)
            end = t
            yield start + 15 * 40, end, frame
            data.clear()
    assert not data, "missing end of MII burst"


def _packets(rows, store):
    """Reassemble accepted words before the TX store or at the server."""
    buf = bytearray()
    for t, word, *flags in rows:
        keep, last, error = (word >> 2) & 15, bool(word & 2), bool(word & 1)
        assert keep in (8, 12, 14, 15) and (last or (keep == 15 and not error))
        if store:
            assert flags == [1 if error else 2 if last else 0], ("commit/rewind", t)
        buf.extend((word >> 6).to_bytes(4, "big")[:keep.bit_count()])
        if last:
            yield t, bytes(buf), error
            buf.clear()
    assert not buf, "unfinished input packet"


def _int(buf):
    return int.from_bytes(buf, "big")


def _slot(v6, peer, key):
    if key:
        assert 1 <= key <= 1024
        return 1024 + key - 1
    fold = 0
    for offset in range(0, 128, 16):
        fold ^= (peer >> offset) & 65535
    return (fold & 1023) ^ (fold >> 10) ^ (0x2d5 if v6 else 0)


@dataclass(frozen=True)
class Packet:
    v6: int
    src: int
    dst: int
    sport: int
    dport: int
    body: bytes

    @property
    def key(self):
        return _int(self.body[48:52])

    @property
    def mode(self):
        return self.body[0] & 7

    @property
    def times(self):
        return tuple(_int(self.body[i:i + 8]) for i in (24, 32, 40))

    def identity(self):
        # A query always carries the public IP index, even with authentication.
        if self.mode == 3:
            return 1, _slot(self.v6, self.dst, 0), self.times[2]
        if self.body[1] == 0:
            return 0, 0, 0
        return 0, _slot(self.v6, self.dst, self.key), self.times[1]


def _ntp(frame):
    ip = frame[14:-4]
    kind = _int(frame[12:14])
    if kind == 0x0800 and ip[9] == 17:
        assert ip[0] == 0x45
        src, dst, udp = ip[12:16], ip[16:20], ip[20:]
    elif kind == 0x86dd and ip[6] == 17:
        src, dst, udp = ip[8:24], ip[24:40], ip[40:]
    else:
        return None
    sport, dport, size = (_int(udp[i:i + 2]) for i in (0, 2, 4))
    if 123 not in (sport, dport):
        return None
    assert size in (56, 76) and len(udp) == size
    p = Packet(int(kind == 0x86dd), _int(src), _int(dst), sport, dport, udp[8:])
    assert (p.mode == 3 and dport == 123) or (p.mode == 4 and sport == 123)
    assert (p.key != 0) == (size == 76)
    return p


@dataclass
class Reply:
    packet: Packet
    commit: int
    sfd: int
    end: int
    net: int
    stamp: int
    recorded: bool

    @property
    def cookie(self):
        return self.packet.times[1]

    @property
    def pair(self):
        return (self.cookie << 64) | self.stamp


def _transport(events, stats):
    """For every frame check pin bytes, commit order and all 140 event bits."""
    packets = list(_packets(events["WORD"], True))
    good = [(t, frame) for t, frame, err in packets if not err]
    stats["rewinds"] = len(packets) - len(good)
    frames = list(_wire(events["TX"], True))
    n = len(frames)
    assert n and len(good) == n, ("wire/commit", n, len(good))
    for stage in "COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK".split():
        assert len(events[stage]) == n, (stage, len(events[stage]), n)
    (_, wr, rd, active), = events["FINAL"]
    assert wr == rd == n % 128 and not active, ("drain", wr, rd, active)
    (boot,), = events["BOOT"]

    def third_sys(t):
        # A simultaneous SYS edge sees the previous value of the TX toggle.
        return t + 30 - ((t - boot) % 10)

    stats["frames"] = n
    capture, ok_lead, net_lead = [], [], []
    replies = []
    for i, (sfd, end, frame) in enumerate(frames):
        packet = _ntp(frame)
        client, slot, cookie = packet.identity() if packet else (0, 0, 0)
        prefix = (client << 75) | (slot << 64) | cookie
        commit, wp, queued = events["COMMIT"][i]
        assert good[i] == (commit, frame), ("committed bytes", i)
        assert wp == i % 128 and queued == prefix, ("commit identity", i)
        start, = events["START"][i]
        last, = events["LAST"][i]
        take, = events["TAKE"][i]
        cap, acc, fast, corrected = events["CAP"][i]
        ok, win = events["OK"][i]
        retire, rp, head, captured = events["RETIRE"][i]
        assert commit < start < sfd and take == sfd + 40, ("SFD position", i)
        assert cap == third_sys(take) and acc == fast, ("capture edge", i)
        stamp = (acc - 258) & MASK
        assert stamp == corrected == captured, ("SFD timestamp", i)
        capture.append(cap - sfd)
        assert take < last < end and ok == last + 16 * 40 and win == 15, ("resolution", i)
        assert retire == third_sys(ok) and rp == i % 128 and head == prefix, ("retire", i)
        event = (prefix << 64) | stamp
        send, sent = events["SEND"][i]
        launch, published = events["LAUNCH"][i]
        accept, accepted = events["ACCEPT"][i]
        ack, acknowledged = events["ACK"][i]
        net, received, tx_stamp, tag, status = events["NET"][i]
        assert retire < send < launch < accept < ack and net == accept + 20
        assert sent == published == accepted == acknowledged == received == event, ("event", i)
        assert tag == ((1 - client) << 11) | slot and tx_stamp == event & ((1 << 128) - 1)
        recorded = not client and cookie != 0 and not (status & 1)
        assert status >> 1 == 12 | (client << 1) | int(recorded), ("network demux", i)
        if packet and packet.mode == 4:
            replies.append(Reply(packet, commit, sfd, end, net, stamp, recorded))
            ok_lead.append(end - ok)
            net_lead.append(end - net)
        else:
            stats["client" if client else "control"] += 1
    # Retirements take effect together with any simultaneous commits.
    occupancy = defaultdict(int)
    for name, delta in (("COMMIT", 1), ("RETIRE", -1)):
        for t, *_ in events[name]:
            occupancy[t] += delta
    pending = 0
    for t in sorted(occupancy):
        pending += occupancy[t]
        assert 0 <= pending <= 64
        stats["max_pending"] = max(stats["max_pending"], pending)
    assert not pending
    stats.update(server=len(replies), min_capture_ns=min(capture), max_capture_ns=max(capture),
                 max_ok_lead_ns=max(ok_lead, default=0), max_net_lead_ns=max(net_lead, default=0))
    return replies


def _row(entry, context, peer, t, bank):
    assert (context >> 65) == int(entry is not None), (bank, "valid", t)
    if entry is not None:
        expected = (1 << 65) | (entry.packet.v6 << 64) | entry.cookie
        assert context == expected and peer == entry.packet.dst, (bank, "context", t)


def _history(events, replies, stats, *, distinct_kod=False):
    """Model the two cache ways from already verified wire exchanges.

    Each entry names one particular earlier frame, never just a cookie value.
    A synchronous lookup sees only writes strictly before the prior net edge.
    """
    incoming = []
    for _, end, frame in _wire(events["RX"], False):
        packet = _ntp(frame)
        if packet and packet.mode == 3:
            incoming.append((end, packet))
    assert incoming and len(incoming) == len(events["DEC"]) == len(events["ROW"]), "request count"
    main, old = {}, {}
    updates = defaultdict(list)
    for reply in replies:
        if reply.recorded:
            updates[reply.packet.identity()[1]].append(reply)

    def publication(t, slot):
        return next((r for r in reversed(updates[slot]) if r.net < t - 20), None)

    def check_primary(t, slot, context, peer, pair):
        entry = main.get(slot)
        _row(entry, context, peer, t, "main")
        receipt = publication(t, slot)
        assert pair == (receipt.pair if receipt else 0), ("confirmation RAM", t)
        return entry is not None and receipt is entry and entry.stamp != 0

    outputs = list(_packets(events["OUT"], False))
    assert len(outputs) == len(events["END"]) == len(events["T3"]), "output count"
    cancels = {t for t, in events["CANCEL"]}
    consumed = set()
    j = k = 0
    for i, decision in enumerate(events["DEC"]):
        t, v6, src, dst, port, rx, cookie, client_rx, nonce, key, slot, flags = decision
        match = [r for r in incoming if r[0] < t and
                 r[1] == Packet(v6, src, dst, port, 123, r[1].body) and
                 r[1].times == (cookie, client_rx, nonce) and r[1].key == key]
        assert len(match) == 1, ("request identity", i)
        incoming.remove(match[0])
        assert slot == _slot(v6, src, key), ("request slot", i)
        rt, ctx, peer, stamps, old_ctx, old_peer, old_tx = events["ROW"][i]
        assert rt == t
        confirmed = check_primary(t, slot, ctx, peer, stamps)
        secondary = old.get(slot)
        _row(secondary, old_ctx, old_peer, t, "old")
        if secondary:
            assert old_tx == secondary.stamp, ("promoted timestamp", i)

        def matches(entry):
            return entry is not None and (entry.packet.v6, entry.packet.dst, entry.packet.key,
                                          entry.cookie) == (v6, src, key, cookie)

        newest = confirmed and matches(main.get(slot))
        older = matches(secondary)
        assert not (newest and older)
        assert bool(flags & 4) == newest and bool(flags & 2) == older, ("way compare", i)
        used = bool(flags & 8)
        prior = None
        if used:
            assert (flags & 49) == 32 and (newest or older), ("unconfirmed hit", i)
            prior = (old if older else main).pop(slot)
            assert prior.end < t and prior.net < t - 20 and prior.commit not in consumed
            assert not any(prior.commit <= step <= t for step, in events["EPOCH"])
            assert 0 < (rx - cookie) & MASK < (2048 << 32)
            assert cookie and client_rx not in (0, nonce) and prior.stamp not in (0, rx)
            consumed.add(prior.commit)
            stats["hits"] += 1
            stats["old_hits" if older else "main_hits"] += 1

        if not flags & 48:
            continue
        if t + 20 in cancels:
            cancels.remove(t + 20)
            continue
        t3_time, t3, selected, usage = events["T3"][j]
        end, payload, abort = outputs[j]
        terminal, index, state, ctx, peer, stamps = events["END"][j]
        j += 1
        assert t < t3_time < terminal == end and index == slot and bool(state & 4) == abort
        assert usage == ((int(used) << 1) | int(used and older))
        origin, receive, transmit = (_int(payload[x:x + 8]) for x in (24, 32, 40))
        assert origin == (client_rx if used else nonce)
        if flags & 16:
            if distinct_kod:
                assert receive == ((nonce & ~3) | 2) and transmit == (nonce | 3)
            else:
                assert receive == transmit == nonce
        else:
            assert receive == rx
        assert transmit == t3, ("T3 output words", i)
        if used:
            assert t3 == selected == prior.stamp, ("historical SFD", i, prior.sfd)
        save, promote = bool(state & 2), bool(state & 1)
        confirmed = check_primary(end, slot, ctx, peer, stamps)
        assert promote == (save and confirmed), ("promotion", i)
        if abort:
            assert not save
            continue
        reply = replies[k]
        k += 1
        assert end < reply.commit and reply.packet == Packet(v6, dst, src, 123, port, payload)
        assert reply.packet.key == key and reply.packet.times[2] == t3, ("wire T3", i)
        if promote:
            old[slot] = main[slot]
            stats["promotions"] += 1
        if save:
            assert flags & 32 and rx and not flags & 1
            main[slot] = reply
            stats["saves"] += 1
    assert not incoming and not cancels and j == len(outputs) and k == len(replies)
    assert sum(err for _, _, err in outputs) == stats["rewinds"]


def verify(lines):
    """Return consistency and timing metrics. Require expected hit counts in the driver."""
    events = _events(lines)
    stats = dict.fromkeys(("frames", "server", "client", "control", "hits", "main_hits",
                           "old_hits", "promotions", "saves", "rewinds", "max_pending",
                           "max_ok_lead_ns", "max_net_lead_ns", "min_capture_ns", "max_capture_ns"), 0)
    replies = _transport(events, stats)
    _history(events, replies, stats)
    return stats
