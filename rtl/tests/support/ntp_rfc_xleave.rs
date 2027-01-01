// SPDX-License-Identifier: Apache-2.0
// RFC 9769 §2, loss recovery. For each of five consecutive exchanges:
// 0 = delivered, 1 = lost request, 2 = lost response, 3 = TX unconfirmed.
// The client retains only its last delivered T2. Independently track
// whether that pair is still usable at the server.
#[test]
fn rfc9769_s2_all_five_poll_loss_sequences_recover_after_two_deliveries() {
    for pattern in 0u32..1024 {
        with_xleave(LAT, |poll, _| {
            let start = 12345u64.wrapping_sub(3 * SECOND);
            let mut cookie = start;
            let mut available = Some(start + 77);
            let first = poll(IP, start, 0, false, available);
            assert_eq!(first, (start, start + LAT, 0));
            for step in 0..7 {
                let event = (pattern >> (step * 2)) & 3;
                if event == 1 {
                    continue;
                }
                let now = start.wrapping_add((step + 1) * SECOND);
                let actual = now.wrapping_add(101 + step);
                let confirmation = (event != 3).then_some(actual);
                let (rx, tx, flags) = poll(IP, now, cookie, false, confirmation);
                let expected = available.take();
                assert_eq!(
                    (rx, tx, flags & 12),
                    (
                        now,
                        expected.unwrap_or_else(|| now.wrapping_add(LAT)),
                        if expected.is_some() { 8 } else { 4 }
                    ),
                    "pattern {pattern:010b}, step {step}"
                );
                if step == 6 {
                    assert_eq!(flags & 8, 8, "no recovery for {pattern:010b}");
                }
                if event == 0 {
                    cookie = rx;
                    available = Some(actual);
                }
            }
        });
    }
}

#[test]
fn rfc9769_s2_unconfirmed_response_cannot_borrow_the_previous_sfd() {
    with_xleave(LAT, |poll, _| {
        poll(IP, SECOND, 0, false, Some(SECOND + 33));
        poll(IP, 2 * SECOND, 0, false, None);
        let (_, tx, flags) = poll(IP, 3 * SECOND, 2 * SECOND, false, Some(3 * SECOND + 107));
        assert_eq!((tx, flags & 12), (3 * SECOND + LAT, 4));
        // The first pair was confirmed and moved to the secondary entry.
        let (_, tx, flags) = poll(IP, 4 * SECOND, SECOND, false, None);
        assert_eq!((tx, flags & 12), (SECOND + 33, 8));
    });
}

#[test]
fn rfc9769_s2_completion_cookie_must_match_every_saved_receive_bit() {
    for bit in 0..64 {
        let mut first_completion = true;
        with_xleave_completion_cookie(
            LAT,
            false,
            |t2| {
                if std::mem::take(&mut first_completion) {
                    t2 ^ (1u64 << bit)
                } else {
                    t2
                }
            },
            |poll, _| {
                let first = u64::MAX - SECOND;
                let next = first.wrapping_add(2 * SECOND);
                poll(IP, first, 0, false, Some(first + 73));
                let (_, tx, flags) = poll(IP, next, first, false, Some(next + 89));
                assert_eq!((tx, flags & 12), (next + LAT, 4), "completion bit {bit}");
                let (_, tx, flags) = poll(IP, next + SECOND, next, false, None);
                assert_eq!((tx, flags & 12), (next + 89, 8), "recovery after bit {bit}");
            },
        );
    }
}

#[test]
fn rfc9769_s2_collision_with_previous_tx_is_rejected_only_at_equality() {
    for delta in [0, 1, 2] {
        with_xleave(LAT, |poll, _| {
            let first = SECOND;
            let sfd = first + 317;
            poll(IP, first, 0, false, Some(sfd));
            let now = sfd - 1 + delta;
            let (rx, tx, flags) = poll(IP, now, first, false, None);
            assert_ne!(rx, tx);
            if now == sfd {
                assert_eq!((tx, flags & 12), (now + LAT, 4));
            } else {
                assert_eq!((tx, flags & 12), (sfd, 8));
            }
        });
    }
}

