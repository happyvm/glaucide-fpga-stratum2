// SPDX-License-Identifier: Apache-2.0
// Client regressions indexed by the RFC section they exercise. Use the
// board's 32-bit path with a real TX confirmation distinct from the nonce.
fn rfc_poll(v6: bool) -> (Bench<impl Future<Output = ()>>, ReqOut, u128) {
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    let mut b = bench_profile::<true, true>();
    b.poll.set(U::from(4u8));
    b.rnd.set(U::from(0x1357_9bdfu64));
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    assert_ne!(q.t1(), T0);
    b.confirm(q.t1(), T0);
    (b, q, peer)
}

// Use the measured T1 for the timeline and the on-wire nonce for Origin.
fn rfc_time_reply(q: &ReqOut, t1: u64) -> Reply {
    let mut r = good_reply(&with_t1(q, t1), q.dst_ip, 0);
    r.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
    r
}

// Even if the entropy cancels the entire fraction during second zero,
// only the wire nonce may move. Delay and offset must use the real T1.
fn check_origin_at_wrap<const WIDE: bool, const TAGGED: bool>() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for (t1, entropy, wire) in [
            (0, 0u64, 1),
            (0x1234, 0x1234, 1),
            (SEC - 1, u64::MAX, 1),
            (SEC + 17, 17, SEC),
            (0, 0x8000_0000, 0x8000_0000),
        ] {
            let mut b = bench_profile::<WIDE, TAGGED>();
            b.set_ntp(t1);
            b.rnd.set(U::from(entropy));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            assert_eq!(q.t1(), wire, "v6={v6}, wide={WIDE}, T1={t1}");
            if TAGGED {
                b.confirm(wire, t1);
            }
            b.feed(rfc_time_reply(&q, t1));
            assert!(b.misses.is_empty());
            assert_eq!(b.samples_got.len(), 1);
            assert_eq!(b.samples_got[0].0.offset.raw(), 0);
            assert_eq!(b.samples_got[0].0.delay.raw(), (2 * (SEC / 1000)) as u128);
        }
    }
}

#[test]
fn rfc5905_s6_nonzero_request_timestamp_preserves_the_measured_t1() {
    check_origin_at_wrap::<true, true>();
    check_origin_at_wrap::<true, false>();
    check_origin_at_wrap::<false, false>();
}

#[test]
fn rfc8633_s5_4_empty_origin_cannot_disable_a_peer_at_the_era_boundary() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench_profile::<true, true>();
        let t1 = 0x1234u64;
        b.set_ntp(t1);
        b.rnd.set(U::from(t1));
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        b.confirm(q.t1(), t1);
        for code in [b"RATE", b"DENY", b"RSTR"] {
            let mut k = kod_reply(&q, peer, code);
            k.pay[24..32].fill(0);
            b.feed(k);
            assert!(b.samples_got.is_empty() && b.misses.is_empty(), "{code:?}");
        }
        b.feed(rfc_time_reply(&q, t1));
        assert_eq!(b.samples_got.len(), 1);
        b.advance(2 * SEC, 1, 300);
        assert_eq!(b.reqs.len(), 2);
    }
}

// RFC 5905 §6 reserves the all-zero timestamp for unknown time. The
// board needs both server timestamps for the four-timestamp calculation.
fn check_unknown_time<const WIDE: bool, const TAGGED: bool>() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for field in [32..40, 40..48, 32..48] {
            let mut b = bench_profile::<WIDE, TAGGED>();
            b.rnd.set(U::from(0x1357_9bdfu64));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            if TAGGED {
                b.confirm(q.t1(), T0);
            }
            let valid = rfc_time_reply(&q, T0);
            let mut unknown = valid.clone();
            unknown.pay[field.clone()].fill(0);
            b.feed(unknown);
            assert!(
                b.samples_got.is_empty() && b.misses.is_empty(),
                "unknown timestamp at {field:?}, wide={WIDE}, tagged={TAGGED}, v6={v6}"
            );
            b.feed(valid);
            assert_eq!(b.samples_got.len(), 1);
            assert_eq!(b.samples_got[0].0.offset.raw(), 0);
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn rfc5905_s6_unknown_server_time_cannot_discipline_the_clock() {
    check_unknown_time::<true, true>();
    check_unknown_time::<true, false>();
    check_unknown_time::<false, false>();
}

// RFC 5905 §8 checks T3 independently of the echoed Origin. An ordinary
// replay of the entire previous reply only exercises the Origin check.
fn check_frozen_upstream<const WIDE: bool, const TAGGED: bool>() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench_profile::<WIDE, TAGGED>();
        b.rnd_seq = true;
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let first = b.reqs[0].clone();
        if TAGGED {
            b.confirm(first.t1(), T0);
        }
        let old = rfc_time_reply(&first, T0);
        b.feed(old.clone());
        assert_eq!(b.samples_got.len(), 1);
        b.advance(2 * SEC, 1, 300);
        let second = b.reqs[1].clone();
        assert_ne!(first.t1(), second.t1());
        if TAGGED {
            b.confirm(second.t1(), T0 + 2 * SEC);
        }
        let current = rfc_time_reply(&second, T0 + 2 * SEC);
        let mut frozen = current.clone();
        frozen.pay[40..48].copy_from_slice(&old.pay[40..48]);
        b.feed(frozen);
        assert_eq!(
            b.samples_got.len(),
            1,
            "reused T3 with a fresh Origin, wide={WIDE}, tagged={TAGGED}, v6={v6}"
        );
        assert!(b.misses.is_empty());
        b.feed(current);
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.samples_got[1].0.offset.raw(), 0);
        assert!(b.misses.is_empty());
    }
}

#[test]
fn rfc5905_s8_frozen_t3_with_current_origin_is_rejected() {
    check_frozen_upstream::<true, true>();
    check_frozen_upstream::<true, false>();
    check_frozen_upstream::<false, false>();
}

