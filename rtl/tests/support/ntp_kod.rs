// SPDX-License-Identifier: Apache-2.0
// An unrecognised experimental KoD must leave the *same* poll usable.
// Exercise the native client with real TX confirmations on both transports.
struct SignedKodPeer<const XLEAVE: bool, const PORTS: bool = false, const MIXED: bool = false>;

impl<const XLEAVE: bool, const PORTS: bool, const MIXED: bool> ConfigSet
    for SignedKodPeer<XLEAVE, PORTS, MIXED>
{
    const RANDOMIZE_UPSTREAM_PORT: bool = PORTS;
    const UPSTREAM_XLEAVE: bool = XLEAVE;
    // Public AES test key shared with the top_split32 test vectors.
    const CMAC_KEY_ID: u32 = 30;
    const CMAC_KEY: u128 = 0x2b7e151628aed2a6abf7158809cf4f3c;
    const UPSTREAM_CMAC: [(u32, u128); 4] = if MIXED {
        [
            (0, 0),
            (Self::CMAC_KEY_ID, Self::CMAC_KEY),
            (0, 0),
            (Self::CMAC_KEY_ID, Self::CMAC_KEY),
        ]
    } else {
        [(Self::CMAC_KEY_ID, Self::CMAC_KEY); 4]
    };
    const LOCAL_MAC: u64 = Board::LOCAL_MAC;
    const LOCAL_IP4: u32 = Board::LOCAL_IP4;
    const GATEWAY_IP4: u32 = Board::GATEWAY_IP4;
    const NETMASK4: u32 = Board::NETMASK4;
    const GATEWAY_IP6: u128 = Board::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Board::LOCAL_GUA;
    const GUA_ENABLED: bool = Board::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = Board::UPSTREAM;
    const POLL_LOG2: u8 = Board::POLL_LOG2;
    const PRECISION_LOG2: i8 = Board::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = Board::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = Board::KOD_ENABLE;
    const RATE_SECRET: u64 = Board::RATE_SECRET;
    const ENTROPY_SEED: u64 = Board::ENTROPY_SEED;
}

// Fixed three-block fixture generator, using the same round primitives as
// top_split32. The negative control below exercises the RX verifier as well.
fn x_kod_mac(header: &[u8], key: u128) -> [u8; 16] {
    use ntp_fpga::ntp_cmac::{round_column, schedule, subkey};
    assert_eq!(header.len(), 48);
    let keys = schedule(key);
    let mut tag = 0u128;
    for (index, block) in header.chunks_exact(16).enumerate() {
        let data = u128::from_be_bytes(block.try_into().unwrap());
        let mask = if index == 2 { subkey(keys) } else { 0 };
        let mut state = U::<128>::from(tag ^ data ^ mask ^ keys[0]);
        for (round, key) in keys.iter().enumerate().skip(1) {
            let mut next = 0u128;
            for col in 0..4 {
                let word = round_column(
                    state,
                    U::from(*key),
                    U::<2>::from(col),
                    Bit::from_bool(round == 10),
                );
                next = (next << 32) | word.raw();
            }
            state = U::from(next);
        }
        tag = state.raw();
    }
    tag.to_be_bytes()
}

fn x_kod_request<C: ConfigSet>(
    b: &mut Bench<impl Future<Output = ()>>,
    n: usize,
    at: u64,
) -> ReqOut {
    b.set_ntp(at);
    b.until_reqs(n, 600);
    let q = b.reqs[n - 1].clone();
    let (id, key) = C::UPSTREAM_CMAC[0];
    assert_eq!(q.len, if id == 0 { 48 } else { 68 });
    assert_eq!(q.bytes.len(), usize::from(q.len));
    assert_eq!(q.bytes[2], 4, "experimental kiss changed Poll");
    if id != 0 {
        assert_eq!(&q.bytes[48..52], &id.to_be_bytes());
        assert_eq!(&q.bytes[52..], &x_kod_mac(&q.bytes[..48], key));
    }
    q
}

fn x_kod_feed<C: ConfigSet>(b: &mut Bench<impl Future<Output = ()>>, reply: Reply, corrupt: bool) {
    feed_kod_slot::<C>(b, 0, reply, corrupt);
}