#[test]
fn rfc9769_s2_ambiguous_t3_fallback_does_not_consume_the_pair() {
    let first = u64::MAX - SECOND;
    let sfd = first.wrapping_add(2 * SECOND);
    for prefill in [false, true] {
        with_xleave(LAT, |poll, _| {
            poll(IP, first, 0, false, Some(sfd));
            if prefill {
                // Fill the current entry with an unconfirmed response,
                // retaining the confirmed pair in the second entry.
                poll(IP, first + 100, 0, false, None);
            }
            let (rx, tx, flags) = poll(IP, sfd, first, false, Some(sfd + 111));
            assert_eq!((rx, tx, flags & 12), (sfd, sfd + LAT, 4));
            let (rx, tx, flags) = poll(IP, sfd + 1, first, false, Some(sfd + 222));
            assert_eq!((rx, tx, flags & 12), (sfd + 1, sfd, 8));
            let (rx, tx, flags) = poll(IP, sfd + 2, first, false, None);
            assert_eq!((rx, tx, flags & 12), (sfd + 2, sfd + 2 + LAT, 4));
        });
    }
}

// RFC 9769 §5. A basic-only client accidentally requests interleaved
// replies but ignores them, retaining its last accepted receive time.
#[test]
fn rfc9769_s5_accidental_interleaving_cannot_starve_a_basic_client() {
    with_xleave(LAT, |poll, _| {
        let start = 12345u64.wrapping_sub(16 * SECOND);
        let mut accepted = 0;
        let mut cookie = 0;
        let mut saved_tx = 0;
        for i in 0..33 {
            let at = start.wrapping_add(i * SECOND);
            let actual = at.wrapping_add(711 + i);
            let (rx, tx, flags) = poll(IP, at, cookie, false, Some(actual));
            assert_ne!(rx, tx);
            if flags & 8 == 0 {
                assert_eq!(tx, at.wrapping_add(LAT));
                cookie = rx;
                saved_tx = actual;
                accepted += 1;
            } else {
                assert_eq!(tx, saved_tx);
            }
            assert!(accepted >= (i + 2) / 2, "lost two replies by poll {i}");
        }
        assert_eq!(accepted, 17);
    });
}

#[test]
fn rfc9769_s2_every_origin_bit_selects_the_exact_saved_pair() {
    let first = 0xffff_ffff_0123_4567u64;
    let second = first.wrapping_add(SECOND);
    for bit in 0..64 {
        with_xleave(LAT, |poll, _| {
            poll(IP, first, 0, false, Some(first + 73));
            let bad = first ^ (1u64 << bit);
            let (_, tx, flags) = poll(IP, second, bad, false, Some(second + 87));
            assert_eq!(flags & 12, 4, "bit {bit}");
            assert_eq!(tx, second + LAT);
            // The incorrect Origin cannot spend the original pair.
            let (_, tx, flags) = poll(IP, second + SECOND, first, false, None);
            assert_eq!((tx, flags & 12), (first + 73, 8), "bit {bit}");
        });
    }
}

#[test]
fn rfc9769_s2_two_saved_pairs_can_each_be_used_once_in_either_order() {
    for order in [[0usize, 1], [1, 0]] {
        with_xleave(LAT, |poll, _| {
            let times = [SECOND, 2 * SECOND];
            let stamps = [SECOND + 61, 2 * SECOND + 997];
            for i in 0..2 {
                poll(IP, times[i], 0, false, Some(stamps[i]));
            }
            for (step, i) in order.into_iter().chain(order).enumerate() {
                let now = (3 + step as u64) * SECOND;
                let (_, tx, flags) = poll(IP, now, times[i], false, Some(now + 531));
                if step < 2 {
                    assert_eq!((tx, flags & 12), (stamps[i], 8));
                } else {
                    assert_eq!((tx, flags & 12), (now + LAT, 4));
                }
            }
        });
    }
}

#[test]
fn rfc9769_s2_second_way_expires_at_the_same_tick_as_the_first() {
    for delta in [0, 1] {
        with_xleave(LAT, |poll, _| {
            let first = u64::MAX - SECOND * 128;
            let at = first.wrapping_add(2048 * SECOND) - delta;
            poll(IP, first, 0, false, Some(first + 73));
            poll(IP, first + SECOND, 0, false, Some(first + SECOND + 87));
            let (_, tx, flags) = poll(IP, at, first, false, Some(at + 39));
            if delta == 1 {
                assert_eq!((tx, flags & 13), (first + 73, 8));
            } else {
                assert_eq!((tx, flags & 13), (at + LAT, 5));
            }
            // The younger pair has not expired, even on an eviction.
            let (_, tx, flags) = poll(IP, at + 100, first + SECOND, false, None);
            assert_eq!((tx, flags & 12), (first + SECOND + 87, 8));
        });
    }
}