#[test]
fn rfc5905_s6_nonzero_times_on_either_side_of_the_era_are_valid() {
    // At 2^-32 s resolution the last tick of era 0 and the first
    // nonzero tick of era 1 are two ticks apart. Neither is unknown.
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for (t2, t3) in [(u64::MAX, 1u64), (1, 1), (SEC, SEC), (u64::MAX, u64::MAX)] {
            let mut b = bench_profile::<true, true>();
            b.prec.set(U::from((-32i8) as u8));
            let t1 = t2.wrapping_sub(16);
            b.set_ntp(t1);
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), t1);
            let mut r = rfc_time_reply(&q, t1);
            r.pay[32..40].copy_from_slice(&t2.to_be_bytes());
            r.pay[40..48].copy_from_slice(&t3.to_be_bytes());
            r.rx_ts = t3.wrapping_add(16);
            b.feed(r);
            assert_eq!(b.samples_got.len(), 1);
            let s = &b.samples_got[0].0;
            assert_eq!(s.offset.raw(), 0);
            assert_eq!(s.delay.raw(), 32);
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn rfc5905_a5_1_1_client_orders_reference_time_across_the_era() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for (t3, future, acceptable) in [
            (u64::MAX, 1u64, u64::MAX - 1),
            (1, 2, u64::MAX),
            (u64::MAX, 1, u64::MAX),
            (1, 2, 0), // Unknown reference time is allowed.
        ] {
            let t1 = t3.wrapping_sub(16);
            let mut b = bench_profile::<true, true>();
            b.set_ntp(t1);
            b.prec.set(U::from((-32i8) as u8));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let request = b.reqs[0].clone();
            b.confirm(request.t1(), t1);

            let mut reply = rfc_time_reply(&request, t1);
            reply.pay[32..40].copy_from_slice(&t3.to_be_bytes());
            reply.pay[40..48].copy_from_slice(&t3.to_be_bytes());
            reply.rx_ts = t3.wrapping_add(16);
            reply.pay[16..24].copy_from_slice(&future.to_be_bytes());
            b.feed(reply.clone());
            assert!(b.samples_got.is_empty() && b.misses.is_empty(), "T3={t3}, v6={v6}");

            reply.pay[16..24].copy_from_slice(&acceptable.to_be_bytes());
            b.feed(reply);
            assert_eq!(b.samples_got.len(), 1, "reference={acceptable}, T3={t3}, v6={v6}");
            assert_eq!(b.samples_got[0].0.offset.raw(), 0);
            assert_eq!(b.samples_got[0].0.delay.raw(), 32);
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn rfc5905_s8_t3_history_is_local_to_each_association() {
    let mut b = bench_profile::<true, true>();
    let peers = [
        (PEER4 as u128, false),
        (PEER6, true),
        (PEER4_OFF as u128, false),
        (PEER6_LL, true),
    ];
    for (slot, (addr, v6)) in peers.into_iter().enumerate() {
        b.slot(slot, addr, v6, true);
    }
    b.wait_reqs(4);
    for slot in [2, 0, 3, 1] {
        let q = b
            .reqs
            .iter()
            .find(|q| q.dst_ip == peers[slot].0)
            .unwrap()
            .clone();
        b.confirm(q.t1(), q.t1());
        // All four servers transmit at precisely the same instant.
        let r = good_reply(&q, q.dst_ip, T0 + SEC - q.t1());
        b.feed(r);
        assert_eq!(b.samples_got.last().unwrap().0.peer.raw(), slot as u128);
    }
    assert_eq!(b.samples_got.len(), 4);
    assert!(b.misses.is_empty());
}

#[test]
fn rfc5905_s8_ambiguous_tx_confirmation_cannot_supply_t1_to_either_poll() {
    for base in [T0, u64::MAX - SEC + 1] {
        let peers = [(PEER4 as u128, false), (PEER6, true)];
        let mut board = bench_profile::<true, true>();
        board.set_ntp(base);
        board.poll.set(U::from(4u8));
        for (slot, (peer, v6)) in peers.into_iter().enumerate() {
            board.slot(slot, peer, v6, true);
        }
        board.until_reqs(1, 300);
        // Model a coincident nonce at two transmit instants in the same
        // second. The second slot starts one quarter second later.
        board.set_ntp(base + SEC / 4);
        board.rnd.set(U::from(SEC / 4));
        board.until_reqs(2, 300);
        let first = board.reqs[0].clone();
        let second = board.reqs[1].clone();
        assert_ne!(first.dst_ip, second.dst_ip);
        assert_eq!(first.t1(), second.t1(), "fixture did not produce an ambiguous nonce");

        for (poll, stamp) in [(&second, base + SEC / 4 + 99), (&first, base + 77)] {
            board.confirm(poll.t1(), stamp);
            board.feed(rfc_time_reply(poll, stamp));
            assert!(board.samples_got.is_empty() && board.misses.is_empty());
        }

        board.rnd_seq = true;
        board.set_ntp(base.wrapping_add(3 * SEC));
        board.wait_reqs(4);
        let mut missed: Vec<_> = board.misses.iter().map(|&(slot, _)| slot).collect();
        missed.sort_unstable();
        assert_eq!(missed, [0, 1]);
        assert!(board.samples_got.is_empty());
        let next = [board.reqs[2].clone(), board.reqs[3].clone()];
        assert_ne!(next[0].t1(), next[1].t1());
        for (count, poll) in next.iter().rev().enumerate() {
            let stamp = board.ntp();
            let reply = rfc_time_reply(poll, stamp);
            board.confirm(poll.t1(), stamp);
            board.feed(reply.clone());
            assert_eq!(board.samples_got.len(), count + 1);
            let slot = u8::from(poll.v6);
            check_good(&board.samples_got[count].0, &with_t1(poll, stamp), &reply, slot);
        }
        assert_eq!(board.misses.len(), 2);
    }
}

#[test]
fn rfc5905_s8_tx_confirmation_wait_has_a_bounded_commit_edge() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for rate in [false, true] {
            for wait in [29u128, 30, 31] {
                let mut board = bench_profile::<true, true>();
                let counter = board.stamp_wait.as_ref().unwrap().clone();
                board.slot(0, peer, v6, true);
                board.until_reqs(1, 300);
                let poll = board.reqs[0].clone();
                let t1 = T0 + 1_234;
                let reply = if rate {
                    kod_reply(&poll, peer, b"RATE")
                } else {
                    rfc_time_reply(&poll, t1)
                };
                board.reply(reply.clone());
                for _ in 0..200 {
                    if counter.get().raw() == wait { break; }
                    board.cycle();
                }
                assert_eq!(counter.get().raw(), wait);
                assert!(board.samples_got.is_empty() && board.misses.is_empty());

                board.confirm(poll.t1(), t1);
                board.run(100);
                if wait > 29 {
                    assert!(board.samples_got.is_empty() && board.misses.is_empty());
                    // The late confirmation cannot revive the packet that
                    // timed out. A fresh delivery can still use the saved T1.
                    board.feed(reply.clone());
                }
                if rate {
                    assert!(board.samples_got.is_empty());
                    assert_eq!(board.misses.len(), 1);
                    assert_eq!(board.misses[0].0, 0);
                } else {
                    assert!(board.misses.is_empty());
                    assert_eq!(board.samples_got.len(), 1);
                    check_good(&board.samples_got[0].0, &with_t1(&poll, t1), &reply, 0);
                }
            }
        }
    }
}

fn four_confirmed_polls() -> (Bench<impl Future<Output = ()>>, [ReqOut; 4]) {
    let peers = [
        (PEER4 as u128, false),
        (PEER6, true),
        (PEER4_OFF as u128, false),
        (PEER6_LL, true),
    ];
    let mut b = bench_profile::<true, true>();
    b.poll.set(U::from(4u8));
    for (slot, (addr, v6)) in peers.into_iter().enumerate() {
        b.slot(slot, addr, v6, true);
    }
    b.wait_reqs(peers.len());
    let requests = peers.map(|(addr, _)| {
        b.reqs.iter().find(|q| q.dst_ip == addr).unwrap().clone()
    });
    for q in &requests {
        b.confirm(q.t1(), q.t1());
    }
    (b, requests)
}

#[test]
fn rfc5905_s9_1_concurrent_polls_require_each_associations_own_origin() {
    let (mut b, requests) = four_confirmed_polls();
    for (slot, q) in requests.iter().enumerate() {
        for (other, unrelated) in requests.iter().enumerate() {
            if other == slot {
                continue;
            }
            assert_ne!(q.t1(), unrelated.t1());
            let mut answer = rfc_time_reply(q, q.t1());
            let mut rate = kod_reply(q, q.dst_ip, b"RATE");
            for packet in [&mut answer, &mut rate] {
                packet.pay[24..32].copy_from_slice(&unrelated.t1().to_be_bytes());
            }
            b.feed(answer);
            b.feed(rate);
            assert!(b.samples_got.is_empty() && b.misses.is_empty(), "slots {slot} and {other}");
        }
    }

    for (i, slot) in [3, 0, 2, 1].into_iter().enumerate() {
        let q = &requests[slot];
        b.feed(rfc_time_reply(q, q.t1()));
        assert_eq!(b.samples_got.len(), i + 1);
        assert_eq!(b.samples_got[i].0.peer.raw(), slot as u128);
    }
    assert!(b.misses.is_empty());
}

