// SPDX-License-Identifier: Apache-2.0
// RFC 5905 §§6–8. Internal fixed-point values and the wire header are
// checked independently of the Python exchange vectors.

fn check_wide_timestamp_differences<const WIDE: bool, const TAGGED: bool>() {
    let start = 0u64.wrapping_sub(SEC / 64);
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for theta in [i64::MIN + 4096, -(1i64 << 62), 1 << 62, i64::MAX - 4096] {
            for (out, back) in [(747u64, 124), (124, 747)] {
                let mut b = bench_profile::<WIDE, TAGGED>();
                b.set_ntp(start);
                b.slot(0, peer, v6, true);
                b.until_reqs(1, 300);
                let q = b.reqs[0].clone();
                let t1 = if TAGGED { start + 53 } else { start };
                if TAGGED {
                    b.confirm(q.t1(), t1);
                }
                let processing = SEC / 32;
                let t2 = t1.wrapping_add_signed(theta).wrapping_add(out);
                let t3 = t2.wrapping_add(processing);
                let t4 = t1.wrapping_add(out + processing + back);
                let mut reply = rfc_time_reply(&q, t1);
                reply.pay[32..40].copy_from_slice(&t2.to_be_bytes());
                reply.pay[40..48].copy_from_slice(&t3.to_be_bytes());
                reply.rx_ts = t4;
                b.feed(reply);
                assert_eq!(b.samples_got.len(), 1);
                assert!(b.misses.is_empty());
                let s = &b.samples_got[0].0;
                // First-order differences fit in i64. Their sum does
                // not. An odd difference exercises rounding downward.
                let offset = theta + (out as i64 - back as i64).div_euclid(2);
                assert_eq!(s.offset.raw() as u64 as i64, offset);
                assert_eq!(s.delay.raw() as u64, out + back);
                assert_eq!(s.t4.raw() as u64, t4);
            }
        }
    }
}

#[test]
fn rfc5905_s8_first_order_differences_are_widened_before_averaging() {
    check_wide_timestamp_differences::<false, false>();
    check_wide_timestamp_differences::<true, false>();
    check_wide_timestamp_differences::<true, true>();
}

fn check_subtick_offset_rounding<const WIDE: bool, const TAGGED: bool>() {
    const START: u64 = u64::MAX - 0x7ff;
    const BACK: u64 = 512;
    const RESIDENCE: u64 = 4096;
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for bias in [-64i64, 0, 64] {
            for asymmetry in -17i64..=17 {
                let mut b = bench_profile::<WIDE, TAGGED>();
                b.set_ntp(START);
                b.slot(0, peer, v6, true);
                b.until_reqs(1, 300);
                let q = b.reqs[0].clone();
                if TAGGED {
                    b.confirm(q.t1(), START);
                }
                let outward = BACK.wrapping_add_signed(asymmetry);
                let t2 = START.wrapping_add(outward).wrapping_add_signed(bias);
                let t3 = t2.wrapping_add(RESIDENCE);
                let t4 = START.wrapping_add(outward + RESIDENCE + BACK);
                let mut r = rfc_time_reply(&q, START);
                r.pay[32..40].copy_from_slice(&t2.to_be_bytes());
                r.pay[40..48].copy_from_slice(&t3.to_be_bytes());
                r.rx_ts = t4;
                b.feed(r);

                assert_eq!(b.samples_got.len(), 1);
                let sample = &b.samples_got[0].0;
                let expected = bias + asymmetry.div_euclid(2);
                assert_eq!(
                    sample.offset.raw() as u64 as i64,
                    expected,
                    "bias={bias}, asymmetry={asymmetry}, IPv6={v6}"
                );
                assert_eq!(sample.delay.raw(), u128::from(outward + BACK));
                assert_eq!(sample.t4.raw(), u128::from(t4));
            }
        }
    }
}

#[test]
fn rfc5905_s8_subtick_rounding_is_consistent_across_era_and_client_widths() {
    check_subtick_offset_rounding::<false, false>();
    check_subtick_offset_rounding::<true, false>();
    check_subtick_offset_rounding::<true, true>();
}