#[test]
fn rfc9769_s6_colliding_addresses_cannot_exchange_saved_pairs() {
    use ntp_fpga::tx_words32::peer_slot;
    for bit in 0..16 {
        let other = IP ^ (0x0001_0001u128 << bit);
        let slot = |ip| peer_slot(U::new(ip), Bit::Zero).raw();
        assert_eq!(slot(IP), slot(other));
        with_xleave(LAT, |poll, _| {
            poll(IP, SECOND, 0, false, Some(SECOND + 99));
            let (_, tx, flags) = poll(other, 2 * SECOND, SECOND, false, Some(2 * SECOND + 101));
            assert_eq!((tx, flags & 12), (2 * SECOND + LAT, 4));
            let (_, tx, flags) = poll(IP, 3 * SECOND, SECOND, false, None);
            assert_eq!((tx, flags & 12), (SECOND + 99, 8));
            let (_, tx, flags) = poll(other, 4 * SECOND, 2 * SECOND, false, None);
            assert_eq!((tx, flags & 12), (2 * SECOND + 101, 8));
        });
    }
}

#[test]
fn rfc9769_s6_ipv6_collisions_keep_each_confirmed_pair_with_its_source() {
    use ntp_fpga::tx_words32::peer_slot;
    const SOURCE: u128 = 0x2001_0db8_0001_0002_0003_0004_0005_0006;
    let slot = |ip| peer_slot(U::new(ip), Bit::One).raw();
    for bit in 0..16 {
        let other = SOURCE ^ ((1u128 << 32 | 1u128 << 96) << bit);
        assert_eq!(slot(SOURCE), slot(other));
        with_xleave_completion_cookie(LAT, true, |cookie| cookie, |poll, _| {
            poll(SOURCE, SECOND, 0, false, Some(SECOND + 99));
            let (_, tx, flags) = poll(other, 2 * SECOND, SECOND, false, Some(2 * SECOND + 101));
            assert_eq!((tx, flags & 12), (2 * SECOND + LAT, 4));
            let (_, tx, flags) = poll(other, 3 * SECOND, 2 * SECOND, false, None);
            assert_eq!((tx, flags & 12), (2 * SECOND + 101, 8));
            let (_, tx, flags) = poll(SOURCE, 4 * SECOND, SECOND, false, None);
            assert_eq!((tx, flags & 12), (SECOND + 99, 8));
        });
    }
}

#[test]
fn rfc9769_s5_repeated_receive_time_cannot_rebind_the_original_sfd() {
    with_xleave(LAT, |poll, _| {
        poll(IP, SECOND, 0, false, Some(SECOND + 33));
        let (_, tx, flags) = poll(IP, SECOND, SECOND, false, Some(SECOND + 97));
        assert_eq!((tx, flags & 12), (SECOND + LAT, 4));
        let (_, tx, flags) = poll(IP, 2 * SECOND, SECOND, false, Some(2 * SECOND + 81));
        assert_eq!((tx, flags & 12), (2 * SECOND + LAT, 4));
        let (_, tx, flags) = poll(IP, 3 * SECOND, 2 * SECOND, false, None);
        assert_eq!((tx, flags & 12), (2 * SECOND + 81, 8));
    });
}

#[test]
fn rfc9769_s2_reset_requires_a_fresh_classic_exchange_with_or_without_late_tx() {
    for v6 in [false, true] {
        let peer = if v6 { 0x2001_0db8_0000_0000_0000_0000_0000_0202 } else { IP };
        for pending in [false, true] {
            for wait_for_cache in [false, true] {
                with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, reset| {
                    let first = 100 * SECOND;
                    let old_sfd = first + 55;
                    let completed = (!pending).then_some(old_sfd);
                    assert_eq!(poll(peer, first, 0, false, completed), (first, first + LAT, 0));

                    reset.set(Some(XlAction::Reset {
                        late_completion: pending.then_some((first, old_sfd)),
                        wait_for_cache,
                    }));
                    let second = first + SECOND;
                    let second_sfd = second + 77;
                    assert_eq!(
                        poll(peer, second, first, false, Some(second_sfd)),
                        (second, second + LAT, 4),
                        "pre-reset pair was usable, v6={v6}, pending={pending}, wait={wait_for_cache}"
                    );

                    let third = second + SECOND;
                    if wait_for_cache {
                        assert_eq!(poll(peer, third, second, false, None), (third, second_sfd, 8));
                    } else {
                        // A reply sent during initialization cannot seed the cache.
                        let third_sfd = third + 99;
                        assert_eq!(
                            poll(peer, third, second, false, Some(third_sfd)),
                            (third, third + LAT, 4)
                        );
                        let fourth = third + SECOND;
                        assert_eq!(poll(peer, fourth, third, false, None), (fourth, third_sfd, 8));
                    }
                });
            }
        }
    }
}