fn feed_kod_slot<C: ConfigSet>(
    b: &mut Bench<impl Future<Output = ()>>,
    slot: usize,
    mut reply: Reply,
    corrupt: bool,
) {
    let (id, key) = C::UPSTREAM_CMAC[slot];
    if id != 0 {
        let mac = x_kod_mac(&reply.pay, key);
        reply.pay.extend_from_slice(&id.to_be_bytes());
        reply.pay.extend_from_slice(&mac);
        if corrupt {
            reply.pay[67] ^= 1;
        }
    }
    b.feed(reply);
    if id != 0 {
        b.run(160); // three 40-cycle AES blocks plus the verdict
    }
}

fn check_unknown_x_kod<C: ConfigSet>() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_config::<true, C>();
        b.poll.set(U::from(4u8));
        b.rnd.set(U::from(0x1357_9bdf_8246_aaceu64));
        b.slot(0, peer, v6, true);

        // Establish a real duplicate filter entry and, if enabled, a cookie.
        let first = x_kod_request::<C>(&mut b, 1, T0);
        let start = T0 + SEC / 4;
        assert_ne!(first.t1(), start);
        b.set_ntp(start);
        b.confirm(first.t1(), start);
        let initial = rfc_time_reply(&first, start);
        x_kod_feed::<C>(&mut b, initial.clone(), false);
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &with_t1(&first, start), &initial, 0);

        let next = start + 2 * SEC;
        b.set_ntp(next - 1);
        b.run(300);
        assert_eq!(b.reqs.len(), 1, "poll ignored the TX confirmation");
        let q = x_kod_request::<C>(&mut b, 2, next);
        b.confirm(q.t1(), next);
        let mut valid = rfc_time_reply(&q, next);
        // The KoD has the proper origin and even the next basic timestamps.
        // It must neither erase the previous T3 nor remember the new one.
        let mut kiss = kod_reply(&q, peer, b"XATE");
        kiss.rx_ts = next + SEC / 1000;
        kiss.pay[32..48].copy_from_slice(&valid.pay[32..48]);
        x_kod_feed::<C>(&mut b, kiss, false);
        assert!(b.misses.is_empty(), "experimental kiss consumed a poll");
        assert_eq!(b.samples_got.len(), 1);
        let mut duplicate = valid.clone();
        duplicate.pay[32..48].copy_from_slice(&initial.pay[32..48]);
        x_kod_feed::<C>(&mut b, duplicate, false);
        assert_eq!(b.samples_got.len(), 1, "previous reply became usable again");
        if C::UPSTREAM_XLEAVE {
            assert_eq!(&q.bytes[24..32], &initial.pay[32..40]);
            assert_ne!(&q.bytes[32..40], &[0; 8]);
            valid.pay[24..32].copy_from_slice(&q.bytes[32..40]);
            valid.pay[40..48].copy_from_slice(&initial.pay[40..48]);
        }
        if C::UPSTREAM_CMAC[0].0 != 0 {
            x_kod_feed::<C>(&mut b, valid.clone(), true);
            assert_eq!(b.samples_got.len(), 1, "bad CMAC accepted");
        }
        x_kod_feed::<C>(&mut b, valid.clone(), false);
        assert_eq!(b.reqs.len(), 2);
        assert!(b.misses.is_empty());
        assert_eq!(b.samples_got.len(), 2);
        let sample = &b.samples_got[1].0;
        if C::UPSTREAM_XLEAVE {
            check_good(sample, &with_t1(&first, start), &initial, 0);
        } else {
            check_good(sample, &with_t1(&q, next), &valid, 0);
        }

        // Delay the next confirmation across a second. Only the confirmed
        // second may start the timeout, and the fractional part anchors iburst.
        let third = x_kod_request::<C>(&mut b, 3, next + 2 * SEC);
        let tx = next + 3 * SEC;
        b.set_ntp(tx);
        b.confirm(third.t1(), tx);
        let mut unanswered = kod_reply(&third, peer, b"X\0\0\0");
        unanswered.rx_ts = tx + SEC / 1000;
        unanswered.pay[32..48].fill(0);
        for _ in 0..2 {
            x_kod_feed::<C>(&mut b, unanswered.clone(), false);
            assert!(b.misses.is_empty());
        }
        let deadline = (tx & !(SEC - 1)) + u64::from(DEADLINE_S) * SEC;
        b.set_ntp(deadline - 1);
        b.run(300);
        assert!(b.misses.is_empty());
        b.set_ntp(deadline);
        b.run(300);
        assert_eq!(b.misses.len(), 1);
        assert_eq!(b.misses[0].0, 0);
        assert_eq!(b.samples_got.len(), 2);
        b.set_ntp(tx + 2 * SEC - 1);
        b.run(300);
        assert_eq!(b.reqs.len(), 3);
        let retry = x_kod_request::<C>(&mut b, 4, tx + 2 * SEC);
        if C::UPSTREAM_XLEAVE {
            assert_eq!(&third.bytes[24..32], &valid.pay[32..40]);
            assert_eq!(&retry.bytes[24..32], &third.bytes[24..32]);
            assert_ne!(&retry.bytes[32..40], &third.bytes[32..40]);
        }
        b.confirm(retry.t1(), tx + 2 * SEC);
        let recovered = rfc_time_reply(&retry, tx + 2 * SEC);
        x_kod_feed::<C>(&mut b, recovered.clone(), false);
        assert_eq!(b.samples_got.len(), 3);
        assert_eq!(b.misses.len(), 1);
        check_good(
            &b.samples_got[2].0,
            &with_t1(&retry, tx + 2 * SEC),
            &recovered,
            0,
        );
    }
}