fn check_wire_metadata<const WIDE: bool, const TAGGED: bool>(v6: bool, base: u8) {
    let mut b = bench_profile::<WIDE, TAGGED>();
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    if TAGGED {
        b.confirm(q.t1(), T0);
    }
    let mut r = rfc_time_reply(&q, T0);
    // Distinct octets exercise network byte order in all three words.
    let root_delay = u32::from_be_bytes([base, 0x17, !base, 0x3e]);
    let root_disp = u32::from_be_bytes([!base, 0x26, base, 0xb5]);
    let ref_id = u32::from_be_bytes([0x61, base, 0x8a, !base]);
    for (field, value) in [(4, root_delay), (8, root_disp), (12, ref_id)] {
        r.pay[field..field + 4].copy_from_slice(&value.to_be_bytes());
    }
    let li = base % 3;
    let stratum = 1 + base % 15;
    r.pay[0] = (li << 6) | (if base & 1 == 0 { 4 } else { 3 } << 3) | 4;
    r.pay[1] = stratum;
    r.pay[2] = !base; // Poll cannot influence the current time sample.
    r.pay[3] = base;
    b.feed(r.clone());
    assert_eq!(b.samples_got.len(), 1);
    assert!(b.misses.is_empty());
    check_good(&b.samples_got[0].0, &with_t1(&q, T0), &r, 0);
}

#[test]
fn rfc5905_a5_1_1_client_rejects_reference_time_later_than_transmit() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let ms = SEC / 1000;
        // Put T3 on either side of the wrap. The reference time may cross
        // that boundary in either direction by two least-significant units.
        for t3 in [u64::MAX, 1] {
            let t1 = t3.wrapping_sub(2 * ms);
            for reference in [0, t3.wrapping_sub(2), t3, t3.wrapping_add(2)] {
                let mut b = bench_profile::<true, true>();
                b.set_ntp(t1);
                b.slot(0, peer, v6, true);
                b.until_reqs(1, 300);
                let q = b.reqs[0].clone();
                b.confirm(q.t1(), t1);

                let mut r = rfc_time_reply(&q, t1);
                assert_eq!(&r.pay[40..48], &t3.to_be_bytes());
                r.pay[16..24].copy_from_slice(&reference.to_be_bytes());
                b.feed(r.clone());
                if reference == t3.wrapping_add(2) {
                    assert!(b.samples_got.is_empty() && b.misses.is_empty());
                    r.pay[16..24].copy_from_slice(&t3.to_be_bytes());
                    b.feed(r.clone());
                }
                assert_eq!(b.samples_got.len(), 1, "T3={t3:#x}, ref={reference:#x}");
                check_good(&b.samples_got[0].0, &with_t1(&q, t1), &r, 0);
                assert!(b.misses.is_empty());
            }
        }
    }
}

#[test]
fn rfc5905_s7_3_wire_metadata_is_independent_of_version_and_precision_boundaries() {
    for v6 in [false, true] {
        for base in [0, 1, 2, 0x7f, 0x80, 0xdf, 0xe0, 0xe1, 0xfe, 0xff] {
            check_wire_metadata::<false, false>(v6, base);
            check_wire_metadata::<true, false>(v6, base);
            check_wire_metadata::<true, true>(v6, base);
        }
    }
}

fn check_short_reply<const WIDE: bool, const TAGGED: bool>(v6: bool, kiss: bool) {
    let mut b = bench_profile::<WIDE, TAGGED>();
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    if TAGGED {
        b.confirm(q.t1(), T0);
    }
    let valid = rfc_time_reply(&q, T0);
    let candidate = if kiss {
        kod_reply(&q, peer, b"DENY")
    } else {
        valid.clone()
    };
    // Every nonempty prefix, including all partial final word sizes.
    // The transport drops an empty UDP payload before the NTP client.
    for len in 1..48 {
        let mut truncated = candidate.clone();
        truncated.pay.truncate(len);
        b.feed(truncated);
        assert!(
            b.samples_got.is_empty() && b.misses.is_empty(),
            "length {len}, IPv6={v6}, KoD={kiss}"
        );
    }
    b.feed(valid.clone());
    assert_eq!(b.samples_got.len(), 1);
    check_good(&b.samples_got[0].0, &with_t1(&q, T0), &valid, 0);
}