#[test]
fn rfc9769_s2_last_read_sees_tx_confirmation_after_the_cookie_comparison() {
    for (v6, peer) in [(false, IP), (true, 0x2001_0db8_0001_0002_0003_0004_0005_0006)] {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            let tx = SECOND + 53;
            assert_eq!(poll(peer, SECOND, 0, false, None).2, 0);
            next.set(Some(XlAction::ConfirmBeforeDecision(tx)));
            assert_eq!(poll(peer, 2 * SECOND, SECOND, false, None), (2 * SECOND, tx, 8));
            let now = 3 * SECOND;
            assert_eq!(poll(peer, now, SECOND, false, None), (now, now + LAT, 4));
        });
    }
}

#[test]
fn rfc9769_s2_tx_during_metadata_stall_is_usable_only_on_a_later_poll() {
    for (v6, peer) in [(false, IP), (true, 0x2001_0db8_0001_0002_0003_0004_0005_0006)] {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            let tx = SECOND + 57;
            // Fill both slots of the metadata channel. The extra poll
            // uses a different set and cannot supply the requested pair.
            next.set(Some(XlAction::QueueMeta));
            poll(peer ^ 1, SECOND / 2, 0, false, None);
            next.set(Some(XlAction::QueueMeta));
            poll(peer, SECOND, 0, false, None);
            next.set(Some(XlAction::ConfirmDuringStall(tx)));
            let now = 2 * SECOND;
            assert_eq!(poll(peer, now, SECOND, false, Some(now + 83)), (now, now + LAT, 4));
            // The late pair moved to the second way. Consuming it must
            // still promote the confirmed primary exactly once.
            assert_eq!(poll(peer, 3 * SECOND, SECOND, false, None), (3 * SECOND, tx, 8));
            assert_eq!(poll(peer, 4 * SECOND, now, false, None), (4 * SECOND, now + 83, 8));
            assert_eq!(poll(peer, 5 * SECOND, SECOND, false, None).2, 4);
            assert_eq!(poll(peer, 6 * SECOND, now, false, None).2, 4);
        });
    }
}

#[test]
fn rfc9769_s2_stalled_hit_preserves_the_other_way_and_cannot_replay() {
    let pairs = [(IP, SECOND, SECOND + 61), (IP ^ 0x0001_0001, 2 * SECOND, 2 * SECOND + 73)];
    for i in [0, 1] {
        with_xleave_control(LAT, false, |cookie| cookie, |poll, _, next| {
            for (peer, rx, tx) in pairs {
                next.set(Some(XlAction::QueueMeta));
                poll(peer, rx, 0, false, Some(tx));
            }
            let (peer, rx, tx) = pairs[i];
            next.set(Some(XlAction::Stall));
            assert_eq!(poll(peer, 3 * SECOND, rx, false, None), (3 * SECOND, tx, 8));
            assert_eq!(poll(peer, 4 * SECOND, rx, false, None).2, 4);
            let (other, rx, tx) = pairs[1 - i];
            assert_eq!(poll(other, 5 * SECOND, rx, false, None), (5 * SECOND, tx, 8));
        });
    }
}

#[test]
fn rfc9769_s2_repeated_alarm_time_cannot_confirm_a_later_unconfirmed_reply() {
    for (v6, peer) in CLOCK_PEERS {
        with_xleave_completion_cookie(LAT, v6, |cookie| cookie, |poll, sync| {
            // An alarm response produces a real SFD but no reusable context.
            // A backward step can reproduce its T2 exactly after recovery.
            sync.set(Bit::Zero);
            poll(peer, SECOND, 0, false, Some(SECOND + 33));
            sync.set(Bit::One);
            poll(peer, SECOND, 0, true, None);
            let (_, tx, flags) = poll(peer, 2 * SECOND, SECOND, true, Some(2 * SECOND + 81));
            assert_eq!((tx, flags & 12), (2 * SECOND + LAT, 4));
            let (_, tx, flags) = poll(peer, 3 * SECOND, 2 * SECOND, true, None);
            assert_eq!((tx, flags & 12), (2 * SECOND + 81, 8));
        });
    }
}