#[test]
fn rfc5905_s9_1_current_client_prefers_first_slot_at_a_shared_udp_endpoint() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_profile::<true, true>();
        b.rnd.set(U::from(0x1357_9bdfu64));
        b.slot(1, peer, v6, true);
        b.slot(2, peer, v6, true);
        b.wait_reqs(2);
        let requests = [b.reqs[0].clone(), b.reqs[1].clone()];
        assert_ne!(requests[0].t1(), requests[1].t1());
        assert_eq!(requests[0].sport, requests[1].sport);
        assert_eq!(requests[0].dport, requests[1].dport);
        let stamps = [
            (requests[0].t1() ^ 0x1357_9bdf) + 19,
            (requests[1].t1() ^ 0x1357_9bdf) + 97,
        ];
        for i in [1, 0] {
            b.confirm(requests[i].t1(), stamps[i]);
        }

        b.feed(kod_reply(&requests[1], peer, b"DENY"));
        b.feed(rfc_time_reply(&requests[1], stamps[1]));
        assert!(b.samples_got.is_empty() && b.misses.is_empty());

        let request = &requests[0];
        let r = rfc_time_reply(request, stamps[0]);
        b.feed(r.clone());
        assert_eq!(b.samples_got.len(), 1, "IPv6={v6}");
        check_good(
            &b.samples_got[0].0,
            &with_t1(request, stamps[0]),
            &r,
            1,
        );
        b.advance(2 * SEC, 32, 128);
        assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [2]);
    }
}

#[test]
fn rfc8633_s5_4_rate_backoff_is_local_to_one_of_four_concurrent_polls() {
    for limited in 0..4 {
        let (mut b, requests) = four_confirmed_polls();
        let target = &requests[limited];
        let mut rate = kod_reply(target, target.dst_ip, b"RATE");
        rate.pay[2] = 127;
        b.feed(rate);
        assert_eq!(b.misses.len(), 1);
        assert_eq!(usize::from(b.misses[0].0), limited);

        for (slot, q) in requests.iter().enumerate() {
            if slot != limited {
                b.feed(rfc_time_reply(q, q.t1()));
            }
        }
        assert_eq!(b.samples_got.len(), 3);
        b.advance(2 * SEC, 32, 128);
        assert_eq!(b.reqs.len(), 7);
        for (slot, q) in requests.iter().enumerate() {
            if slot != limited {
                let retry = b.reqs[4..].iter().find(|r| r.dst_ip == q.dst_ip).unwrap();
                assert_eq!(retry.t1().wrapping_sub(q.t1()), 2 * SEC, "slot {slot}");
                b.slot(slot, q.dst_ip, q.v6, false);
            }
        }
        b.run(300);

        let deadline = target.t1().wrapping_add(32 * SEC);
        b.set_ntp(deadline.wrapping_sub(POLL_TICK));
        b.run(300);
        assert_eq!(b.reqs.len(), 7, "early retry on slot {limited}");
        b.advance(POLL_TICK, 1, 300);
        assert_eq!(b.reqs.len(), 8, "missing retry on slot {limited}");
        assert_eq!(b.reqs[7].dst_ip, target.dst_ip);
        assert_eq!(b.reqs[7].t1(), deadline);
    }
}

#[test]
fn rfc5905_s7_4_deny_and_rstr_stop_only_the_matching_concurrent_association() {
    for code in [b"DENY", b"RSTR"] {
        for denied in 0..4 {
            let (mut b, requests) = four_confirmed_polls();
            let denied_request = &requests[denied];
            b.feed(kod_reply(denied_request, denied_request.dst_ip, code));
            assert_eq!(b.misses.len(), 1);
            assert_eq!(usize::from(b.misses[0].0), denied);
            assert!(b.samples_got.is_empty());

            for (slot, q) in requests.iter().enumerate() {
                b.feed(rfc_time_reply(q, q.t1()));
                if slot != denied {
                    assert_eq!(b.samples_got.last().unwrap().0.peer.raw(), slot as u128);
                }
            }
            assert_eq!(b.samples_got.len(), 3);

            b.advance(2 * SEC, 32, 128);
            let mut retry_ips: Vec<_> = b.reqs[4..].iter().map(|q| q.dst_ip).collect();
            retry_ips.sort_unstable();
            let mut expected: Vec<_> = requests
                .iter()
                .enumerate()
                .filter(|(slot, _)| *slot != denied)
                .map(|(_, q)| q.dst_ip)
                .collect();
            expected.sort_unstable();
            assert_eq!(retry_ips, expected, "code={code:?}, denied slot {denied}");
            assert_eq!(b.misses.len(), 1);
        }
    }
}

#[test]
fn rfc5905_s8_t3_equality_uses_all_bits_and_only_accepted_samples() {
    for v6 in [false, true] {
        for bit in 0..64 {
            let (mut b, q, peer) = rfc_poll(v6);
            let previous = T0 + SEC / 8;
            let mut first = rfc_time_reply(&q, T0);
            first.pay[40..48].copy_from_slice(&previous.to_be_bytes());
            b.feed(first);
            b.advance(2 * SEC, 1, 300);
            let next = b.reqs[1].clone();
            b.confirm(next.t1(), T0 + 2 * SEC);
            let changed = previous ^ (1u64 << bit);
            let mut answer = rfc_time_reply(&next, T0 + 2 * SEC);
            answer.pay[32..40].copy_from_slice(&changed.to_be_bytes());
            answer.pay[40..48].copy_from_slice(&changed.to_be_bytes());
            let mut wrong = answer.clone();
            wrong.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
            b.feed(wrong);
            let mut old = good_reply(&next, peer, 0);
            old.pay[32..40].copy_from_slice(&previous.to_be_bytes());
            old.pay[40..48].copy_from_slice(&previous.to_be_bytes());
            b.feed(old);
            assert_eq!(b.samples_got.len(), 1, "wrong origin replaced history");
            b.feed(answer);
            assert_eq!(b.samples_got.len(), 2, "lost T3 bit {bit}, v6={v6}");
            assert!(b.misses.is_empty());
        }
    }
}

struct InterleavedPeer;

impl ConfigSet for InterleavedPeer {
    const UPSTREAM_XLEAVE: bool = true;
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

#[test]
fn native_origin_cannot_mix_nonce_and_interleaved_token_halves() {
    for v6 in [false, true] {
        let mut b = bench_config::<true, true, InterleavedPeer>();
        let start = T0 + SEC / 8;
        b.set_ntp(start);
        b.rnd_seq = true;
        b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
        b.until_reqs(1, 300);
        let first = b.reqs[0].clone();
        b.confirm(first.t1(), start);
        b.feed(rfc_time_reply(&first, start));
        b.advance(2 * SEC, 1, 300);
        let q = b.reqs[1].clone();
        let token = &q.bytes[32..40];
        let nonce = &q.bytes[40..48];
        assert_ne!(&token[..4], &nonce[..4]);
        assert_ne!(&token[4..], &nonce[4..]);
        b.confirm(q.t1(), start + 2 * SEC);
        let reply = rfc_time_reply(&q, start + 2 * SEC);
        for (high, low) in [(token, nonce), (nonce, token)] {
            let mut mixed = reply.clone();
            mixed.pay[24..28].copy_from_slice(&high[..4]);
            mixed.pay[28..32].copy_from_slice(&low[4..]);
            b.feed(mixed);
            assert_eq!(b.samples_got.len(), 1);
            assert!(b.misses.is_empty());
        }
        let current_t4 = reply.rx_ts;
        b.feed(reply);
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.samples_got[1].0.t4.raw() as u64, current_t4);
    }
}

