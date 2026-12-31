# SPDX-License-Identifier: Apache-2.0
"""Alternative link-local upstream for the signed poll bench."""
from ipaddress import ip_address


def address(rtl, unique):
    # Only update the configured endpoint in slot zero. Every other slot
    # retains its address, family and timing configuration.
    addr = int(ip_address('82.65.124.136'))
    new = int(ip_address('fe80::99'))
    rtl = unique(rtl, f"  assign up0_addr = 128'b{addr:0128b};",
                 f"  assign up0_addr = 128'b{new:0128b};")
    return unique(rtl, '  assign up0_v6 = 0;', '  assign up0_v6 = 1;')


def configure(src, tb, unique):
    # Replace the two ARP-specific parts of the existing MII bench.
    src = unique(src, "UP = ip_address('82.65.124.136').packed",
                 "UP = ip_address('fe80::99').packed\nfrom tools.golden import ipv6")
    first = src.index('        reply = arp.ArpPacket(')
    last = src.index('\n\ndef stimulus', first)
    src = src[:first] + '''        send(stream, eth.ETHERTYPE_IPV6, advertisement())


def advertisement():
    dst = replay.HOSTS[6][1]
    packet = icmpv6.NeighborAdvertisement(UP, options=[(icmpv6.OPT_TLLA, CLIENT)])
    return ipv6.IPv6Packet(UP, dst, 58, packet.build(UP, dst), hop_limit=255).build()
''' + src[last:]
    first = src.index('    # Match the ARP request')
    last = src.index('    records = {}', first)
    src = src[:first] + '''    addr = replay.HOSTS[6][1]
    group = ipv6.solicited_node(UP)
    ns = icmpv6.NeighborSolicitation(UP, [(icmpv6.OPT_SLLA, BOARD)])
    packet = ipv6.IPv6Packet(addr, group, 58, ns.build(addr, group), hop_limit=255).build()
    assert pins[0][2][:-4] == eth.EthFrame(ipv6.multicast_mac(group), BOARD,
                                           eth.ETHERTYPE_IPV6, packet).build()
    assert rx[0][2][:-4] == eth.EthFrame(BOARD, CLIENT, eth.ETHERTYPE_IPV6, advertisement()).build()
''' + src[last:]
    src = unique(src, '== (4, replay.HOSTS[4][1], UP)', '== (6, replay.HOSTS[6][1], UP)')
    tb = tb.replace('dut.core.uarb4.t1', 'dut.core.uarb6.t1').replace(
        'dut.core.uarb4.poll', 'dut.core.uarb6.poll').replace(
        'dut.core.client.send_q4', 'dut.core.client.send_q6')
    tb = unique(tb, '    queued_q<=dut.core.lat.queued;', '''    queued_q<=dut.core.lat.queued;
    if (dut.core.udp6_tx.take_r)
      $display("COL UDP6 %0d %d",$time,dut.core.udp6_tx.req_data[31:16]);
    if (dut.core.uarb6.t1)
      $display("COL BUSY %0d %d",$time,dut.core.udp6_tx.is_out);
    if (dut.core.udp6_tx.send_o && dut.core.udp6_tx.o_last)
      $display("COL LAST6 %0d",$time);''')
    return src, tb