#[test]
fn rfc5905_s9_2_every_nonempty_short_header_leaves_the_association_open() {
    for v6 in [false, true] {
        for kiss in [false, true] {
            check_short_reply::<false, false>(v6, kiss);
            check_short_reply::<true, false>(v6, kiss);
            check_short_reply::<true, true>(v6, kiss);
        }
    }
}

fn check_endpoint_bits<const WIDE: bool, const TAGGED: bool>(v6: bool) {
    let mut b = bench_profile::<WIDE, TAGGED>();
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    if TAGGED {
        b.confirm(q.t1(), T0);
    }
    let rate = kod_reply(&q, peer, b"RATE");
    // Keep Origin valid so only the altered endpoint prevents the KoD.
    for bit in 0..if v6 { 128 } else { 32 } {
        let mut wrong = rate.clone();
        wrong.src ^= 1u128 << bit;
        b.feed(wrong);
        assert!(
            b.samples_got.is_empty() && b.misses.is_empty(),
            "address bit {bit}"
        );
    }
    for bit in 0..16 {
        let mut wrong = rate.clone();
        wrong.sport ^= 1u16 << bit;
        b.feed(wrong);
        assert!(
            b.samples_got.is_empty() && b.misses.is_empty(),
            "port bit {bit}"
        );
    }
    let mut wrong = rate.clone();
    wrong.v6 = !v6;
    b.feed(wrong);
    assert!(b.misses.is_empty());
    b.feed(rate);
    assert_eq!(b.misses.len(), 1);
    // One authentic RATE at exponent 6 doubles the 64 s interval.
    expect_next_poll(&mut b, 128 * SEC);
}

#[test]
fn rfc5905_s9_1_all_address_and_source_port_bits_bind_the_kiss_to_its_peer() {
    for v6 in [false, true] {
        check_endpoint_bits::<false, false>(v6);
        check_endpoint_bits::<true, false>(v6);
        check_endpoint_bits::<true, true>(v6);
    }
}

#[test]
fn rfc5905_s7_3_outgoing_poll_preserves_all_signed_precision_encodings() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for precision in i8::MIN..=i8::MAX {
            let mut board = bench_profile::<true, true>();
            board.prec.set(U::from(precision as u8));
            board.slot(0, peer, v6, true);
            board.until_reqs(1, 300);
            let request = &board.reqs[0];
            assert_eq!(request.v6, v6);
            assert_eq!(request.bytes[3] as i8, precision, "IPv6={v6}");
        }
    }
}

#[test]
fn rfc5905_s7_3_rate_backoff_is_reflected_in_the_next_request_poll_field() {
    fn check<const WIDE: bool, const TAGGED: bool>() {
        for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
            let mut board = bench_profile::<WIDE, TAGGED>();
            board.poll.set(U::from(6u8));
            board.slot(0, peer, v6, true);
            board.until_reqs(1, 300);
            let first = board.reqs[0].clone();
            assert_eq!(first.bytes[2], 6);
            if TAGGED {
                board.confirm(first.t1(), T0);
            }
            let mut rate = kod_reply(&first, peer, b"RATE");
            rate.pay[2] = 10;
            board.feed(rate);
            assert_eq!(board.misses.len(), 1);
            // Verify the scheduler independently from the packet header.
            expect_next_poll(&mut board, 128 * SEC);
            assert_eq!(board.reqs[1].bytes[2], 7, "wide={WIDE}, tagged={TAGGED}, v6={v6}");
        }
    }

    check::<false, false>();
    check::<true, false>();
    check::<true, true>();
}