#[test]
fn rfc9769_s2_upstream_second_request_uses_previous_exchange_timestamps() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench_config::<true, true, InterleavedPeer>();
        b.poll.set(U::from(4u8));
        b.rnd.set(U::from(0x1357_9bdf_8246_aaceu64));
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let first = b.reqs[0].clone();
        assert_eq!(&first.bytes[24..40], &[0; 16]);
        assert_ne!(first.t1(), T0);
        b.confirm(first.t1(), T0);

        let reply = rfc_time_reply(&first, T0);
        let remote_receive = u64::from_be_bytes(reply.pay[32..40].try_into().unwrap());
        let remote_transmit = u64::from_be_bytes(reply.pay[40..48].try_into().unwrap());
        let local_receive = reply.rx_ts;
        b.feed(reply);
        assert_eq!(b.samples_got.len(), 1);

        b.advance(2 * SEC, 1, 300);
        let next = b.reqs[1].clone();
        let origin = u64::from_be_bytes(next.bytes[24..32].try_into().unwrap());
        let receive = u64::from_be_bytes(next.bytes[32..40].try_into().unwrap());
        assert_eq!(origin, remote_receive);
        assert_ne!(receive, 0);
        assert_ne!(receive, local_receive, "the wire token must not expose T4");
        assert_ne!(next.t1(), receive);
        b.confirm(next.t1(), T0 + 2 * SEC);

        // A basic-to-interleaved transition may return the same T3 as before.
        // T2 on the wire is new, while the measurement uses the previous T2.
        let mut answer = rfc_time_reply(&next, T0 + 2 * SEC);
        answer.pay[24..32].copy_from_slice(&receive.to_be_bytes());
        answer.pay[40..48].copy_from_slice(&remote_transmit.to_be_bytes());
        let mut wrong = answer.clone();
        wrong.pay[31] ^= 1;
        b.feed(wrong);
        assert_eq!(b.samples_got.len(), 1);
        b.feed(answer);
        assert_eq!(b.samples_got.len(), 2);
        let first_sample = b.samples_got[0].0;
        let interleaved = b.samples_got[1].0;
        assert_eq!(interleaved.t4.raw(), local_receive as u128);
        assert_eq!(interleaved.offset, first_sample.offset);
        assert_eq!(interleaved.delay, first_sample.delay);
        assert!(b.misses.is_empty());

        // The server can respond in basic mode after dropping its xleave cache.
        b.advance(2 * SEC, 1, 300);
        let fallback = b.reqs[2].clone();
        b.confirm(fallback.t1(), T0 + 4 * SEC);
        let response = rfc_time_reply(&fallback, T0 + 4 * SEC);
        let new_t4 = response.rx_ts;
        b.feed(response);
        assert_eq!(b.samples_got.len(), 3);
        assert_eq!(b.samples_got[2].0.t4.raw(), new_t4 as u128);

        b.advance(2 * SEC, 1, 300);
        let retry = b.reqs[3].clone();
        assert_ne!(&retry.bytes[24..32], &[0; 8]);
        b.confirm(retry.t1(), T0 + 6 * SEC);
        b.advance(16 * SEC, 1, 300);
        let lost = b.reqs[4].clone();
        assert_eq!(&lost.bytes[24..32], &retry.bytes[24..32], "reuse the server cookie after loss");
        assert_ne!(&lost.bytes[32..40], &retry.bytes[32..40], "do not reuse the wire receive token");
        b.confirm(lost.t1(), T0 + 22 * SEC);
        b.advance(16 * SEC, 1, 300);
        let basic = b.reqs[5].clone();
        assert_eq!(&basic.bytes[24..40], &[0; 16], "bound retries of the old cookie");
        b.confirm(basic.t1(), T0 + 38 * SEC);
        b.feed(rfc_time_reply(&basic, T0 + 38 * SEC));
        assert_eq!(b.samples_got.len(), 4);
        assert_eq!(b.misses.len(), 2);
    }
}

#[test]
fn rfc5905_s8_duplicate_detection_compares_transmit_time_not_receive_time() {
    for v6 in [false, true] {
        let (mut b, first, _) = rfc_poll(v6);
        let reply = rfc_time_reply(&first, T0);
        let t2 = u64::from_be_bytes(reply.pay[32..40].try_into().unwrap());
        let t3 = u64::from_be_bytes(reply.pay[40..48].try_into().unwrap());
        b.feed(reply);
        assert_eq!(b.samples_got.len(), 1);

        b.advance(2 * SEC, 1, 300);
        let next = b.reqs[1].clone();
        let t1 = T0 + 2 * SEC;
        b.confirm(next.t1(), t1);

        let mut duplicate = rfc_time_reply(&next, t1);
        duplicate.pay[32..40].copy_from_slice(&(t2 - 1).to_be_bytes());
        duplicate.pay[40..48].copy_from_slice(&t3.to_be_bytes());
        b.feed(duplicate);
        assert_eq!(b.samples_got.len(), 1, "same T3 with a different T2, v6={v6}");
        assert!(b.misses.is_empty());

        let mut fresh = rfc_time_reply(&next, t1);
        fresh.pay[32..40].copy_from_slice(&t2.to_be_bytes());
        fresh.pay[40..48].copy_from_slice(&(t3 + 1).to_be_bytes());
        b.feed(fresh);
        assert_eq!(b.samples_got.len(), 2, "fresh T3 with the same T2, v6={v6}");
        assert!(b.misses.is_empty());
    }
}

#[test]
fn rfc5905_s8_replacing_a_peer_clears_its_t3_history() {
    let (mut b, q, peer) = rfc_poll(false);
    b.feed(rfc_time_reply(&q, T0));
    assert_eq!(b.samples_got.len(), 1);
    b.slot(0, peer, false, false);
    b.run(100);
    b.rnd.set(U::from(0x2468_ace0u64));
    b.slot(0, PEER6, true, true);
    b.until_reqs(2, 300);
    let next = b.reqs[1].clone();
    assert_ne!(q.t1(), next.t1());
    b.confirm(next.t1(), T0);
    b.feed(rfc_time_reply(&next, T0));
    assert_eq!(b.samples_got.len(), 2);
    assert!(b.misses.is_empty());
}

#[test]
fn rfc5905_s7_4_kiss_ignores_and_preserves_the_last_server_time() {
    for v6 in [false, true] {
        for repeat in [true, false] {
            let (mut b, q, peer) = rfc_poll(v6);
            let first = rfc_time_reply(&q, T0);
            b.feed(first.clone());
            b.advance(2 * SEC, 1, 300);
            let next = b.reqs[1].clone();
            b.confirm(next.t1(), T0 + 2 * SEC);
            let mut rate = kod_reply(&next, peer, b"RATE");
            rate.pay[32..48].fill(0);
            if repeat {
                rate.pay[40..48].copy_from_slice(&first.pay[40..48]);
            }
            b.feed(rate);
            assert_eq!(b.misses.len(), 1);
            b.advance(31 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2);
            b.advance(SEC, 1, 300);
            let retry = b.reqs[2].clone();
            b.confirm(retry.t1(), T0 + 34 * SEC);
            let valid = rfc_time_reply(&retry, T0 + 34 * SEC);
            let mut frozen = valid.clone();
            frozen.pay[32..48].copy_from_slice(&first.pay[32..48]);
            b.feed(frozen);
            assert_eq!(b.samples_got.len(), 1);
            b.feed(valid);
            assert_eq!(b.samples_got.len(), 2);
            assert_eq!(b.misses.len(), 1);
        }
    }
}

