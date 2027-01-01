// SPDX-License-Identifier: Apache-2.0
// The simulated MII includes the receive FCS gate and the transmit arbiter.
// Each fresh top starts with one ICMPv4 error available.

fn icmp4_expect_one(packet: &[u8], ty: u8, code: u8, pointer: u8) {
    let mut board = pins::<GigaCfg<false>, DisciplinedClock>();
    board.send(packet, 512);
    let replies = board.run(board.queue.len() as u64 + 2_500);
    assert_eq!(replies.len(), 1);
    same(
        &replies[0].bytes,
        &giga_icmp4_error(packet, ty, code, pointer),
        "ICMPv4",
    );
}

#[test]
fn icmp4_port_unreachable_quotes_options_and_udp_header() {
    // UDP checksum omitted, no data, Ethernet padding beyond the datagram.
    let mut empty = udp4_frame(MAC, UP4_MAC, UP4, IP4, 40000, 124, &[]);
    empty[40..42].fill(0);
    empty[42..].fill(0xaa);
    icmp4_expect_one(&empty, 3, 3, 0);

    // Maximum IHL, odd payload and non-default header fields expose any
    // attempt to reconstruct the quoted header from decoded metadata.
    let mut packet = udp4_frame(MAC, UP4_MAC, UP4, IP4, 40000, 9000, &[0x5a; 27]);
    packet[15] = 0x28;
    packet[18..20].copy_from_slice(&0xabcd_u16.to_be_bytes());
    packet[22] = 17;
    let mut options = [1; 40];
    options[36..].copy_from_slice(&[30, 3, 0xbb, 0]);
    let packet = giga_ipv4_with_options(&packet, &options);
    icmp4_expect_one(&packet, 3, 3, 0);
}

#[test]
fn icmp4_option_problem_points_to_the_first_bad_octet() {
    let packet = udp4_frame(MAC, UP4_MAC, UP4, IP4, 40000, 124, &[0x5a; 32]);
    for (options, pointer) in [
        (&[1, 1, 1, 30][..], 23),             // missing length
        (&[30, 1, 0, 0][..], 21),             // length below two
        (&[1, 1, 1, 30, 6, 0, 0, 0][..], 24), // crosses IHL and a word boundary
        (&[0, 0, 2, 1][..], 22),              // nonzero padding after EOL
    ] {
        let bad = giga_ipv4_with_options(&packet, options);
        icmp4_expect_one(&bad, 12, 0, pointer);
    }
}

#[test]
fn icmp4_protocol_unreachable_preserves_echo() {
    let mut board = pins::<GigaCfg<false>, DisciplinedClock>();
    let original = udp4_frame(UP4_MAC, MAC, IP4, UP4, 40000, 124, &[0; 20]);
    let incoming_error = giga_icmp4_error(&original, 3, 3, 0);
    board.send(&incoming_error, 512);
    let mut ip = ip4_hdr(UP4, IP4, 253, 32);
    ip.extend(0u8..32);
    let unknown = giga_ipv4_with_options(&eth(MAC, UP4_MAC, 0x0800, &ip), &[1, 1, 0, 0]);
    board.send(&unknown, 24);
    let replies = board.run(3_000);
    assert_eq!(replies.len(), 1);
    same(
        &replies[0].bytes,
        &giga_icmp4_error(&unknown, 3, 2, 0),
        "protocol unreachable",
    );
    // The error cooldown must allow an ordinary echo reply.
    let (request, expected) = giga_echo_pair(false, 33, 7);
    board.send(&request, 24);
    let replies = board.run(2_500);
    assert_eq!(replies.len(), 1);
    same(
        &replies[0].bytes,
        &expected,
        "echo after protocol unreachable",
    );
}

#[test]
fn icmp4_rejects_invalid_frames_then_limits_errors_without_blocking_ntp() {
    let mut board = pins::<GigaCfg<false>, DisciplinedClock>();
    let closed = |src, sport, dport| udp4_frame(MAC, UP4_MAC, src, IP4, sport, dport, &[7; 31]);
    let valid = closed(UP4, 40000, 124);
    board.send(&valid, 512);
    board.queue.back_mut().unwrap().0 ^= 1; // final FCS nibble
    let mut bad_ip = valid.clone();
    bad_ip[24] ^= 1;
    board.send(&bad_ip, 64);
    let mut fragment = valid.clone();
    fragment[20..22].copy_from_slice(&1u16.to_be_bytes());
    fragment[24..26].fill(0);
    let checksum = !fold(sum16(0, &fragment[14..34]));
    fragment[24..26].copy_from_slice(&checksum.to_be_bytes());
    board.send(&fragment, 64);
    board.send(&closed(IP4 | !Test::NETMASK4, 40001, 124), 64);
    // These ports reach NTP even when its own input validation discards
    // the payload. Neither is a closed UDP port.
    board.send(&closed(UP4, 40000, 123), 64);
    board.send(&closed(UP4, 123, 49152), 64);
    let mut bad_length = valid.clone();
    bad_length[40..42].fill(0);
    board.send(&bad_length[..60], 64); // valid FCS, truncated IP payload
    bad_length[38..40].copy_from_slice(&40u16.to_be_bytes());
    board.send(&bad_length, 64);
    assert!(board.run(board.queue.len() as u64 + 1_500).is_empty());

    // At minimum IFG the next datagram must still be handled. Distinct
    // ports in the quote identify which packet consumed the error credit.
    let mut bad_udp = closed(UP4, 40000, 9999);
    *bad_udp.last_mut().unwrap() ^= 1;
    board.send(&bad_udp, 24);
    board.send(&valid, 24);
    let replies = board.run(2_500);
    assert_eq!(replies.len(), 1);
    same(
        &replies[0].bytes,
        &giga_icmp4_error(&valid, 3, 3, 0),
        "port unreachable after invalid UDP",
    );
    let requests = giga_requests(&[false], 1);
    board.send(&closed(UP4, 40001, 125), 24);
    board.send(&requests[0], 24);
    let replies = board.run(3_000);
    assert_eq!(replies.len(), 1);
    let (id, ntp) = giga_reply(&replies[0].bytes, &requests);
    assert_eq!((id, ntp[1]), (0, 16));
}