#[test]
fn unknown_x_kod_keeps_the_same_poll_open_and_expires_once() {
    check_unknown_x_kod::<Board>();
}

#[test]
fn unknown_x_kod_with_valid_cmac_keeps_the_same_poll_open_and_expires_once() {
    check_unknown_x_kod::<SignedKodPeer<false>>();
}

#[test]
fn unknown_x_kod_preserves_interleaved_measurement_and_retry_cookie() {
    check_unknown_x_kod::<InterleavedPeer>();
}

#[test]
fn unknown_x_kod_with_valid_cmac_preserves_interleaved_measurement_and_retry_cookie() {
    check_unknown_x_kod::<SignedKodPeer<true>>();
}

// RFC 5905 §7.4(a). A validated denial applies to the server even when
// the four requests use different source ports. Replies still have to
// match the selected poll, and no other server may be retired.
fn check_shared_denial<C: ConfigSet>(v6: bool, code: &[u8; 4], denied: usize, mask: u8) {
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    let mut b = bench_config::<true, C>();
    b.poll.set(U::from(4u8));
    for slot in 0..4 {
        let same = mask & (1 << slot) != 0;
        // Test IPv4 and IPv6 destinations sharing their low 32 bits and
        // IPv6 destinations differing only in the high half.
        let (addr, family) = if same {
            (peer, v6)
        } else if v6 && slot == 1 {
            (peer ^ (1u128 << 94), true)
        } else if v6 {
            (peer & 0xffff_ffff, false)
        } else {
            ((PEER6 & !0xffff_ffff) | peer, true)
        };
        b.slot(slot, addr, family, true);
    }
    b.wait_reqs(4);
    let polls = b.reqs.clone();
    for (i, q) in polls.iter().enumerate() {
        let id = C::UPSTREAM_CMAC[i].0;
        assert_eq!(q.len, if id == 0 { 48 } else { 68 });
        if id != 0 {
            assert_eq!(&q.bytes[48..52], &id.to_be_bytes());
        }
        assert!(polls[..i].iter().all(|other| other.sport != q.sport));
        b.confirm(q.t1(), q.t1());
    }
    let target = &polls[denied];
    assert_eq!(target.dst_ip, peer);
    let mut kiss = kod_reply(target, peer, code);
    kiss.pay[32..48].fill(0);
    let mut wrong = kiss.clone();
    wrong.pay[31] ^= 1;
    feed_kod_slot::<C>(&mut b, denied, wrong, false);
    if C::UPSTREAM_CMAC[denied].0 != 0 {
        feed_kod_slot::<C>(&mut b, denied, kiss.clone(), true);
    }
    assert!(b.misses.is_empty());
    assert!(b.withdrawals.is_empty());

    b.hold_miss = true;
    feed_kod_slot::<C>(&mut b, denied, kiss, false);
    b.run(80);
    b.hold_miss = false;
    b.run(120);
    let mut expected = vec![(denied as u8, 0)];
    for i in 0..4 {
        if i != denied && mask & (1 << i) != 0 {
            expected.push((i as u8, 0));
        }
    }
    assert_eq!(b.withdrawals, expected);
    assert_eq!(b.misses.len(), expected.len());
    for (i, q) in polls.iter().enumerate() {
        let before = b.samples_got.len();
        feed_kod_slot::<C>(&mut b, i, rfc_time_reply(q, q.t1()), false);
        assert_eq!(
            b.samples_got.len(),
            before + usize::from(mask & (1 << i) == 0)
        );
    }
    assert_eq!(b.samples_got.len() + b.withdrawals.len(), 4);
    b.advance(34 * SEC, 34, 400);
    assert!(b.reqs[4..].iter().all(|r| r.v6 != v6 || r.dst_ip != peer));
    assert_eq!(
        b.withdrawals, expected,
        "repeated withdrawal on periodic loss"
    );
    if mask == 15 {
        assert_eq!(b.lookups.len(), 4);
        b.slot(denied, peer, v6, false);
        b.run(160);
        b.slot(denied, peer, v6, true);
        b.wait_reqs(5);
        let fresh = b.reqs[4].clone();
        b.confirm(fresh.t1(), fresh.t1());
        feed_kod_slot::<C>(&mut b, denied, rfc_time_reply(&fresh, fresh.t1()), false);
        assert_eq!(b.samples_got.len(), 1);
        assert_eq!(b.samples_got[0].0.peer.raw(), denied as u128);
    }
}