// RFC 5905 §11.2.3 clears associations after a step. Recreate exactly
// the same timeline after acquisition, with a different wire nonce.
#[test]
fn rfc5905_s11_2_3_acquisition_restarts_duplicate_detection() {
    for v6 in [false, true] {
        let (mut b, q, _) = rfc_poll(v6);
        let old = rfc_time_reply(&q, T0);
        b.feed(old.clone());
        assert_eq!(b.samples_got.len(), 1);
        b.set_ntp(T0 - 2 * SEC);
        b.now |= 1;
        b.rnd.set(U::from(0x2468_ace0u64));
        b.run(100);
        b.advance(2 * SEC, 1, 300);
        let next = b.reqs[1].clone();
        assert_ne!(next.t1(), q.t1());
        b.confirm(next.t1(), T0);
        b.feed(old);
        assert_eq!(b.samples_got.len(), 1, "old Origin survived acquisition");
        b.feed(rfc_time_reply(&next, T0));
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.samples_got[1].0.epoch, Bit::One);
        assert!(b.misses.is_empty());
    }
}

// Each unanswered poll ages reachability once (§13.2), regardless of
// how many invalid replies arrive before the board's local deadline.
#[test]
fn rfc5905_s13_2_frozen_replies_produce_one_miss_only_at_expiry() {
    for v6 in [false, true] {
        let (mut b, q, _) = rfc_poll(v6);
        let valid = rfc_time_reply(&q, T0);
        b.feed(valid.clone());
        b.advance(2 * SEC, 1, 300);
        let second = b.reqs[1].clone();
        b.confirm(second.t1(), T0 + 2 * SEC);
        let mut frozen = rfc_time_reply(&second, T0 + 2 * SEC);
        frozen.pay[32..48].copy_from_slice(&valid.pay[32..48]);
        for _ in 0..8 {
            b.feed(frozen.clone());
        }
        b.advance(2 * SEC - 1, 1, 300);
        assert!(b.misses.is_empty());
        assert!(b.miss.peek().is_none());
        assert_eq!(b.reqs.len(), 2);
        assert_eq!(b.samples_got.len(), 1);
        b.hold_miss = true;
        b.advance(1, 1, 300);
        // The channel buffers the miss while polling can already resume.
        assert_eq!(b.miss.peek().unwrap().raw(), 0);
        b.hold_miss = false;
        b.run(300);
        assert_eq!(b.misses.len(), 1);
        assert_eq!(b.reqs.len(), 3);
        let third = b.reqs[2].clone();
        b.confirm(third.t1(), T0 + 4 * SEC);
        frozen.pay[24..32].copy_from_slice(&third.t1().to_be_bytes());
        b.feed(frozen);
        assert_eq!(b.samples_got.len(), 1, "timeout erased the last T3");
        b.feed(rfc_time_reply(&third, T0 + 4 * SEC));
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.misses.len(), 1);
    }
}

#[test]
fn rfc5905_s13_2_upstream_recovers_after_eight_unanswered_polls() {
    for v6 in [false, true] {
        let (mut b, first, _) = rfc_poll(v6);
        b.feed(rfc_time_reply(&first, T0));
        assert_eq!(b.samples_got.len(), 1);
        b.advance(2 * SEC, 1, 300);

        for missed in 1..=8 {
            assert_eq!(b.reqs.len(), missed + 1);
            let request = b.reqs[missed].clone();
            let t1 = u64::from(request.sec) * SEC;
            b.confirm(request.t1(), t1);
            let mut late = rfc_time_reply(&request, t1);
            late.pay[24..32].copy_from_slice(&b.reqs[missed - 1].t1().to_be_bytes());
            assert_ne!(request.t1(), b.reqs[missed - 1].t1());
            b.feed(late);
            assert_eq!(b.samples_got.len(), 1, "late reply for poll {missed}, v6={v6}");
            assert_eq!(b.misses.len(), missed - 1);
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.misses.len(), missed);
            if missed >= 3 {
                // After the four-packet iburst, normal polls are 16 s apart.
                assert_eq!(b.reqs.len(), missed + 1);
                b.advance(14 * SEC, 1, 300);
            }
        }

        assert_eq!(b.reqs.len(), 10);
        let recovery = b.reqs[9].clone();
        let recovery_t1 = u64::from(recovery.sec) * SEC;
        b.confirm(recovery.t1(), recovery_t1);
        b.feed(rfc_time_reply(&recovery, recovery_t1));
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.samples_got[1].0.offset.raw(), 0);
        assert_eq!(b.misses.len(), 8);
    }
}

#[test]
fn rfc5905_s9_1_replacement_peer_is_isolated_when_the_local_port_repeats() {
    for old_v6 in [false, true] {
        for new_v6 in [false, true] {
            let old_peer = if old_v6 { PEER6 } else { PEER4 as u128 };
            let new_peer = if new_v6 { PEER6 + 1 } else { u128::from(PEER4 + 1) };
            let mut b = bench_config::<true, true, BoardFrance>();
            b.rnd.set(U::from((0x123u64 << 32) | 1));
            b.slot(0, old_peer, old_v6, true);
            b.until_reqs(1, 300);
            let old = b.reqs[0].clone();
            b.confirm(old.t1(), T0);

            b.slot(0, old_peer, old_v6, false);
            b.run(100);
            b.rnd.set(U::from((0x123u64 << 32) | 2));
            b.slot(0, new_peer, new_v6, true);
            b.until_reqs(2, 300);
            let next = b.reqs[1].clone();
            assert_eq!(next.sport, old.sport);
            assert_ne!(next.t1(), old.t1());
            assert_eq!((next.dst_ip, next.v6), (new_peer, new_v6));
            b.confirm(next.t1(), T0);

            let valid = rfc_time_reply(&next, T0);
            let mut wrong_peer = valid.clone();
            wrong_peer.src = old_peer;
            wrong_peer.v6 = old_v6;
            b.feed(wrong_peer);
            let mut wrong_origin = valid.clone();
            wrong_origin.pay[24..32].copy_from_slice(&old.t1().to_be_bytes());
            b.feed(wrong_origin);
            assert!(b.samples_got.is_empty() && b.misses.is_empty());

            b.feed(valid);
            assert_eq!(b.samples_got.len(), 1);
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn rfc9109_s4_reenabled_association_accepts_only_its_new_local_port() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for kiss_code in [None, Some(b"DENY"), Some(b"RSTR")] {
            let mut b = bench_config::<true, true, BoardFrance>();
            b.rnd.set(U::from(1u64 << 32));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let first = b.reqs[0].clone();
            assert_eq!((first.sport, first.dport), (0xc004, 123));
            b.confirm(first.t1(), T0);
            b.feed(rfc_time_reply(&first, T0));
            assert_eq!(b.samples_got.len(), 1);

            let mut elapsed = 0;
            if let Some(code) = kiss_code {
                elapsed = 2 * SEC;
                b.advance(elapsed, 1, 300);
                let current = b.reqs[1].clone();
                assert_eq!(current.sport, first.sport);
                b.confirm(current.t1(), T0 + elapsed);
                b.feed(kod_reply(&current, peer, code));
                b.advance(4 * SEC, 1, 300);
                elapsed += 4 * SEC;
                assert_eq!(b.reqs.len(), 2, "denied association continued to poll");
            }
            let expected_misses = usize::from(kiss_code.is_some());
            assert_eq!(b.misses.len(), expected_misses);

            b.slot(0, peer, v6, false);
            let sent = b.reqs.len();
            b.advance(SEC, 1, 300);
            assert_eq!(b.reqs.len(), sent);
            b.rnd.set(U::from(0x0fffu64 << 32));
            b.slot(0, peer, v6, true);
            b.until_reqs(sent + 1, 300);
            let next = b.reqs[sent].clone();
            assert_eq!((next.sport, next.dport), (0xfffc, 123));
            assert_ne!(next.t1(), first.t1());
            let t1 = T0 + elapsed + SEC;
            b.confirm(next.t1(), t1);

            let valid = rfc_time_reply(&next, t1);
            let mut wrong_port = valid.clone();
            wrong_port.dport = first.sport;
            b.feed(wrong_port);
            if let Some(code) = kiss_code {
                let mut wrong_port_kiss = kod_reply(&next, peer, code);
                wrong_port_kiss.dport = first.sport;
                b.feed(wrong_port_kiss);
            }
            assert_eq!(b.samples_got.len(), 1, "old UDP port, v6={v6}");
            assert_eq!(b.misses.len(), expected_misses);

            b.feed(valid);
            assert_eq!(b.samples_got.len(), 2);
            assert_eq!(b.misses.len(), expected_misses);
        }
    }
}

// RFC 8633 §5.4. Every bit of the origin must match the value on the
// wire. Even the actual (unrandomized) TX time is an invalid cookie.
#[test]
fn rfc8633_s5_4_every_origin_bit_protects_the_pending_poll_from_kod() {
    for v6 in [false, true] {
        for code in [b"RATE", b"DENY", b"RSTR"] {
            let (mut b, q, peer) = rfc_poll(v6);
            let wrong = (0..64).map(|bit| q.t1() ^ (1u64 << bit)).chain([0, T0]);
            for origin in wrong {
                let mut packet = kod_reply(&q, peer, code);
                packet.pay[24..32].copy_from_slice(&origin.to_be_bytes());
                b.feed(packet);
                assert!(
                    b.misses.is_empty() && b.samples_got.is_empty(),
                    "v6={v6}, code={code:?}, origin={origin:#018x}"
                );
            }
            let actual = with_t1(&q, T0);
            let mut answer = good_reply(&actual, peer, SEC / 16);
            answer.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
            b.feed(answer);
            assert_eq!(b.samples_got.len(), 1);
            assert_eq!(b.samples_got[0].0.offset.raw() as u64, SEC / 16);
            assert!(b.misses.is_empty());
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2, "invalid KoD changed the burst");
        }
    }
}

