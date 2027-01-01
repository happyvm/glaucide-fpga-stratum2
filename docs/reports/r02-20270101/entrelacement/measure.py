#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the intercalary second on the full MII and the two-way cache."""

import csv
import sys
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "s01-access-20270101"))
from cases import signature


def main(folder):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    compact, sfd = (
        [
            l.split()
            for l in (folder / (v + ".log")).read_text().splitlines()
            if not l.startswith("- ")
        ]
        for v in ["compact", "sfd"]
    )
    assert compact == sfd

    def rows(label):
        return [v[1:] for v in compact if v[0] == label]

    assert len(rows("STEP")) == 1 and int(rows("STEP")[0][1], 16) == (1 << 96) - (
        1 << 64
    )
    assert len(rows("RESULT")) == 1 and rows("RESULT")[0][0] == "1"
    dec, pairs, stamps, saved = map(rows, ("DEC", "PAIR", "STAMP", "SAVE"))
    assert len(saved) == 4 and len(dec) == len(pairs) == len(stamps) == 8
    packets = []
    for tm, hexdata in rows("WIRE"):
        frame = bytes.fromhex(hexdata)
        assert frame[:8] == bytes.fromhex("55" * 7 + "d5")
        assert crc32(frame[8:-4]) == int.from_bytes(frame[-4:], "little")
        if frame[20:22] != b"\x08\x06":
            packets.append((int(tm), frame[8:-4]))
    assert len(packets) == 8
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "mode",
            "phase",
            "port",
            "slot",
            "rx_t2",
            "sent_t3",
            "confirmed_t3",
            "sfd_ns",
            "li",
            "stratum",
            "saved",
            "consumed",
        ]
    )
    for j, ((tm, raw), d, p, stamp) in enumerate(
        zip(packets, dec, pairs, stamps, strict=True)
    ):
        late = j >= 4
        six = j % 2 == 1
        signed = j % 4 >= 2
        assert raw[12:14].hex() == ("86dd" if six else "0800")
        pkt = raw[62 if six else 42 :]
        assert len(pkt) == (68 if signed else 48)
        assert pkt[48:] == signature(pkt[:48], int(signed))
        assert pkt[0] & 7 == 4
        assert (pkt[0] >> 6, pkt[1]) == ((3, 16) if late else (1, 2))
        assert d[3] == p[1] == stamp[2][:16] and p[1] != p[2]
        assert pkt[32:48].hex() == p[1] + p[2]
        assert int(stamp[1]) == 2048 + int(d[2])
        assert int(d[0]) < int(p[0]) < tm < int(stamp[0])
        assert d[6:] == (
            ["1", "0", "0", "0", "0"] if late else ["0", "1", "1", "0", "0"]
        )
        if late:
            assert d[1:4] == dec[j - 4][1:4] and p[1:] == pairs[j - 4][1:]
            assert d[5] == dec[3][3]
            assert tm - packets[j - 4][0] == 10**9
        else:
            assert saved[j][1:] == d[2:4]
        out.writerow(
            [
                ("signed" if signed else "plain") + ("6" if six else "4"),
                j // 4,
                d[1],
                d[2],
                p[1],
                p[2],
                stamp[2][16:],
                tm,
                pkt[0] >> 6,
                pkt[1],
                int(not late),
                d[9],
            ]
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
