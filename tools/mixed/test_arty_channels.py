# SPDX-License-Identifier: Apache-2.0
"""MII oracle regression tests. Run with python3 -m unittest discover tools/mixed."""
from ipaddress import IPv4Address
import unittest

from tools.golden import csum, eth, ipv4, ntp, udp
from tools.mixed import check_arty_channels as mii

LOCAL = IPv4Address("192.168.0.250").packed
PEERS = tuple(mii.FRENCH_UPSTREAMS)


def polls(peers, sport=49152):
    trace = []
    for peer in peers:
        dst = IPv4Address(peer).packed
        segment = udp.UdpDatagram(sport, 123, ntp.NtpPacket(mode=3).build()).build(LOCAL, dst)
        ip = ipv4.IPv4Packet(LOCAL, dst, ipv4.PROTO_UDP, segment)
        frame = eth.EthFrame(mii.CLIENT, mii.BOARD, eth.ETHERTYPE_IPV4, ip.build())
        start = trace[-1][0] + 25 if trace else 0
        for i, byte in enumerate(mii.PREAMBLE + csum.append_fcs(frame.build())):
            trace.extend([(start + 2 * i, byte & 15), (start + 2 * i + 1, byte >> 4)])
    return trace


class FrenchPolls(unittest.TestCase):
    def test_one_poll_per_peer_in_any_order(self):
        trace = polls(reversed(PEERS))
        mii.check_french_polls(trace, trace, LOCAL)

    def test_same_wrong_destinations_in_both_modes(self):
        for peers in [("193.171.23.163",), ("192.0.2.123", *PEERS[1:]),
                      PEERS[:-1], PEERS + PEERS[:1]]:
            with self.subTest(peers=peers):
                trace = polls(peers)
                with self.assertRaisesRegex(ValueError, "full: missing .*compact: missing"):
                    mii.check_french_polls(trace, trace, LOCAL)

    def test_missing_peer_is_reported_in_the_affected_mode(self):
        complete, partial = polls(PEERS), polls(PEERS[:-1])
        for mode, full, packed in [("full", partial, complete), ("compact", complete, partial)]:
            with self.assertRaisesRegex(ValueError, f"{mode}: missing") as error:
                mii.check_french_polls(full, packed, LOCAL)
            self.assertEqual(str(error.exception).count(PEERS[-1]), 1)

    def test_cycle_identity_and_ephemeral_ports(self):
        trace = polls(PEERS)
        with self.assertRaisesRegex(ValueError, "TX cycle"):
            mii.check_french_polls(trace, [(cycle + 1, data) for cycle, data in trace], LOCAL)
        symmetric = polls(PEERS, sport=123)
        with self.assertRaisesRegex(ValueError, "unexpected French upstream poll"):
            mii.check_french_polls(symmetric, symmetric, LOCAL)