// RFC 8633 §5.4 leaves the backoff algorithm to the implementation.
// The board doubles its own 16 s interval, independent of the signed
// poll exponent received. RFC 5905 §7.4 makes T2/T3 undefined in a KoD.
#[test]
fn rfc8633_s5_4_rate_never_adopts_an_untrusted_poll_exponent() {
    for v6 in [false, true] {
        for poll in 0..=u8::MAX {
            let (mut b, q, peer) = rfc_poll(v6);
            let mut rate = kod_reply(&q, peer, b"RATE");
            rate.pay[2] = poll;
            rate.pay[32..40].fill(poll);
            rate.pay[40..48].fill(!poll);
            b.feed(rate);
            assert_eq!(b.misses.len(), 1);
            assert!(b.samples_got.is_empty());
            b.advance(31 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 1, "early retry, poll={}", poll as i8);
            b.advance(SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2, "late retry, poll={}", poll as i8);
            assert_eq!(b.reqs[1].sec.wrapping_sub(q.sec), 32);
        }
    }
}

#[test]
fn rfc8633_s5_4_rate_reaches_the_local_cap_once_per_poll_across_era_rollover() {
    // Board policy starts at 16 s, backs off at most once per poll and
    // retains the capped interval on the first successful time sample.
    const TICK: u64 = SEC / 64;
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench_profile::<true, true>();
        b.set_ntp(0u64.wrapping_sub(15 * SEC));
        b.poll.set(U::from(4u8));
        b.rnd_seq = true;
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let mut last_kiss = None;
        for (i, gap) in [32, 64, 128, 256, 512, 1024, 1024, 1024]
            .into_iter()
            .enumerate()
        {
            let q = b.reqs[i].clone();
            let actual = b.ntp() + 17;
            b.confirm(q.t1(), actual);
            if let Some(old) = last_kiss.take() {
                b.feed(old);
                assert_eq!(b.misses.len(), i, "stale RATE closed request {i}");
            }
            if i < 7 {
                let mut rate = kod_reply(&q, peer, b"RATE");
                rate.pay[2] = if i % 2 == 0 { 0x7f } else { 0x80 };
                rate.pay[32..48].fill(0);
                b.feed(rate.clone());
                b.feed(rate.clone());
                last_kiss = Some(rate);
                assert_eq!(b.misses.len(), i + 1);
                assert!(b.samples_got.is_empty());
            } else {
                let mut good = good_reply(&with_t1(&q, actual), peer, SEC / 16);
                good.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
                b.feed(good);
                assert_eq!(b.samples_got.len(), 1);
                assert_eq!(b.samples_got[0].0.offset.raw() as u64, SEC / 16);
            }
            b.advance(u64::from(gap) * SEC - TICK, 1, 300);
            assert_eq!(b.reqs.len(), i + 1, "early retry before {gap} s");
            b.advance(TICK, 1, 300);
            assert_eq!(b.reqs.len(), i + 2, "late retry after {gap} s");
            assert_eq!(b.reqs[i + 1].sec.wrapping_sub(q.sec), gap);
        }
        assert_eq!(b.misses.len(), 7);
    }
}

#[test]
fn rfc5905_s7_4_unconfirmed_transmission_cannot_commit_a_kiss() {
    // The slot and Origin match, but the board has no TX completion.
    // Once the bounded wait expires, a late SFD must not revive the KoD.
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        for code in [b"RATE", b"DENY", b"RSTR"] {
            let mut b = bench_profile::<true, true>();
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.feed(kod_reply(&q, peer, code));
            b.run(150);
            b.confirm(q.t1(), T0 + 1);
            b.run(100);
            assert!(b.samples_got.is_empty() && b.misses.is_empty());
            let mut good = good_reply(&with_t1(&q, T0 + 1), peer, 0);
            good.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
            b.feed(good);
            assert_eq!(b.samples_got.len(), 1);
            assert_eq!(b.samples_got[0].0.offset.raw(), 0);
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2, "unconfirmed {code:?} changed the burst");
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn rfc5905_s7_4_experimental_and_near_match_kisses_do_not_disable_the_peer() {
    for v6 in [false, true] {
        for code in [
            b"X000", b"X123", b"XATE", b"XENY", b"XSTR", b"rate", b"DEN\0", b"RST ",
        ] {
            let (mut b, q, peer) = rfc_poll(v6);
            let mut kiss = kod_reply(&q, peer, code);
            kiss.pay[32..48].fill(0);
            b.feed(kiss);
            assert!(b.samples_got.is_empty());
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2, "kiss={code:?}");
            let retry = b.reqs[1].clone();
            let t1 = T0 + 2 * SEC;
            b.confirm(retry.t1(), t1);
            let mut answer = good_reply(&with_t1(&retry, t1), peer, 0);
            answer.pay[24..32].copy_from_slice(&retry.t1().to_be_bytes());
            b.feed(answer);
            assert_eq!(b.samples_got.len(), 1);
            assert_eq!(b.samples_got[0].0.offset.raw(), 0);
        }
    }
}

#[test]
fn rfc9748_s4_2_private_kiss_codes_preserve_normal_retry_and_recovery() {
    let mut codes = vec![*b"X\0\0\0"];
    for symbol in (b'0'..=b'9').chain(b'A'..=b'Z') {
        codes.extend([
            [b'X', symbol, 0, 0],
            [b'X', b'A', symbol, 0],
            [b'X', b'A', b'A', symbol],
        ]);
    }

    for v6 in [false, true] {
        for code in &codes {
            let (mut b, poll, peer) = rfc_poll(v6);
            let mut kiss = kod_reply(&poll, peer, code);
            kiss.pay[32..48].fill(0);
            b.feed(kiss);
            assert!(b.samples_got.is_empty(), "IPv6={v6}, code={code:?}");
            expect_next_poll(&mut b, 2 * SEC);

            let retry = b.reqs[1].clone();
            let t1 = T0 + 2 * SEC;
            b.confirm(retry.t1(), t1);
            let mut answer = good_reply(&with_t1(&retry, t1), peer, 0);
            answer.pay[24..32].copy_from_slice(&retry.t1().to_be_bytes());
            b.feed(answer);
            assert_eq!(b.samples_got.len(), 1, "IPv6={v6}, code={code:?}");
        }
    }
}