#[test]
fn denial_withdraws_only_the_same_server_across_local_ports() {
    for v6 in [false, true] {
        for code in [b"DENY", b"RSTR"] {
            for target in 0..4 {
                check_shared_denial::<BoardFrance>(v6, code, target, 15);
            }
            check_shared_denial::<BoardFrance>(v6, code, 2, 0b0101);
        }
    }
}

#[test]
fn signed_denial_waits_for_a_valid_mac_before_retiring_aliases() {
    for v6 in [false, true] {
        for code in [b"DENY", b"RSTR"] {
            check_shared_denial::<SignedKodPeer<true, true>>(v6, code, 3, 15);
            check_shared_denial::<SignedKodPeer<true, true>>(v6, code, 2, 0b0101);
            // The server identity spans associations of different trust.
            // Check both directions, including a bad tag on the signed one.
            type Mixed = SignedKodPeer<true, true, true>;
            check_shared_denial::<Mixed>(v6, code, 0, 0b0011);
            check_shared_denial::<Mixed>(v6, code, 1, 0b0011);
        }
    }
}

#[test]
fn fixed_port_denial_includes_an_unarmed_alias_and_clears_on_disable() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench_profile::<true>();
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        b.confirm(q.t1(), T0);
        b.slot(3, peer, v6, true);
        b.feed(kod_reply(&q, peer, b"DENY"));
        assert_eq!(b.withdrawals, [(0, 0), (3, 0)]);
        b.advance(4 * SEC, 8, 128);
        assert_eq!(b.reqs.len(), 1);
        b.slot(3, peer, v6, false);
        b.run(150);
        // The lower index is still denied. It cannot shadow the reopened slot.
        b.slot(3, peer, v6, true);
        b.wait_reqs(2);
        let fresh = b.reqs[1].clone();
        b.confirm(fresh.t1(), fresh.t1());
        b.feed(rfc_time_reply(&fresh, fresh.t1()));
        assert_eq!(b.samples_got.len(), 1);
        assert_eq!(b.samples_got[0].0.peer.raw(), 3);
    }
}
