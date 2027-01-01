// SPDX-License-Identifier: Apache-2.0
// Keep the peer, UDP ports and poll nonce valid in both configurations. A
// reply from an unconfigured address could be dropped by NTP alone, masking
// a missing check of the local subnet's directed broadcast at IP reception.
const MASKED_PEER: u32 = u32::from_be_bytes([192, 0, 2, 127]);

#[derive(Default)]
struct MaskedClient<const MASK: u32>;

impl<const MASK: u32> ConfigSet for MaskedClient<MASK> {
    const LOCAL_MAC: u64 = MAC;
    const LOCAL_IP4: u32 = IP4;
    const NETMASK4: u32 = MASK;
    const GATEWAY_IP4: u32 = u32::from_be_bytes([192, 0, 2, 2]);
    const GATEWAY_IP6: u128 = CliCfg::GATEWAY_IP6;
    const LOCAL_GUA: u128 = CliCfg::LOCAL_GUA;
    const GUA_ENABLED: bool = CliCfg::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, MASKED_PEER as u128, true),
        (false, 0, false),
        (false, 0, false),
        (false, 0, false),
    ];
    const RANDOMIZE_UPSTREAM_PORT: bool = true;
    const POLL_LOG2: u8 = CliCfg::POLL_LOG2;
    const PRECISION_LOG2: i8 = CliCfg::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = CliCfg::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = false;
    const RATE_SECRET: u64 = CliCfg::RATE_SECRET;
    const ENTROPY_SEED: u64 = CliCfg::ENTROPY_SEED;
}

fn check_ipv4_client_delivery<const MASK: u32>(ttl: u8, deliver: bool) {
    const REF_ID: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<MaskedClient<MASK>, WarpClock<A_PINS>>();
    let arp = board.next(15_000).expect("upstream ARP request");
    same(&arp.bytes, &want_arp_request(MASKED_PEER), "ARP");
    board.send(&arp_reply(MASKED_PEER, UP4_MAC), 12);
    let poll = next_upstream_poll(&mut board, false, 15_000);
    let Kind::Req(false, nonce) = kind(&poll.bytes) else {
        unreachable!();
    };
    assert_eq!(poll.bytes[22], 64, "outgoing TTL");
    assert_eq!(be32(&poll.bytes[30..34]), MASKED_PEER);
    let port = u16::from_be_bytes([poll.bytes[34], poll.bytes[35]]);
    let stamp = board.up_time(poll.sfd_tick, 0);
    let payload = build_reply(2, REF_ID, nonce, stamp, stamp);
    let mut reply = udp4_frame(MAC, UP4_MAC, MASKED_PEER, IP4, 123, port, &payload);
    reply[22] = ttl;
    reply[24..26].fill(0);
    let checksum = !fold(sum16(0, &reply[14..34]));
    reply[24..26].copy_from_slice(&checksum.to_be_bytes());

    assert!(board.p.out(0));
    board.send(&reply, 12);
    assert!(board.run(1_500).is_empty(), "unexpected transmission");
    assert_eq!(board.p.out(0), !deliver, "TTL {ttl}, mask {MASK:#x}");
    if deliver {
        check_upstream_sample(&board.p, false, REF_ID);
        assert_eq!(board.p.str0.get().raw(), 2);
    } else {
        assert_eq!(board.p.t40.get().raw(), 0);
        assert_eq!(board.p.str0.get().raw(), 0);
    }
}

#[test]
fn ipv4_client_delivers_ttl_zero_and_one_except_from_local_directed_broadcast() {
    for ttl in [1, 0] {
        check_ipv4_client_delivery::<0xffff_ff00>(ttl, true); // .127 is unicast on /24
        check_ipv4_client_delivery::<0xffff_ff80>(ttl, false); // broadcast on /25
    }
}