// RFC 5905 §§6,8. Build timestamps from an independent physical model.
// Neither network asymmetry nor the server's processing
// time should masquerade as an effect of wrapping the 32-bit seconds.
#[test]
fn rfc5905_s8_wire_asymmetry_and_clock_offset_across_the_era() {
    for v6 in [false, true] {
        for start in [T0, 0u64.wrapping_sub(SEC / 64)] {
            // Exercise both the classic 64-bit intermediate limit and
            // the wider accumulator near the signed first differences.
            let legacy_limit = 1i64 << 62;
            let near_half_era = i64::MAX - SEC as i64;
            for theta in [
                -near_half_era,
                -legacy_limit - 1,
                -legacy_limit + 1,
                -(SEC as i64) / 8,
                0,
                SEC as i64 / 8,
                legacy_limit - 1,
                legacy_limit + 1,
                near_half_era,
            ] {
                for (outward, back) in [
                    (1_000_000u64, 1_000_000u64),
                    (SEC / 32, 4000),
                    (4000, SEC / 32),
                ] {
                    for processing in [0u64, 7, SEC / 4] {
                        let peer = if v6 { PEER6 } else { PEER4 as u128 };
                        let mut b = bench_profile::<true, true>();
                        b.set_ntp(start);
                        b.rnd.set(U::from(0xface_b00cu64));
                        b.slot(0, peer, v6, true);
                        b.until_reqs(1, 300);
                        let q = b.reqs[0].clone();
                        let t1 = start + 101;
                        b.confirm(q.t1(), t1);
                        let t2 = t1.wrapping_add(outward).wrapping_add_signed(theta);
                        let t3 = t2.wrapping_add(processing);
                        let t4 = t1.wrapping_add(outward + processing + back);
                        let mut r = good_reply(&q, peer, 0);
                        r.pay[32..40].copy_from_slice(&t2.to_be_bytes());
                        r.pay[40..48].copy_from_slice(&t3.to_be_bytes());
                        r.rx_ts = t4;
                        b.feed(r);
                        assert!(b.misses.is_empty());
                        assert_eq!(b.samples_got.len(), 1);
                        let s = &b.samples_got[0].0;
                        assert_eq!(s.delay.raw() as u64, outward + back);
                        assert_eq!(
                            s.offset.raw() as u64 as i64,
                            theta + (outward as i64 - back as i64) / 2
                        );
                        assert_eq!(s.t4.raw() as u64, t4);
                    }
                }
            }
        }
    }
}

// RFC 5905 §8: the local system precision is the lower bound on measured
// delay, including when a frequency difference produces a negative result.
#[test]
fn rfc5905_s8_round_trip_delay_has_a_local_precision_floor() {
    for v6 in [false, true] {
        for (exponent, floor) in [(-32i8, 1u64), (-24, 256), (-16, 65536), (-8, 1 << 24)] {
            for raw in [-10_000, 0, floor as i64 - 1, floor as i64, floor as i64 + 1] {
                let (mut client, request, peer) = rfc_poll(v6);
                client.prec.set(U::from(exponent as u8));
                let residence = SEC / 8;
                let mut reply = good_reply(&request, peer, 0);
                reply.pay[3] = (-12i8) as u8;
                reply.pay[32..40].copy_from_slice(&T0.to_be_bytes());
                reply.pay[40..48].copy_from_slice(&(T0 + residence).to_be_bytes());
                reply.rx_ts = (T0 + residence).wrapping_add_signed(raw);
                client.feed(reply);
                assert_eq!(client.samples_got.len(), 1);
                assert_eq!(
                    client.samples_got[0].0.delay.raw() as u64,
                    raw.max(floor as i64) as u64,
                    "v6={v6}, precision={exponent}, raw={raw}"
                );
            }
        }
    }
}

fn add_unknown_extensions(bytes: &mut Vec<u8>, lengths: &[usize]) {
    for (i, &length) in lengths.iter().enumerate() {
        bytes.extend_from_slice(&(0xf900u16 + i as u16).to_be_bytes());
        bytes.extend_from_slice(&(length as u16).to_be_bytes());
        // Include header-like values in the opaque data.
        bytes.extend(b"RATE".iter().cycle().take(length - 4));
    }
}

// MTU 1500 with ordinary IPv4 or IPv6 headers, UDP and the NTP header.
// Cover one long field and the maximum number of minimum-sized fields.
fn mtu_extensions(v6: bool, many: bool) -> Vec<usize> {
    let remaining = 1500 - if v6 { 40 } else { 20 } - 8 - 48;
    let count = if many { (remaining - 28) / 16 } else { 0 };
    let mut fields = vec![16; count];
    fields.push(remaining - count * 16);
    fields
}

mod ntp_extension_tails {
    include!("ntp_extension_tails.rs");
}

fn check_opaque_reply_tails<const WIDE: bool, const TAGGED: bool>() {
    for v6 in [false, true] {
        for (case, tail) in ntp_extension_tails::cases() {
            let accepted = !WIDE || ntp_extension_tails::valid(&tail);
            let peer = if v6 { PEER6 } else { PEER4 as u128 };
            let mut b = bench_profile::<WIDE, TAGGED>();
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let request = b.reqs[0].clone();
            if TAGGED {
                b.confirm(request.t1(), T0);
            }
            let mut reply = rfc_time_reply(&request, T0);
            reply.pay.extend(tail);
            let mut bad = reply.clone();
            bad.err = true;
            b.feed(bad);
            assert!(b.samples_got.is_empty() && b.misses.is_empty(), "{case}");
            b.feed(reply.clone());
            if !accepted {
                assert!(b.samples_got.is_empty() && b.misses.is_empty(), "{case}");
                reply.pay.truncate(48);
                b.feed(reply.clone());
            }
            assert_eq!(b.samples_got.len(), 1, "{case}, IPv6={v6}");
            check_good(&b.samples_got[0].0, &with_t1(&request, T0), &reply, 0);
        }
    }
}

#[test]
fn rfc7822_s3_unsigned_native_client_validates_each_field_and_can_recover() {
    check_opaque_reply_tails::<false, false>();
    check_opaque_reply_tails::<true, false>();
    check_opaque_reply_tails::<true, true>();
}

fn check_kiss_tail_matrix<const WIDE: bool, const TAGGED: bool>() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for (case, tail) in ntp_extension_tails::cases() {
            let accepted = !WIDE || ntp_extension_tails::valid(&tail);
            let mut bench = bench_profile::<WIDE, TAGGED>();
            bench.poll.set(U::from(4u8));
            bench.slot(0, peer, v6, true);
            bench.until_reqs(1, 300);
            let request = bench.reqs[0].clone();
            if TAGGED {
                bench.confirm(request.t1(), T0);
            }
            let mut kiss = kod_reply(&request, peer, b"RATE");
            kiss.pay.extend(tail);
            let mut bad_checksum = kiss.clone();
            bad_checksum.err = true;
            bench.feed(bad_checksum);
            let mut wrong_origin = kiss.clone();
            wrong_origin.pay[31] ^= 1;
            bench.feed(wrong_origin);
            assert!(
                bench.samples_got.is_empty() && bench.misses.is_empty(),
                "{case}"
            );
            bench.feed(kiss.clone());
            if !accepted {
                assert!(bench.samples_got.is_empty() && bench.misses.is_empty(), "{case}");
                kiss.pay.truncate(48);
                bench.feed(kiss);
            }
            assert!(bench.samples_got.is_empty(), "{case}");
            assert_eq!(bench.misses.len(), 1, "{case}");
            expect_next_poll(&mut bench, 32 * SEC);
        }
    }
}

#[test]
fn rfc7822_s3_opaque_trailers_do_not_bypass_kiss_validation() {
    check_kiss_tail_matrix::<false, false>();
    check_kiss_tail_matrix::<true, false>();
    check_kiss_tail_matrix::<true, true>();
}

#[test]
fn rfc7822_s3_second_header_in_unknown_field_cannot_override_a_time_reply() {
    for v6 in [false, true] {
        let (mut bench, request, peer) = rfc_poll(v6);
        let original = rfc_time_reply(&request, T0);
        let mut reply = original.clone();
        reply.pay.extend([0xf9, 0, 0, 52]);
        reply.pay.extend(kod_reply(&request, peer, b"DENY").pay);
        bench.feed(reply);
        assert!(bench.misses.is_empty());
        assert_eq!(bench.samples_got.len(), 1);
        check_good(
            &bench.samples_got[0].0,
            &with_t1(&request, T0),
            &original,
            0,
        );
        expect_next_poll(&mut bench, 2 * SEC);
    }
}

fn check_mtu_reply<const WIDE: bool, const TAGGED: bool>() {
    for v6 in [false, true] {
        for many in [false, true] {
            let mut b = bench_profile::<WIDE, TAGGED>();
            let peer = if v6 { PEER6 } else { PEER4 as u128 };
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            if TAGGED {
                b.confirm(q.t1(), T0);
            }
            let mut reply = rfc_time_reply(&q, T0);
            add_unknown_extensions(&mut reply.pay, &mtu_extensions(v6, many));
            assert_eq!(reply.pay.len(), if v6 { 1452 } else { 1472 });
            let mut bad = reply.clone();
            bad.err = true;
            b.feed(bad);
            assert!(b.samples_got.is_empty() && b.misses.is_empty());
            b.feed(reply.clone());
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &with_t1(&q, T0), &reply, 0);
        }
    }
}

#[test]
fn rfc7822_s3_mtu_extension_chains_are_drained_before_accepting_a_sample() {
    check_mtu_reply::<false, false>();
    check_mtu_reply::<true, false>();
    check_mtu_reply::<true, true>();
}

#[test]
fn rfc7822_s3_unsigned_minimum_length_depends_on_field_position() {
    // All lengths are inclusive of the field header and aligned to a word.
    let cases = [
        (12, false, false),
        (16, true, false),
        (20, true, false),
        (24, true, false),
        (28, true, true),
        (32, true, true),
    ];
    for v6 in [false, true] {
        for (length, valid_inside, valid_at_end) in cases {
            for (fields, valid) in [([length, 28], valid_inside), ([28, length], valid_at_end)] {
                let (mut b, request, _) = rfc_poll(v6);
                let base = rfc_time_reply(&request, T0);
                let mut reply = base.clone();
                add_unknown_extensions(&mut reply.pay, &fields);
                b.feed(reply);
                assert_eq!(
                    b.samples_got.len(),
                    usize::from(valid),
                    "v6={v6}, fields={fields:?}"
                );
                assert!(b.misses.is_empty());
                if !valid {
                    b.feed(base);
                    assert_eq!(b.samples_got.len(), 1);
                }
            }
        }
    }
}

#[test]
fn rfc7822_s3_invalid_inner_length_rejects_an_mtu_sized_reply() {
    for v6 in [false, true] {
        let (mut b, request, _) = rfc_poll(v6);
        let mut valid = rfc_time_reply(&request, T0);
        let lengths = mtu_extensions(v6, true);
        add_unknown_extensions(&mut valid.pay, &lengths);
        assert_eq!(valid.pay.len(), if v6 { 1452 } else { 1472 });

        for field in [1, lengths.len() / 2, lengths.len() - 2] {
            let start = 48 + lengths[..field].iter().sum::<usize>();
            for bad_length in [0u16, 12, 65_532] {
                let mut malformed = valid.clone();
                malformed.pay[start + 2..start + 4].copy_from_slice(&bad_length.to_be_bytes());
                b.feed(malformed);
                assert!(
                    b.samples_got.is_empty() && b.misses.is_empty(),
                    "field={field}, length={bad_length}, v6={v6}"
                );
            }
        }

        b.feed(valid.clone());
        assert_eq!(b.samples_got.len(), 1);
        assert!(b.misses.is_empty());
        check_good(&b.samples_got[0].0, &with_t1(&request, T0), &valid, 0);
    }
}

#[test]
fn rfc7822_s3_mtu_queries_do_not_expand_time_or_rate_responses() {
    for v6 in [false, true] {
        for many in [false, true] {
            let (_b, mut q, _) = rfc_poll(v6);
            add_unknown_extensions(&mut q.bytes, &mtu_extensions(v6, many));
            q.len = q.bytes.len() as u16;
            assert_eq!(q.len, if v6 { 1452 } else { 1472 });
            for service in [Service::Locked, Service::OverLimit] {
                let r = rfc_exchange(&q, service, T0 + 1, T0 + 2, T0 + 3);
                assert_eq!(r.pay.len(), 48);
                assert_eq!(&r.pay[24..32], &q.t1().to_be_bytes());
                if matches!(service, Service::OverLimit) {
                    assert_eq!(r.pay[1], 0);
                    assert_eq!(&r.pay[12..16], b"RATE");
                } else {
                    assert_eq!(r.pay[1], 2);
                    assert_eq!(&r.pay[40..48], &(T0 + 2).to_be_bytes());
                }
            }
        }
    }
}

#[test]
fn rfc7822_s3_unknown_field_data_cannot_override_a_kiss_or_its_origin() {
    for v6 in [false, true] {
        let (mut b, q, peer) = rfc_poll(v6);
        let mut rate = kod_reply(&q, peer, b"RATE");
        let fake = kod_reply(&q, peer, b"DENY");
        add_unknown_extensions(&mut rate.pay, &[16, 52]);
        rate.pay[68..].copy_from_slice(&fake.pay);
        let mut bad = rate.clone();
        bad.pay[24] ^= 1;
        b.feed(bad);
        assert!(b.samples_got.is_empty() && b.misses.is_empty());
        b.feed(rate);
        assert_eq!(b.misses.len(), 1);
        expect_next_poll(&mut b, 32 * SEC);
        assert_eq!(b.misses.len(), 1);
    }
}

// RFC 7822 §3 (updated §7.5.1.4 of RFC 5905). Without a MAC, the
// final field is at least 28 octets, preceding fields at least 16.
// This client skips unknown fields; their contents cannot alter the
// 48-byte header, and the UDP error on the very last word still wins.
#[test]
fn rfc7822_s3_unknown_extension_chains_are_skipped_through_the_last_word() {
    for v6 in [false, true] {
        for lengths in [&[28usize][..], &[16, 28], &[16, 20, 32], &[64, 128, 28]] {
            let (mut b, q, peer) = rfc_poll(v6);
            let actual = with_t1(&q, T0);
            let mut reply = good_reply(&actual, peer, SEC / 32);
            reply.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
            add_unknown_extensions(&mut reply.pay, lengths);
            let mut bad = reply.clone();
            bad.err = true;
            b.feed(bad);
            assert!(b.samples_got.is_empty() && b.misses.is_empty());
            b.feed(reply.clone());
            assert!(b.misses.is_empty());
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &actual, &reply, 0);
        }
    }
}
