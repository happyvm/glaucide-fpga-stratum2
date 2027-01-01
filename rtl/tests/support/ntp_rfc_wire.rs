// SPDX-License-Identifier: Apache-2.0
// RFC 4493 §4, examples 2 and 4. Exercise the RTL round function and K1
// with the published complete-block vectors. The board uses three blocks.
#[test]
fn rfc4493_s4_cmac_full_block_vectors() {
    use ntp_fpga::ntp_cmac::{schedule, subkey};
    let m: Vec<u8> = [
        0x6bc1bee22e409f96e93d7e117393172au128,
        0xae2d8a571e03ac9c9eb76fac45af8e51,
        0x30c81c46a35ce411e5fbc1191a0a52ef,
        0xf69f2445df4f9b17ad2b417be66c3710,
    ]
    .into_iter()
    .flat_map(u128::to_be_bytes)
    .collect();
    assert_eq!(
        subkey(schedule(CMAC_KEY)),
        0xfbeed618357133667c85e08f7236a8de
    );
    for (len, expected) in [
        (16, 0x070a16b46b4d4144f79bdd9dd04a287cu128),
        (64, 0x51f0bebf7e3b9d92fc49741779363cfe),
    ] {
        assert_eq!(
            cmac_full_blocks(&m[..len], CMAC_KEY),
            expected.to_be_bytes()
        );
    }
}

// RFC 8573 §3. With no extensions, the authenticated input ends just
// before the key ID. Two IDs deliberately select the same test key.
#[test]
fn rfc8573_s3_independent_tags_cover_the_header_but_exclude_the_key_id() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let mut keys = vec![U::<128>::from(0u8); 1024];
    keys[0] = U::from(CMAC_KEY);
    keys[1023] = U::from(CMAC_KEY);
    const NONCE: u64 = 0xfedc_ba98_7654_3210;
    let header = build_request(6, 0xec, NONCE);
    // Independent OpenSSL fixtures: openssl mac -macopt cipher:AES-128-CBC
    // -macopt hexkey:2b7e151628aed2a6abf7158809cf4f3c CMAC
    // Input: 230006ec, 36 zero bytes, NONCE in network order. The two
    // invalid tags append the four-byte key ID before computing the MAC.
    const VALID: u128 = 0x09e2e22f61712de54ab2512892000c7f;
    // Independent hashlib fixture for the retired MD5(key || header)
    // authenticator. It has the same length and uses the same key bytes.
    const LEGACY_MD5: u128 = 0x9284_68f5_2458_35fc_53dc_474f_45d2_8b4a;
    let mut frames = Vec::new();
    let mut expected = VecDeque::new();
    for v6 in [false, true] {
        for (id, invalid) in [
            (1u32, 0x9d529f1353087e0d9749cbdb416369a9u128),
            (1024, 0x24ecf3938c088fd4d49308d8e7734f1c),
        ] {
            for tag in [invalid, LEGACY_MD5, VALID] {
                let mut packet = header.clone();
                packet.extend_from_slice(&id.to_be_bytes());
                packet.extend_from_slice(&tag.to_be_bytes());
                let port = 40000 + frames.len() as u16;
                let frame = rfc_request_from_port(v6, port, &packet);
                frames.push((frame, 160));
                if tag == VALID {
                    expected.push_back((v6, port, id));
                }
            }
        }
    }
    let seen = clocks_with_keys::<Rx40a, Tx40a, Mixed, DisciplinedClock>(
        &frames,
        60_000,
        &keys,
        |frame, _, _, _| {
            let (v6, port, id) = expected.pop_front().expect("unexpected signed reply");
            let eth = body(frame, frame.len() - 4, "RFC 8573");
            let off = if v6 { 62 } else { 42 };
            let p = &eth[off..];
            assert_eq!(p.len(), 68);
            assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
            assert_eq!(be64(&p[24..32]), NONCE);
            assert_eq!(&p[48..52], &id.to_be_bytes());
            assert_eq!(&p[52..], &cmac48(&p[..48]));
            (vec![], false)
        },
    );
    assert_eq!(seen.len(), frames.len());
    assert!(expected.is_empty());
}

fn rfc_request_from_port(v6: bool, port: u16, packet: &[u8]) -> Vec<u8> {
    if v6 {
        udp6_frame(MAC, UP6_MAC, UP6, LL, port, 123, packet)
    } else {
        udp4_frame(MAC, UP4_MAC, UP4, IP4, port, 123, packet)
    }
}

// RFC 8573 §3. Mutate the reply after signing, then recompute UDP and
// Ethernet checksums. The key ID is checked separately from the CMAC.
fn check_authenticated_upstream<C: ConfigSet + 'static>(v6: bool) {
    const REF: u32 = u32::from_be_bytes(*b"GPS\0");
    // Keep all 68 attempts inside a single poll's deadline.
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let stamp = board.up_time(poll.sfd_tick, 0);
    let header = build_reply(1, REF, nonce, stamp, stamp + 1);
    let signed = signed_request(&header, CMAC_ID, CMAC_KEY);
    let slot = usize::from(v6);
    assert_eq!(signed.len(), 68);
    for i in 0..signed.len() {
        let mut bad = signed.clone();
        // Keep VN, mode and stratum usable so header corruption alone
        // cannot explain rejection of these two bytes.
        bad[i] ^= match i {
            0 => 0x40,
            1 => 2,
            _ => 1,
        };
        board.send(&client_upstream_frame(v6, &bad), 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(slot), "IPv6={v6}, byte {i} closed the poll");
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }

    let valid = client_upstream_frame(v6, &signed);
    board.send(&valid, 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF);
    let t4 = (board.p.t40.get(), board.p.t41.get());
    board.send(&valid, 12);
    assert!(board.run(2_000).is_empty());
    assert_eq!((board.p.t40.get(), board.p.t41.get()), t4, "signed replay");
}

#[test]
fn rfc8573_s3_upstream_checks_every_reply_byte_before_updating_the_filter() {
    check_authenticated_upstream::<CmacPeer>(false);
    check_authenticated_upstream::<Signed6>(true);
}

// RFC 5905 §§9.1–9.2. The CMAC authenticates the NTP header, not the
// surrounding IP addresses or UDP ports. Move an unchanged, correctly
// signed message between endpoints while the real poll is outstanding.
fn check_signed_association<C: ConfigSet + 'static>(v6: bool) {
    const REF: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let slot = usize::from(v6);
    let udp = if v6 { 54 } else { 34 };
    assert_eq!(&poll.bytes[udp..udp + 4], &[0, 123, 0, 123]);
    if v6 {
        assert_eq!(&poll.bytes[22..38], &LL.to_be_bytes());
        assert_eq!(&poll.bytes[38..54], &UP6.to_be_bytes());
    } else {
        assert_eq!(&poll.bytes[26..30], &IP4.to_be_bytes());
        assert_eq!(&poll.bytes[30..34], &UP4.to_be_bytes());
    }

    let t = board.up_time(poll.sfd_tick, 0);
    let time = signed_request(&build_reply(1, REF, nonce, t, t + 1), CMAC_ID, CMAC_KEY);
    let mut deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    deny[0] |= 0xc0;
    let deny = signed_request(&deny, CMAC_ID, CMAC_KEY);
    for msg in [&deny, &time] {
        let frame = |change_ip: bool, sport, dport| {
            if v6 {
                let src = if change_ip { UP6 ^ (1 << 64) } else { UP6 };
                udp6_frame(MAC, UP6_MAC, src, LL, sport, dport, msg)
            } else {
                let src = if change_ip { UP4 ^ 1 } else { UP4 };
                udp4_frame(MAC, UP4_MAC, src, IP4, sport, dport, msg)
            }
        };
        for wrong in [
            frame(true, 123, 123),
            frame(false, 49152, 123),
            frame(false, 123, 49152),
            client_upstream_frame(!v6, msg),
        ] {
            board.send(&wrong, 12);
            assert!(board.run(850).is_empty());
            assert!(board.p.out(slot), "wrong endpoint closed the poll, v6={v6}");
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
    }
    board.send(&client_upstream_frame(v6, &time), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF);
}

#[test]
fn rfc5905_s9_1_signed_time_and_kod_must_match_the_configured_endpoint() {
    check_signed_association::<CmacPeer>(false);
    check_signed_association::<Signed6>(true);
}

// Delay the first ARP/ND answer by 90 ms of simulated time. Measure
// between actual MII SFDs, independent of the randomized Origin field.
fn check_wire_burst_spacing<C: ConfigSet + 'static>(v6: bool, signed: bool) {
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let resolution = board.next(15_000).expect("first resolution");
    for frame in board.run(900) {
        assert!(matches!(kind(&frame.bytes), Kind::ArpReq(_) | Kind::Ns(_)));
    }
    assert!(answer_resolution(&mut board, &resolution));
    let first = next_upstream_poll(&mut board, v6, 15_000);
    let Kind::Req(_, nonce) = kind(&first.bytes) else {
        unreachable!()
    };
    if signed {
        let mut reply = build_reply(0, u32::from_be_bytes(*b"INIT"), nonce, 0, 0);
        reply[0] |= 0xc0;
        let payload = signed_request(&reply, CMAC_ID, CMAC_KEY);
        board.send(&client_upstream_frame(v6, &payload), 12);
    } else {
        queue_upstream_kod(&mut board, &first, *b"INIT");
    }
    assert!(board.run(800).is_empty());
    let slot = usize::from(v6);
    assert!(board.p.out(slot), "INIT consumed the poll");
    assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    // Complete the original poll before measuring the next SFD. Neither
    // INIT nor the valid response should move the start of the interval.
    const REF: u32 = u32::from_be_bytes(*b"GPS\0");
    let t = board.up_time(first.sfd_tick, 0);
    let reply = build_reply(1, REF, nonce, t, t);
    let payload = if signed {
        signed_request(&reply, CMAC_ID, CMAC_KEY)
    } else {
        reply
    };
    board.send(&client_upstream_frame(v6, &payload), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF);
    let second = next_upstream_poll(&mut board, v6, 25_000);
    let elapsed = board.up_time(second.sfd_tick, 0) - board.up_time(first.sfd_tick, 0);
    let second_q32 = 1u64 << 32;
    // At most one poll tick early, plus up to 800 accelerated cycles
    // for the next packet's CMAC and serialization.
    assert!(
        (2 * second_q32 - second_q32 / 64..=2 * second_q32 + second_q32 * 8 / 100)
            .contains(&elapsed),
        "v6={v6} signed={signed} spacing {:.6} s",
        elapsed as f64 / second_q32 as f64
    );
}

#[test]
fn rfc5905_s13_2_first_two_mii_sfds_stay_spaced_after_neighbor_resolution() {
    check_wire_burst_spacing::<CliCfg4>(false, false);
    check_wire_burst_spacing::<CliCfg6>(true, false);
    check_wire_burst_spacing::<CmacPeer>(false, true);
    check_wire_burst_spacing::<Signed6>(true, true);
}

// The authenticated profile supports only the 48-byte header and the
// 20-byte Key ID/CMAC trailer. Keep UDP checksums valid in all cases.
fn check_upstream_trailers<C: ConfigSet + 'static>(v6: bool, kiss: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let header = if kiss {
        build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0)
    } else {
        good.clone()
    };
    let signed = signed_request(&header, CMAC_ID, CMAC_KEY);
    let slot = usize::from(v6);
    let mut cases: Vec<Vec<u8>> = (48..68).map(|n| signed[..n].to_vec()).collect();
    // RFC 5905 §9.2: crypto-NAK has a zero Key ID and no digest.
    cases.push([header.as_slice(), &[0u8; 4]].concat());
    for extra in [1, 2, 3, 4, 16, 20, 28, 64] {
        let mut trailing = signed.clone();
        trailing.resize(signed.len() + extra, 0);
        cases.push(trailing);
    }
    // A real extension would have to be included in the CMAC input.
    // Reusing the header-only tag must fail, even with a valid Key ID.
    for len in [16, 20, 24, 28, 32] {
        let mut extended = header.clone();
        extended.extend_from_slice(&[0xf9, 0, 0, len]);
        extended.resize(48 + len as usize, 0);
        extended.extend_from_slice(&signed[48..]);
        cases.push(extended);
    }
    for (i, packet) in cases.iter().enumerate() {
        board.send(&client_upstream_frame(v6, packet), 12);
        assert!(board.run(850).is_empty());
        assert!(
            board.p.out(slot),
            "case {i}, size {}, v6={v6}, kiss={kiss}",
            packet.len()
        );
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }
    let valid = signed_request(&good, CMAC_ID, CMAC_KEY);
    board.send(&client_upstream_frame(v6, &valid), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc8573_s3_upstream_rejects_truncated_and_extended_tags_without_downgrade() {
    check_upstream_trailers::<CmacPeer>(false, false);
    check_upstream_trailers::<Signed6>(true, false);
}

#[test]
fn rfc5905_s9_2_crypto_nak_and_incomplete_authentication_cannot_apply_deny() {
    check_upstream_trailers::<CmacPeer>(false, true);
    check_upstream_trailers::<Signed6>(true, true);
}

// Exercise the timestamp checks *after* successful CMAC verification.
// Each reply is signed anew, including the one with the previous T3.
fn signed_upstream_time_checks<C: ConfigSet + 'static>(v6: bool) {
    const REF: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let slot = usize::from(v6);
    let mut last = 0;
    for i in 0..2 {
        let poll = next_upstream_poll(&mut board, v6, 25_000);
        let Kind::Req(_, nonce) = kind(&poll.bytes) else {
            unreachable!()
        };
        let stamp = board.up_time(poll.sfd_tick, 0);
        assert_ne!(stamp, last);
        let frame = |t2, t3| {
            let header = build_reply(1, REF, nonce, t2, t3);
            client_upstream_frame(v6, &signed_request(&header, CMAC_ID, CMAC_KEY))
        };
        let before = (board.p.t40.get(), board.p.t41.get());
        for (t2, t3) in [(0, stamp), (stamp, 0), (last, last)] {
            board.send(&frame(t2, t3), 12);
            assert!(board.run(850).is_empty());
            assert!(board.p.out(slot), "v6={v6}, poll={i}, T2={t2}, T3={t3}");
            assert_eq!((board.p.t40.get(), board.p.t41.get()), before);
        }
        board.send(&frame(stamp, stamp), 12);
        assert!(board.run(2_000).is_empty());
        assert!(!board.p.out(slot));
        check_upstream_sample(&board.p, v6, REF);
        last = stamp;
    }
}

#[test]
fn rfc5905_s9_2_valid_cmac_cannot_make_unknown_or_repeated_time_usable() {
    signed_upstream_time_checks::<CmacPeer>(false);
    signed_upstream_time_checks::<Signed6>(true);
}

// The 100 Mb/s MII has one receiving edge for every two network-clock cycles.
const XLEAVE_RX_INIT_GAP: usize = ntp_fpga::ntp_server32::XLEAVE_CACHE_SLOTS / 2;

fn after_xleave_cache_init((frame, gap): (Vec<u8>, usize)) -> (Vec<u8>, usize) {
    (frame, gap + XLEAVE_RX_INIT_GAP)
}

// RFC 9769 §2 and RFC 8573 §3. An invalid MAC cannot consume a stored
// receive timestamp. Only the first authenticated use gets the old SFD.
#[test]
fn rfc9769_s2_bad_mac_cannot_consume_or_replace_a_confirmed_timestamp() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x1010_2030_4050_0000;
    const RX: u64 = 0x2020_3040_5060_0000;
    let mut keys = vec![U::<128>::from(0u8); 1024];
    keys[0] = U::from(CMAC_KEY);
    keys[1023] = U::from(CMAC_KEY_LAST);
    for v6 in [false, true] {
        let packet = |i: u64, cookie: u64| {
            let mut h = build_request(6, 0xec, TX + i);
            if i != 0 {
                h[24..32].copy_from_slice(&cookie.to_be_bytes());
                h[32..40].copy_from_slice(&(RX + i).to_be_bytes());
            }
            signed_request(&h, 1024, CMAC_KEY_LAST)
        };
        let send = |port, p: &[u8]| (rfc_request_from_port(v6, port, p), 64);
        let mut history: Vec<(u64, u64)> = Vec::new();
        let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &[after_xleave_cache_init(send(42000, &packet(0, 0)))],
            60_000,
            &keys,
            |frame, sfd, _, _| {
                let i = history.len();
                assert!(i < 4, "extra reply after authentication failure");
                let eth = body(frame, frame.len() - 4, "signed xleave");
                let offset = if v6 { 62 } else { 42 };
                assert_eq!(
                    &eth[offset - 6..offset - 4],
                    &(42000 + i as u16).to_be_bytes()
                );
                let p = &eth[offset..];
                assert_eq!(p.len(), 68);
                assert_eq!(&p[48..52], &1024u32.to_be_bytes());
                assert_eq!(&p[52..], &cmac48_with_key(&p[..48], CMAC_KEY_LAST));
                let t2 = be64(&p[32..40]);
                let t3 = be64(&p[40..48]);
                let origin = be64(&p[24..32]);
                if i == 1 || i == 3 {
                    assert_eq!(origin, RX + i as u64);
                    assert!(diff_ns(t3, ntp_at(history[i - 1].1)).abs() <= 45.0);
                } else {
                    assert_eq!(origin, TX + i as u64);
                    assert!(t3 > t2);
                }
                history.push((t2, sfd));
                match i {
                    0 => {
                        let good = packet(1, t2);
                        let mut damaged = good.clone();
                        damaged[67] ^= 1;
                        let mut wrong_key = good.clone();
                        wrong_key[48..52].copy_from_slice(&1u32.to_be_bytes());
                        (
                            vec![
                                send(43000, &damaged),
                                send(43001, &wrong_key),
                                send(42001, &good),
                            ],
                            false,
                        )
                    }
                    1 => (vec![send(42002, &packet(2, history[0].0))], false),
                    2 => (vec![send(42003, &packet(3, t2))], false),
                    _ => (vec![], false),
                }
            },
        );
        assert_eq!((seen.len(), history.len()), (6, 4));
    }
}

// RFC 8633 §3.4. This profile has no control service. Mode 6 must
// neither elicit a reply nor use a single token intended for mode 3,
// even if a complete header carries a valid time-service CMAC.
#[test]
fn rfc8633_s3_4_control_messages_do_not_spend_the_time_service_quota() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    const BASE: u64 = 0x1234_5678_a000_0000;
    for v6 in [false, true] {
        let frame = |p: &[u8]| (rfc_request_from_port(v6, 43123, p), 128);
        let mut packets = vec![];
        for version in [3u8, 4] {
            let mut control = vec![0u8; 48];
            control[0] = (version << 3) | 6;
            control[1] = 2;
            control[2..4].copy_from_slice(&0x1234u16.to_be_bytes());
            packets.push(frame(&control[..12]));
            packets.push(frame(&control));
            packets.push(frame(&signed_request(&control, 1, CMAC_KEY)));
        }
        let quota = usize::from(Mixed::RATE_LIMIT_PER_S);
        assert!(quota > 0);
        for i in 0..quota {
            let h = build_request(6, 0xec, BASE + i as u64);
            packets.push(frame(&h));
        }
        let mut answers = 0;
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &packets,
            80_000,
            &[U::from(CMAC_KEY)],
            |wire, _, _, _| {
                let eth = body(wire, wire.len() - 4, "control isolation");
                let p = &eth[if v6 { 62 } else { 42 }..];
                assert_eq!(p.len(), 48);
                assert_eq!(p[0] & 7, 4);
                assert_ne!(p[1], 0, "unexpected RATE");
                assert_eq!(be64(&p[24..32]), BASE + answers as u64);
                answers += 1;
                (vec![], false)
            },
        );
        assert_eq!(sent.len(), packets.len());
        assert_eq!(answers, quota);
    }
}

// RFC 9769 §5. Some basic clients copy the previous server transmit
// timestamp into Origin. Only the server *receive* timestamp should
// trigger interleaving, even when the client's own RX field is nonzero.
#[test]
fn rfc9769_s5_basic_client_copying_server_transmit_time_stays_in_basic_mode() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x1000_2000_3000_4000;
    const RX: u64 = 0x2000_3000_4000_5000;
    for v6 in [false, true] {
        for signed in [false, true] {
            let send = |i: u64, origin: u64| {
                let mut h = build_request(6, 0xec, TX + i);
                h[24..32].copy_from_slice(&origin.to_be_bytes());
                h[32..40].copy_from_slice(&(RX + i).to_be_bytes());
                let packet = if signed {
                    signed_request(&h, 1, CMAC_KEY)
                } else {
                    h
                };
                (rfc_request_from_port(v6, 32123, &packet), 32)
            };
            let mut count = 0u64;
            let mut prior_sfd = 0;
            let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
                &[send(0, 0)],
                75_000,
                &[U::from(CMAC_KEY)],
                |wire, sfd, _, _| {
                    let eth = body(wire, wire.len() - 4, "basic Origin");
                    let p = &eth[if v6 { 62 } else { 42 }..];
                    assert_eq!(p.len(), if signed { 68 } else { 48 });
                    if signed {
                        assert_eq!(&p[52..], &cmac48(&p[..48]));
                    }
                    let org = be64(&p[24..32]);
                    let t2 = be64(&p[32..40]);
                    let t3 = be64(&p[40..48]);
                    assert_ne!(t2, t3);
                    if count == 5 {
                        assert_eq!(org, RX + count);
                        assert!(diff_ns(t3, ntp_at(prior_sfd)).abs() <= 45.0);
                        count += 1;
                        return (vec![], true);
                    }
                    assert_eq!(org, TX + count, "spurious interleaving at {count}");
                    prior_sfd = sfd;
                    count += 1;
                    (vec![send(count, if count == 5 { t2 } else { t3 })], false)
                },
            );
            assert_eq!((sent.len(), count), (6, 6));
        }
    }
}

// RFC 5905 §§11.2.3 and 12. Compare both outgoing network headers with
// independent arithmetic from the filter inputs to selection. Only one
// source is configured, so its filtered offset is the combined offset.
#[test]
fn rfc5905_s12_root_metrics_reach_both_network_families_and_age_between_polls() {
    const A: u64 = 80_000;
    const BASE_DELAY: u32 = 0x40;
    const BASE_DISP: u32 = 0x120;
    const OFFSET: u64 = 1 << 26;
    let mut board = pins::<CliCfg4<4>, WarpClock<A>>();
    // Fill the complete eight-sample window. Neighbour resolution is
    // answered normally and the captured TX nonce is echoed unchanged.
    for i in 0..8u64 {
        let poll = next_upstream_poll(&mut board, false, 30_000);
        let Kind::Req(false, nonce) = kind(&poll.bytes) else {
            unreachable!()
        };
        let half = i * ((1u64 << 32) / 2000);
        let t2 = board.up_time(poll.sfd_tick, OFFSET) - half;
        let t3 = board.up_time(2 * (board.n + 12 + 15), OFFSET) + half;
        let mut p = build_reply(1, u32::from_be_bytes(*b"GPS\0"), nonce, t2, t3);
        p[4..8].copy_from_slice(&BASE_DELAY.to_be_bytes());
        p[8..12].copy_from_slice(&BASE_DISP.to_be_bytes());
        board.send(&client_upstream_frame(false, &p), 12);
    }
    assert!(board.run(4_000).is_empty());
    let theta = (board.p.off0.get().raw() as i64).unsigned_abs() as u128;
    assert!(theta > (1 << 25), "test must exercise an offset above 5 ms");
    let local = board.p.dsp0.get().raw() + board.p.jit0.get().raw().max(256) + theta;
    let delay = u128::from(BASE_DELAY) + board.p.dly0.get().raw().div_ceil(1 << 16);
    let t4 = board.p.t40.get().raw() as u64;
    let mut previous = None;
    for (v6, gap) in [(false, 12), (true, 8_000)] {
        let request = build_request(6, 0xe8, 0x3344_5566_7788_9900);
        board.send(&rfc_request_from_port(v6, 43434, &request), gap);
        let frame = board.next(11_000).expect("missing response");
        assert_eq!(kind(&frame.bytes), Kind::Reply(v6, 2, 0, refid_ipv4(UP4)));
        let eth = body(&frame.bytes, frame.bytes.len() - 4, "root fields");
        let p = &eth[if v6 { 62 } else { 42 }..];
        assert_eq!(u128::from(be32(&p[4..8])), delay);
        let dispersion = be32(&p[8..12]);
        let t2 = be64(&p[32..40]);
        let age = u128::from(t2.wrapping_sub(t4));
        let expected = u128::from(BASE_DISP) + ((local << 32) + 64_425 * age).div_ceil(1 << 48);
        // T2 precedes the server's status snapshot by one frame. At
        // this acceleration the age difference is below one 16.16 unit.
        assert!(
            u128::from(dispersion).abs_diff(expected) <= 1,
            "v6={v6}, got {dispersion}, expected {expected}"
        );
        let reference = be64(&p[16..24]);
        if let Some((old_disp, old_reference)) = previous {
            assert_eq!(reference, old_reference);
            assert!(dispersion > old_disp);
        }
        previous = Some((dispersion, reference));
    }
}

fn check_upstream_status_on_wire<C: ConfigSet + 'static>(
    upstream_v6: bool,
    phases: &[(u32, u8, u8, (u8, u8))],
) {
    // MD5 of the 16 network-order octets of fe80::99 starts with 974b053a.
    let upstream_refid = if upstream_v6 { 0x974b_053a } else { UP4 };
    let mut board = pins_configured::<C, WarpClock<80_000>>(TestClock::start, |top| {
        if C::SERVER_CMAC {
            let subkeys = ntp_fpga::ntp_cmac::server_subkeys(&[CMAC_KEY]);
            top.core.server.cmac_keys = crate::cosim::seeded_memory("core.server.cmac_keys", &[U::from(CMAC_KEY)]);
            top.core.server.cmac_subkeys = crate::cosim::seeded_memory("core.server.cmac_subkeys", &[U::from(subkeys[0])]);
        }
    });
    let (selected_t4, delay) = if upstream_v6 {
        (board.p.t41.clone(), board.p.dly1.clone())
    } else {
        (board.p.t40.clone(), board.p.dly0.clone())
    };
    let mut previous_reference = [None; 2];
    for (phase, &(root_delay, leap, upstream_stratum, expected)) in phases.iter().enumerate() {
        let reference = u32::from_be_bytes([b'G', b'P', b'S', b'0' + phase as u8]);
        let previous_t4 = selected_t4.get().raw();
        for i in 0..8 {
            let poll = next_upstream_poll(&mut board, upstream_v6, 100_000);
            let Kind::Req(_, nonce) = kind(&poll.bytes) else {
                unreachable!()
            };
            let half = i * ((1u64 << 32) / 2000);
            let t2 = board.up_time(poll.sfd_tick, 0) - half;
            let t3 = board.up_time(2 * (board.n + 12 + 15), 0) + half;
            let mut answer = build_reply(upstream_stratum, reference, nonce, t2, t3);
            answer[0] = (leap << 6) | (3 << 3) | 4;
            answer[4..8].copy_from_slice(&root_delay.to_be_bytes());
            board.send(&client_upstream_frame(upstream_v6, &answer), 12);
        }
        assert!(board.run(4_000).is_empty());
        check_upstream_sample(&board.p, upstream_v6, reference);
        assert_ne!(selected_t4.get().raw(), previous_t4);
        // Only one upstream is enabled. Its measured delay is in 32.32.
        // Compare both downstream wire headers against the signed 16.16 sum.
        let local_delay = delay.get().raw().div_ceil(1 << 16) as i64;
        let expected_delay = (i64::from(root_delay as i32) + local_delay)
            .min(i64::from(i32::MAX)) as i32;

        for v6 in [false, true] {
            let nonce = 0x3344_5566_7788_9900 + (phase as u64) * 2 + u64::from(v6);
            let request = build_request(6, 0xe8, nonce);
            let request = if C::SERVER_CMAC {
                signed_request(&request, 1, CMAC_KEY)
            } else {
                request
            };
            board.send(&rfc_request_from_port(v6, 43434, &request), 12);
            let frame = board.next(11_000).expect("missing downstream reply");
            let eth = body(&frame.bytes, frame.bytes.len() - 4, "upstream state");
            let response = &eth[if v6 { 62 } else { 42 }..];
            if C::SERVER_CMAC {
                assert_eq!(response.len(), 68);
                assert_eq!(&response[48..52], &1u32.to_be_bytes());
                assert_eq!(&response[52..68], &cmac48(&response[..48]));
            }
            assert_eq!(be64(&response[24..32]), nonce);
            assert_eq!(be32(&response[12..16]), upstream_refid, "phase {phase}, IPv6={v6}");
            let advertised_delay = i32::from_be_bytes(response[4..8].try_into().unwrap());
            let reference_time = be64(&response[16..24]);
            let previous = &mut previous_reference[usize::from(v6)];
            if expected.1 == 16 {
                assert_eq!(Some(reference_time), *previous, "reference changed while unsynchronised");
            } else {
                assert_eq!(advertised_delay, expected_delay, "phase {phase}, IPv6={v6}");
                assert_ne!(reference_time, 0);
                if let Some(old) = *previous {
                    assert!(reference_time > old, "reference did not advance after fresh samples");
                }
            }
            *previous = Some(reference_time);
            assert_eq!(
                (response[0] >> 6, response[1]),
                expected,
                "phase {phase}, IPv6={v6}"
            );
        }
    }
}

#[test]
fn rfc1305_s3_2_1_small_negative_root_delay_keeps_sync_on_wire() {
    check_upstream_status_on_wire::<CliCfg4<4>>(false, &[(1, 0, 1, (0, 2)), (u32::MAX, 0, 1, (0, 2)), (1, 0, 1, (0, 2))]);
}

#[test]
fn rfc5905_s7_3_current_server_suppresses_upstream_leap_warnings_on_wire() {
    check_upstream_status_on_wire::<CliCfg4<4>>(false, &[(1, 1, 1, (0, 2)), (1, 2, 1, (0, 2)), (1, 0, 1, (0, 2))]);
}

#[test]
fn rfc5905_s7_3_server_crosses_stratum_ceiling_and_recovers_on_wire() {
    check_upstream_status_on_wire::<CliCfg4<4>>(false, &[
        (1, 0, 14, (0, 15)),
        (1, 0, 15, (3, 16)),
        (1, 0, 14, (0, 15)),
    ]);
}

#[test]
fn rfc5905_s7_3_ipv6_upstream_refid_is_published_on_both_transports() {
    check_upstream_status_on_wire::<CliCfg6>(true, &[
        (1, 0, 1, (0, 2)),
        (1, 0, 15, (3, 16)),
        (1, 0, 1, (0, 2)),
    ]);
}

#[test]
fn rfc8573_s3_signed_replies_cover_the_published_sync_state_during_loss_and_recovery() {
    type Mixed = ntp_fpga::config::ServerCmac<CliCfg4<4>>;
    check_upstream_status_on_wire::<Mixed>(false, &[
        (1, 0, 14, (0, 15)),
        (1, 0, 15, (3, 16)),
        (1, 0, 14, (0, 15)),
    ]);
}

// RFC 5905 Appendix A.5.3. Alternate versions and authentication on the
// same server. No prior request may leak into the next reply's header.
#[test]
fn rfc5905_a5_3_fast_xmit_echoes_only_the_current_request_fields() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let cases = [
        (3u8, 0x80u8, 123u16, u64::MAX, false),
        (4, 0xff, 65535, 0, true),
        (4, 0, 49152, 1 << 32, false),
        (3, 0x7f, 40123, 1, true),
    ];
    for families in [[false; 4], [true; 4], [false, true, true, false], [true, false, false, true]] {
        let make = |i: usize| {
            let (version, poll, port, nonce, signed) = cases[i];
            let mut h = build_request(poll, 0xf0, nonce);
            h[0] = 0xc0 | (version << 3) | 3;
            // Deliberately different from any expected Origin or local T2.
            h[24..40].fill(0xa5);
            let p = if signed {
                signed_request(&h, 1, CMAC_KEY)
            } else {
                h
            };
            (rfc_request_from_port(families[i], port, &p), 32)
        };
        let mut i = 0;
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &[make(0)],
            60_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let (version, poll, port, nonce, signed) = cases[i];
                let eth = body(frame, frame.len() - 4, "fast_xmit");
                let v6 = families[i];
                let off = if v6 { 62 } else { 42 };
                let (client_mac, ether_type) = if v6 {
                    assert_eq!(&eth[22..38], &LL.to_be_bytes());
                    assert_eq!(&eth[38..54], &UP6.to_be_bytes());
                    (UP6_MAC, 0x86ddu16)
                } else {
                    assert_eq!(&eth[26..30], &IP4.to_be_bytes());
                    assert_eq!(&eth[30..34], &UP4.to_be_bytes());
                    (UP4_MAC, 0x0800u16)
                };
                assert_eq!(&eth[..6], &mac6(client_mac));
                assert_eq!(&eth[12..14], &ether_type.to_be_bytes());
                assert_eq!(&eth[off - 8..off - 6], &123u16.to_be_bytes());
                assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
                let p = &eth[off..];
                assert_eq!(p.len(), if signed { 68 } else { 48 });
                assert_eq!(p[0] & 0x3f, (version << 3) | 4);
                assert_eq!(p[2], poll);
                assert_eq!(be64(&p[24..32]), nonce);
                assert_ne!(&p[32..40], &[0xa5; 8]);
                assert!(be64(&p[40..48]) > be64(&p[32..40]));
                if signed {
                    assert_eq!(&p[48..52], &1u32.to_be_bytes());
                    assert_eq!(&p[52..], &cmac48(&p[..48]));
                }
                i += 1;
                if i == cases.len() {
                    (vec![], true)
                } else {
                    (vec![make(i)], false)
                }
            },
        );
        assert_eq!((sent.len(), i), (cases.len(), cases.len()));
    }
}

// RFC 9769 §§2,6. Replay the very same authenticated Ethernet frame.
// A valid tag cannot make a consumed T2 eligible a second time.
#[test]
fn rfc9769_s6_identical_authenticated_replay_gets_basic_then_xleave_resumes() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x3456_7890_1122_3344;
    const RX: u64 = 0x7890_1234_5566_7788;
    for v6 in [false, true] {
        let send = |cookie: u64| {
            let mut h = build_request(6, 0xec, TX);
            h[24..32].copy_from_slice(&cookie.to_be_bytes());
            h[32..40].copy_from_slice(&RX.to_be_bytes());
            let p = auth_extension_message(&h, 1, CMAC_KEY, &[20, 28]);
            (rfc_request_from_port(v6, 53535, &p), 64)
        };
        let mut replay = None;
        let mut history: Vec<(u64, u64)> = Vec::new();
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &[after_xleave_cache_init(send(0))],
            60_000,
            &[U::from(CMAC_KEY)],
            |frame, sfd, _, _| {
                let i = history.len();
                let eth = body(frame, frame.len() - 4, "authenticated replay");
                let p = &eth[if v6 { 62 } else { 42 }..];
                assert_eq!(p.len(), 68);
                assert_eq!(&p[48..52], &1u32.to_be_bytes());
                assert_eq!(&p[52..], &cmac48(&p[..48]));
                let origin = be64(&p[24..32]);
                let t2 = be64(&p[32..40]);
                let t3 = be64(&p[40..48]);
                assert!(history.iter().all(|&(rx, _)| rx != t2));
                if i == 0 || i == 2 {
                    assert_eq!(origin, TX);
                    assert!(t3 > t2);
                } else {
                    assert_eq!(origin, RX);
                    assert!(diff_ns(t3, ntp_at(history[i - 1].1)).abs() <= 45.0);
                }
                history.push((t2, sfd));
                match i {
                    0 => {
                        let packet = send(t2);
                        replay = Some(packet.clone());
                        (vec![packet], false)
                    }
                    1 => (vec![replay.take().unwrap()], false),
                    2 => (vec![send(t2)], false),
                    _ => (vec![], true),
                }
            },
        );
        assert_eq!((sent.len(), history.len()), (4, 4));
    }
}

#[test]
fn rfc9769_s2_signed_interleaving_reuses_the_previous_sfd_across_an_era() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x3456_7890_1122_3344;
    const RX: u64 = 0x7890_1234_5566_7788;
    const INITIAL: u128 = (1u128 << 96) - (4_000 + 4 * XLEAVE_RX_INIT_GAP as u128) * INCR;
    let wire_clock = |sfd: u64| ((INITIAL + u128::from(sfd) * INCR / 2) >> 32) as u64;
    for v6 in [false, true] {
        let request = |cookie: u64| {
            let mut header = build_request(6, PREC, TX);
            if cookie != 0 {
                header[24..32].copy_from_slice(&cookie.to_be_bytes());
                header[32..40].copy_from_slice(&RX.to_be_bytes());
            }
            rfc_request_from_port(v6, 53535, &signed_request(&header, 1, CMAC_KEY))
        };
        let mut history: Vec<u64> = Vec::new();
        let stamps = clocks_with_keys_and_clock::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &[after_xleave_cache_init((request(0), 64))],
            60_000,
            &[U::from(CMAC_KEY)],
            |clock| {
                start_clock(clock);
                clock.acc = Reg::new(U::from(INITIAL));
                clock.g_prev = Reg::new(U::from(INITIAL - INCR));
            },
            |frame, sfd, _, _| {
                let eth = body(frame, frame.len() - 4, "signed xleave era boundary");
                let p = &eth[if v6 { 62 } else { 42 }..];
                assert_eq!(p.len(), 68);
                assert_eq!(&p[48..52], &1u32.to_be_bytes());
                assert_eq!(&p[52..], &cmac48(&p[..48]));
                let t2 = be64(&p[32..40]);
                let t3 = be64(&p[40..48]);
                let now = wire_clock(sfd);
                match history.last() {
                    None => {
                        assert_eq!(be64(&p[24..32]), TX);
                        assert_eq!(t2 >> 32, u32::MAX as u64);
                        assert_eq!(now >> 32, u32::MAX as u64);
                        assert!(t3 > t2);
                    }
                    Some(&previous_sfd) => {
                        assert_eq!(be64(&p[24..32]), RX);
                        assert_eq!(t2 >> 32, 0);
                        assert!(diff_ns(t3, previous_sfd).abs() <= 45.0);
                        assert_eq!(t3 >> 32, if history.len() == 1 { u32::MAX as u64 } else { 0 });
                    }
                }
                history.push(now);
                match history.len() {
                    1 => (vec![(request(t2), 1_500)], false),
                    2 => (vec![(request(t2), 64)], false),
                    _ => (vec![], true),
                }
            },
        );
        assert_eq!((stamps.len(), history.len()), (3, 3));
    }
}

#[test]
fn rfc9769_s2_matching_origin_requires_distinct_client_receive_and_transmit_times() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const KEY_ID: u32 = 1;
    const NONCE: u64 = 0x1357_2468_1122_3344;
    for v6 in [false, true] {
        for signed in [false, true] {
            let request = |origin: u64, receive: u64| {
                let mut header = build_request(6, PREC, NONCE);
                header[24..32].copy_from_slice(&origin.to_be_bytes());
                header[32..40].copy_from_slice(&receive.to_be_bytes());
                let packet = if signed {
                    signed_request(&header, KEY_ID, CMAC_KEY)
                } else {
                    header
                };
                (rfc_request_from_port(v6, 53535, &packet), 64)
            };
            let mut first = None;
            let mut replies = 0;
            let stamps = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
                &[after_xleave_cache_init(request(0, 0))],
                60_000,
                &[U::from(CMAC_KEY)],
                |frame, sfd, _, _| {
                    let eth = body(frame, frame.len() - 4, "xleave request timestamps");
                    let payload = &eth[if v6 { 62 } else { 42 }..];
                    let origin = be64(&payload[24..32]);
                    let receive = be64(&payload[32..40]);
                    let transmit = be64(&payload[40..48]);
                    assert_eq!(payload.len(), if signed { 68 } else { 48 });
                    if signed {
                        assert_eq!(&payload[48..52], &KEY_ID.to_be_bytes());
                        assert_eq!(&payload[52..], &cmac48(&payload[..48]));
                    }
                    replies += 1;
                    match (replies, first) {
                        (1, None) => {
                            assert_eq!(origin, NONCE);
                            first = Some((receive, sfd));
                            (vec![request(receive, NONCE)], false)
                        }
                        (2, Some((cookie, _))) => {
                            assert_eq!(origin, NONCE, "equal client timestamps require basic mode");
                            assert!(transmit > receive);
                            (vec![request(cookie, NONCE ^ 1)], false)
                        }
                        (3, Some((_, first_sfd))) => {
                            assert_eq!(origin, NONCE ^ 1);
                            assert!(diff_ns(transmit, ntp_at(first_sfd)).abs() <= 45.0);
                            (vec![], true)
                        }
                        _ => panic!("unexpected reply {replies}"),
                    }
                },
            );
            assert_eq!((stamps.len(), replies), (3, 3), "v6={v6}, signed={signed}");
        }
    }
}

#[test]
fn rfc9769_s2_clients_sharing_a_cmac_key_keep_distinct_timestamp_pairs() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x3456_7890_1122_3344;
    const RX: u64 = 0x7890_1234_5566_7788;
    // A starts in basic mode. B cannot use A's cookie. Both clients
    // can then retrieve their own SFD after the shared slot changes owner.
    let clients: [u8; 4] = [0, 1, 0, 1];
    let own_pairs = [None, None, Some(0), Some(1)];
    for families in [[false, false], [true, true], [false, true], [true, false]] {
        let request = |index: usize, cookie: u64| {
            let client = clients[index];
            let mut header = build_request(6, PREC, TX + index as u64);
            header[24..32].copy_from_slice(&cookie.to_be_bytes());
            header[32..40].copy_from_slice(&(RX + index as u64).to_be_bytes());
            let payload = signed_request(&header, 1, CMAC_KEY);
            let port = 53535 + index as u16;
            let frame = if families[usize::from(client)] {
                udp6_frame(MAC, UP6_MAC ^ u64::from(client), UP6 ^ u128::from(client), LL, port, 123, &payload)
            } else {
                udp4_frame(MAC, UP4_MAC ^ u64::from(client), UP4 ^ u32::from(client), IP4, port, 123, &payload)
            };
            (frame, 64)
        };
        let mut history: Vec<(u64, u64)> = Vec::new();
        let stamps = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &[after_xleave_cache_init(request(0, 0))],
            60_000,
            &[U::from(CMAC_KEY)],
            |frame, sfd, _, _| {
                let index = history.len();
                let client = clients[index];
                let eth = body(frame, frame.len() - 4, "shared-key xleave");
                let v6 = families[usize::from(client)];
                let ether_type = if v6 { 0x86ddu16 } else { 0x0800 };
                assert_eq!(&eth[12..14], &ether_type.to_be_bytes());
                let off = if v6 { 62 } else { 42 };
                let expected_mac = (if v6 { UP6_MAC } else { UP4_MAC }) ^ u64::from(client);
                assert_eq!(&eth[..6], &mac6(expected_mac));
                assert_eq!(&eth[off - 6..off - 4], &(53535u16 + index as u16).to_be_bytes());
                let p = &eth[off..];
                assert_eq!(p.len(), 68);
                assert_eq!(&p[48..52], &1u32.to_be_bytes());
                assert_eq!(&p[52..], &cmac48(&p[..48]));
                let t2 = be64(&p[32..40]);
                let t3 = be64(&p[40..48]);
                if let Some(previous) = own_pairs[index] {
                    assert_eq!(be64(&p[24..32]), RX + index as u64);
                    assert!(diff_ns(t3, ntp_at(history[previous].1)).abs() <= 45.0);
                } else {
                    assert_eq!(be64(&p[24..32]), TX + index as u64);
                    assert!(t3 > t2);
                }
                history.push((t2, sfd));
                match index {
                    0 | 1 => (vec![request(index + 1, history[0].0)], false),
                    2 => (vec![request(3, history[1].0)], false),
                    _ => (vec![], true),
                }
            },
        );
        assert_eq!((stamps.len(), history.len()), (4, 4));
    }
}

// RFC 9769 §2: a reply is lost after the server has consumed its cookie.
// Retry from a different port, then resume interleaving twice in a row.
#[test]
fn rfc9769_s2_lost_interleaved_reply_recovers_across_port_changes() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const TX: u64 = 0x1234_5678_fedc_0000;
    const RX: u64 = 0x2234_5678_fedc_0000;
    const PORTS: [u16; 6] = [123, 49152, 65535, 50273, 123, 32768];
    // Which response was last received by the client? The second was lost.
    let previous: [Option<usize>; 6] = [None, Some(0), Some(0), Some(2), Some(3), Some(4)];
    for v6 in [false, true] {
        for signed in [false, true] {
            let make = |i: usize, history: &[(u64, u64)]| {
                let mut h = build_request(6, 0xec, TX + i as u64);
                if let Some(j) = previous[i] {
                    h[24..32].copy_from_slice(&history[j].0.to_be_bytes());
                    h[32..40].copy_from_slice(&(RX + j as u64).to_be_bytes());
                }
                let packet = if signed {
                    signed_request(&h, 1, CMAC_KEY)
                } else {
                    h
                };
                (rfc_request_from_port(v6, PORTS[i], &packet), 32)
            };
            let mut replies: Vec<(u64, u64)> = Vec::new();
            let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
                &[after_xleave_cache_init(make(0, &[]))],
                75_000,
                &[U::from(CMAC_KEY)],
                |frame, sfd, _, _| {
                    let i = replies.len();
                    let eth = body(frame, frame.len() - 4, "RFC 9769");
                    let off = if v6 { 62 } else { 42 };
                    assert_eq!(&eth[off - 6..off - 4], &PORTS[i].to_be_bytes());
                    let p = &eth[off..];
                    assert_eq!(p.len(), if signed { 68 } else { 48 });
                    if signed {
                        assert_eq!(&p[48..52], &1u32.to_be_bytes());
                        assert_eq!(&p[52..], &cmac48(&p[..48]));
                    }
                    let org = be64(&p[24..32]);
                    let t2 = be64(&p[32..40]);
                    let t3 = be64(&p[40..48]);
                    assert_ne!(t2, t3);
                    assert_ne!(t2, 0);
                    assert!(replies.iter().all(|&(rx, _)| rx != t2));
                    if i == 0 || i == 2 {
                        assert_eq!(org, TX + i as u64, "basic reply {i}");
                        assert!(t3 > t2);
                    } else {
                        let j = previous[i].unwrap();
                        assert_eq!(org, RX + j as u64, "interleaved reply {i}");
                        assert!(diff_ns(t3, ntp_at(replies[j].1)).abs() <= 45.0);
                    }
                    replies.push((t2, sfd));
                    if replies.len() == PORTS.len() {
                        (vec![], true)
                    } else {
                        (vec![make(i + 1, &replies)], false)
                    }
                },
            );
            assert_eq!(seen.len(), PORTS.len());
            assert_eq!(replies.len(), PORTS.len());
        }
    }
}

// The FPGA's upstream client implements basic mode. Although its RX
// timestamp is zero, a reply with that Origin cannot acknowledge its
// current request. A later basic response must still complete the poll.
fn check_basic_upstream_ignores_interleaved<C: ConfigSet + 'static>(v6: bool, signed: bool) {
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let slot = usize::from(v6);
    let wrap = |header: Vec<u8>| {
        let payload = if signed {
            signed_request(&header, CMAC_ID, CMAC_KEY)
        } else {
            header
        };
        client_upstream_frame(v6, &payload)
    };
    let reference = u32::from_be_bytes(*b"GPS\0");
    let mut previous = None;
    for _ in 0..3 {
        let packet = next_upstream_poll(&mut board, v6, 25_000);
        let Kind::Req(_, nonce) = kind(&packet.bytes) else {
            unreachable!();
        };
        let wire = body(&packet.bytes, packet.bytes.len() - 4, "basic upstream");
        let header = &wire[if v6 { 62 } else { 42 }..];
        assert_eq!(&header[24..40], &[0; 16]);
        let t1 = board.up_time(packet.sfd_tick, 0);
        if let Some((old_t3, old_t4)) = previous {
            for origin in [0, old_t3] {
                // Include one response with the previous T3 and one
                // with a fresh T3, so deduplication alone cannot pass.
                let t3 = if origin == 0 { old_t3 } else { t1 - 1 };
                let interleaved = build_reply(1, reference, origin, t1, t3);
                board.send(&wrap(interleaved), 12);
                assert!(board.run(1_200).is_empty());
                assert!(board.p.out(slot), "unexpected reply closed slot {slot}");
                let t4 = if v6 {
                    board.p.t41.get()
                } else {
                    board.p.t40.get()
                };
                assert_eq!(t4.raw(), old_t4);
            }
        }
        let t3 = t1 + 1;
        board.send(&wrap(build_reply(1, reference, nonce, t1, t3)), 12);
        assert!(board.run(1_500).is_empty());
        assert!(!board.p.out(slot));
        check_upstream_sample(&board.p, v6, reference);
        let t4 = if v6 {
            board.p.t41.get()
        } else {
            board.p.t40.get()
        };
        // The filter may retain a prior, shorter-delay sample.
        previous = Some((t3, t4.raw()));
    }
}

#[test]
fn rfc9769_s5_basic_upstream_client_ignores_interleaved_responses() {
    check_basic_upstream_ignores_interleaved::<CliCfg4>(false, false);
    check_basic_upstream_ignores_interleaved::<CliCfg6>(true, false);
    check_basic_upstream_ignores_interleaved::<CmacPeer>(false, true);
    check_basic_upstream_ignores_interleaved::<Signed6>(true, true);
}

#[test]
fn rfc9769_s2_rate_reply_leaves_the_confirmed_cookie_available() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    const LIMIT: usize = Test::RATE_LIMIT_PER_S as usize;
    const CLIENT_RX: u64 = 0x1122_3344_5500_0000;
    const NONCE: u64 = 0x6234_5678_aabb_0000;
    // Request transmit nonce and the two opaque RATE fields on the wire.
    const RATES: [(u64, u64, u64); 3] = [
        (0, 2, 3),
        (u64::MAX, u64::MAX - 1, u64::MAX),
        (NONCE + 0x1235, NONCE + 0x1236, NONCE + 0x1237),
    ];
    for v6 in [false, true] {
        for signed in [false, true] {
            let make = |index: usize, cookie: u64, gap: usize, rate: usize| {
                let nonce = if index >= LIMIT && rate < RATES.len() {
                    RATES[rate].0
                } else {
                    NONCE + index as u64
                };
                let mut h = build_request(6, 0xec, nonce);
                if cookie != 0 {
                    h[24..32].copy_from_slice(&cookie.to_be_bytes());
                    h[32..40].copy_from_slice(&CLIENT_RX.to_be_bytes());
                }
                let p = if signed {
                    signed_request(&h, 1, CMAC_KEY)
                } else {
                    h
                };
                (rfc_request_from_port(v6, 50_123 + index as u16, &p), gap)
            };
            let mut replies = 0usize;
            let mut latest = (0, 0);
            let mut rates = 0usize;
            let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, WarpClock<1_000>>(
                &[make(0, 0, 24, 0)],
                750_000,
                &[U::from(CMAC_KEY)],
                |frame, sfd, times, _| {
                    let index = replies;
                    replies += 1;
                    let eth = body(frame, frame.len() - 4, "xleave RATE");
                    let off = if v6 { 62 } else { 42 };
                    assert_eq!(
                        &eth[off - 6..off - 4],
                        &(50_123 + index as u16).to_be_bytes()
                    );
                    let p = &eth[off..];
                    assert_eq!(p.len(), if signed { 68 } else { 48 });
                    if signed {
                        assert_eq!(&p[52..], &cmac48(&p[..48]));
                    }
                    let t2 = be64(&p[32..40]);
                    let t3 = be64(&p[40..48]);
                    assert_ne!(t2, 0);
                    assert_ne!(t3, 0);
                    assert_ne!(t2, t3);
                    if rates == RATES.len() {
                        assert_ne!(p[1], 0);
                        assert_eq!(be64(&p[24..32]), CLIENT_RX);
                        // Compare the unwarped timestamp to the SFD
                        // of the last time reply, before the final RATE.
                        assert!(diff_ns(times.confirmed_t1(t3), ntp_at(latest.1)).abs() <= 45.0);
                        (vec![], true)
                    } else if p[1] == 0 {
                        assert!(index >= LIMIT, "RATE before exhausting the quota");
                        assert_eq!(&p[12..16], b"RATE");
                        assert_eq!((be64(&p[24..32]), t2, t3), RATES[rates]);
                        rates += 1;
                        // Keep presenting the last confirmed cookie. Restore
                        // the normal time quota only after the final RATE.
                        let gap = if rates == RATES.len() { 30_000 } else { 24 };
                        (vec![make(replies, latest.0, gap, rates)], false)
                    } else {
                        // Some over-limit requests are intentionally
                        // allowed by the limiter's probabilistic leak. Retry
                        // the same RATE case with the new confirmed cookie.
                        assert!(replies <= LIMIT + rates + 8, "quota never produced RATE");
                        if index < LIMIT {
                            assert_eq!(be64(&p[24..32]), NONCE + index as u64);
                        }
                        latest = (t2, sfd);
                        let next_cookie = if replies >= LIMIT { t2 } else { 0 };
                        (vec![make(replies, next_cookie, 24, rates)], false)
                    }
                },
            );
            assert_eq!(rates, RATES.len());
            assert!(replies >= LIMIT + RATES.len() + 1);
            assert_eq!(seen.len(), replies);
        }
    }
}

#[test]
fn rfc7822_s3_mii_upstream_rejects_malformed_tails_without_consuming_the_poll() {
    fn check<C: ConfigSet + 'static>(v6: bool) {
        let mut board = pins::<C, WarpClock<1_000>>();
        let poll = next_upstream_poll(&mut board, v6, 60_000);
        let Kind::Req(_, nonce) = kind(&poll.bytes) else { unreachable!() };
        let t2 = board.up_time(poll.sfd_tick, 0);
        let reference = u32::from_be_bytes(*b"GPS\0");
        let reply = build_reply(1, reference, nonce, t2, t2 + 1);
        let slot = usize::from(v6);
        for (case, tail) in wire_extension_tails::cases() {
            if wire_extension_tails::valid(&tail) {
                continue;
            }
            let mut payload = reply.clone();
            payload.extend_from_slice(&tail);
            board.send(&client_upstream_frame(v6, &payload), 12);
            assert!(board.run(850).is_empty(), "{case}");
            assert!(board.p.out(slot), "IPv6={v6}, {case} consumed the poll");
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0, "{case}");
        }

        let (_, valid_chain) = wire_extension_tails::cases()
            .into_iter()
            .find(|(name, _)| *name == "valid minimum chain")
            .expect("valid 16 + 28 byte extension chain");
        assert!(wire_extension_tails::valid(&valid_chain));
        let mut payload = reply;
        payload.extend_from_slice(&valid_chain);
        board.send(&client_upstream_frame(v6, &payload), 12);
        assert!(board.run(2_000).is_empty());
        assert!(!board.p.out(slot));
        check_upstream_sample(&board.p, v6, reference);
    }

    check::<CliCfg4>(false);
    check::<CliCfg6>(true);
}

fn check_plain_upstream_wire_validation<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let mut deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    deny[0] |= 0xc0;
    let slot = usize::from(v6);
    let addressed = |payload: &[u8], port: u16| {
        if v6 {
            udp6_frame(MAC, UP6_MAC, UP6, LL, 123, port, payload)
        } else {
            udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, port, payload)
        }
    };
    let mut bad_frames: Vec<_> = [0, 1, 24, 31, 32, 39, 40, 44, 47]
        .into_iter()
        .map(|n| addressed(&deny[..n], 123))
        .collect();
    bad_frames.extend((0..16).map(|bit| addressed(&deny, 123 ^ (1 << bit))));
    let mut errors = 0;
    for (i, frame) in bad_frames.iter().enumerate() {
        board.send(frame, 12);
        for reply in board.run(850) {
            assert!(i >= 9, "unexpected response for case {i}, IPv6={v6}");
            let dst = if v6 { 56 } else { 36 };
            let port = u16::from_be_bytes(frame[dst..dst + 2].try_into().unwrap());
            assert!(port < 49152, "reserved upstream port generated an ICMP error");
            if v6 {
                let packet = body(&reply.bytes, 62 + frame.len() - 14, "closed upstream UDP port");
                assert_eq!(packet[20], 58);
                assert_eq!(&packet[54..56], &[1, 4]);
                assert_eq!(&packet[62..], &frame[14..]);
                assert_eq!(fold(sum16(pseudo6(LL, UP6, 58, packet.len() - 54), &packet[54..])), 0xffff);
            } else {
                same(&reply.bytes, &giga_icmp4_error(frame, 3, 3, 0), "closed upstream UDP port");
            }
            errors += 1;
        }
        assert!(board.p.out(slot), "case {i} closed the poll, IPv6={v6}");
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }
    // The global ICMP error limiter permits one answer across this burst.
    assert_eq!(errors, 1);
    board.send(&addressed(&good, 123), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc5905_s9_1_empty_payload_and_wrong_destination_port_cannot_close_a_poll() {
    check_plain_upstream_wire_validation::<CliCfg4>(false);
    check_plain_upstream_wire_validation::<CliCfg6>(true);
}

fn check_random_upstream_port<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else { unreachable!() };
    let udp = if v6 { 54 } else { 34 };
    let port = u16::from_be_bytes(poll.bytes[udp..udp + 2].try_into().unwrap());
    assert!((49152..=65535).contains(&port));
    assert_eq!(&poll.bytes[udp + 2..udp + 4], &123u16.to_be_bytes());
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let good = if C::CMAC_KEY_ID == 0 { good } else { signed_request(&good, C::CMAC_KEY_ID, C::CMAC_KEY) };
    let frame = |dst, packet: &[u8]| {
        if v6 {
            udp6_frame(MAC, UP6_MAC, UP6, LL, 123, dst, packet)
        } else {
            udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, dst, packet)
        }
    };
    let slot = usize::from(v6);
    for wrong in [123, port ^ 4] {
        board.send(&frame(wrong, &good), 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(slot), "reply on incorrect UDP port {wrong}");
    }
    board.send(&frame(port, &good), 12);
    assert!(board.run(2000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
    let next = next_upstream_poll(&mut board, v6, 60_000);
    assert_eq!(&next.bytes[udp..udp + 2], &port.to_be_bytes());
}

#[test]
fn rfc9109_s4_native_upstream_reuses_only_its_allocated_port() {
    check_random_upstream_port::<CliCfg4<4, 0, 0, true>>(false);
    check_random_upstream_port::<CliCfg6<true>>(true);
    check_random_upstream_port::<CliCfg4<4, CMAC_KEY, CMAC_ID, true>>(false);
    check_random_upstream_port::<Signed6<true>>(true);
}

#[test]
fn rfc826_reception_invalid_arp_reply_fields_do_not_release_the_ntp_poll() {
    // Hardware type, protocol type, hardware/protocol address lengths,
    // operation and target protocol address, one mutation per run.
    for offset in [15, 17, 18, 19, 21, 41] {
        let mut board = pins::<CliCfg4, WarpClock<A_PINS>>();
        let query = board.next(60_000).expect("no ARP request");
        assert_eq!(kind(&query.bytes), Kind::ArpReq(UP4));
        let mut bad = arp_reply(UP4, UP4_MAC);
        bad[offset] ^= 1;
        board.send(&bad, 12);
        // WarpClock advances NTP time only. A second query in this short
        // physical interval would violate the shared resolution timer.
        assert!(board.run(850).is_empty(), "unexpected TX after ARP byte {offset}");
        assert!(!board.p.out(0));
        assert!(answer_resolution(&mut board, &query));
        let poll = next_upstream_poll(&mut board, false, 60_000);
        assert_eq!(&poll.bytes[..6], &mac6(UP4_MAC));
    }
}

#[test]
fn rfc5227_s2_1_1_arp_probe_finds_the_ntp_server_address_already_in_use() {
    let broadcast = 0xffff_ffff_ffff;
    let probe = |target| eth(broadcast, UP4_MAC, 0x0806, &arp(1, UP4_MAC, 0, 0, target));
    let mut board = pins::<GigaCfg<false>, DisciplinedClock>();
    board.send(&probe(IP4 ^ 0x40), 12);
    assert!(board.run(850).is_empty(), "probe for an unowned address");
    board.send(&probe(IP4), 12);
    let response = board.next(2_000).expect("no ARP reply to probe");
    let expected = eth(UP4_MAC, MAC, 0x0806, &arp(2, MAC, IP4, UP4_MAC, 0));
    same(&response.bytes, &expected, "ARP probe reply");
    assert!(board.run(850).is_empty(), "more than one reply to one probe");
}

fn check_upstream_resolution_waits_for_valid_advertisement(rejected: &[Vec<u8>]) {
    for (case, frame) in rejected.iter().enumerate() {
        let mut board = pins::<CliCfg6, WarpClock<A_PINS>>();
        let solicitation = board.next(60_000).expect("no neighbor solicitation");
        assert_eq!(kind(&solicitation.bytes), Kind::Ns(UP6));
        board.send(frame, 12);
        // WarpClock advances NTP time only. A second query in this short
        // physical interval would violate the shared resolution timer.
        assert!(board.run(850).is_empty(), "unexpected TX after advertisement {case}");
        assert!(!board.p.out(1));
        assert!(answer_resolution(&mut board, &solicitation));
        let request = next_upstream_poll(&mut board, true, 60_000);
        assert_eq!(&request.bytes[..6], &mac6(UP6_MAC));
    }
}

#[test]
fn rfc4861_s7_1_2_invalid_neighbor_advertisements_do_not_release_the_ntp_poll() {
    let known_good = na(UP6, UP6_MAC);
    let mut invalid_hop = known_good.clone();
    invalid_hop[21] = 254;
    let mut zero_hop = known_good.clone();
    zero_hop[21] = 0;
    let mut invalid_checksum = known_good.clone();
    invalid_checksum[56] ^= 1;
    let invalid_message = |offset, value| {
        let mut message = known_good[54..].to_vec();
        message[offset] = value;
        icmp6_frame(MAC, UP6_MAC, UP6, LL, message)
    };
    check_upstream_resolution_waits_for_valid_advertisement(&[
        invalid_hop,
        zero_hop,
        invalid_checksum,
        invalid_message(1, 1),
        invalid_message(25, 0),
        invalid_message(25, 2),
        invalid_message(8, 0xff),
    ]);
}

#[test]
fn rfc4861_s7_2_5_incomplete_neighbor_requires_target_link_layer_option() {
    let packet = na(UP6, UP6_MAC);
    let mut message = packet[54..78].to_vec();
    message[4] &= !0x20; // Override is clear when no TLLA is supplied.
    let no_tlla = icmp6_frame(MAC, UP6_MAC, UP6, LL, message);
    check_upstream_resolution_waits_for_valid_advertisement(&[no_tlla]);
}

#[test]
fn rfc4861_s7_1_2_solicited_advertisement_cannot_have_a_multicast_destination() {
    let packet = na(UP6, UP6_MAC);
    let multicast = icmp6_frame(
        giga_solicited_mac(LL), UP6_MAC, UP6, sn_addr(LL), packet[54..].to_vec(),
    );
    check_upstream_resolution_waits_for_valid_advertisement(&[multicast]);
}

fn check_ipv6_upstream_scope<const REMOTE: u128>(next_hop: u128, ns_source: u128, ntp_source: u128) {
    type Clock = WarpClock<A_PINS>;
    const NEXT_MAC: u64 = 0x0200_0000_0042;
    let mut board = pins::<CliCfg6<false, REMOTE>, Clock>();
    let mut advertisement = na(next_hop, NEXT_MAC)[54..].to_vec();
    // Only the off-link case uses the advertised neighbor as a router.
    if next_hop != REMOTE {
        advertisement[4] |= 0x80;
    }
    let response = icmp6_frame(MAC, NEXT_MAC, next_hop, ns_source, advertisement);
    let limit = board.n + 60_000;
    let poll = loop {
        let frame = board.next(limit.saturating_sub(board.n)).expect("IPv6 resolution did not complete");
        match kind(&frame.bytes) {
            Kind::Ns(target) => {
                assert_eq!(target, next_hop);
                assert_eq!(&frame.bytes[22..38], &ns_source.to_be_bytes());
                assert_eq!(&frame.bytes[38..54], &sn_addr(next_hop).to_be_bytes());
                board.send(&response, 12);
            }
            Kind::Req(true, _) => break frame,
            other => panic!("unexpected IPv6 output: {other:?}"),
        }
    };
    let frame = body(&poll.bytes, 62 + 48, "routed IPv6 NTP request");
    assert_eq!(&frame[..6], &mac6(NEXT_MAC));
    assert_eq!(&frame[22..38], &ntp_source.to_be_bytes());
    assert_eq!(&frame[38..54], &REMOTE.to_be_bytes());
    let udp = &frame[54..];
    assert_eq!(fold(sum16(giga_udp_pseudo(&frame, 54), udp)), u16::MAX);

    let Kind::Req(true, nonce) = kind(&poll.bytes) else { unreachable!() };
    let t2 = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let payload = build_reply(1, reference, nonce, t2, t2 + 1);
    if next_hop != REMOTE {
        let from_gateway = udp6_frame(MAC, NEXT_MAC, next_hop, ntp_source, 123, 123, &payload);
        board.send(&from_gateway, 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(1));
        assert_eq!(board.p.t41.get().raw(), 0);
    }
    let from_peer = udp6_frame(MAC, NEXT_MAC, REMOTE, ntp_source, 123, 123, &payload);
    board.send(&from_peer, 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(1));
    check_upstream_sample(&board.p, true, reference);
}

#[test]
fn rfc6724_s5_ipv6_upstream_uses_link_or_global_source_independently_of_next_hop() {
    const ROUTED: u128 = 0x2001_0db8_0001_0000_0000_0000_0000_0099;
    const ON_LINK: u128 = 0x2001_0db8_0000_0000_0000_0000_0000_0099;
    let global = Test::LOCAL_GUA;
    check_ipv6_upstream_scope::<UP6>(UP6, LL, LL);
    check_ipv6_upstream_scope::<ON_LINK>(ON_LINK, global, global);
    check_ipv6_upstream_scope::<ROUTED>(Test::GATEWAY_IP6, LL, global);
}

fn first_upstream_ports_for_seed<const SEED: u64>() -> [u16; 2] {
    let mut board = pins::<CliCfg4<4, 0, 0, true, true, SEED>, WarpClock<A_PINS>>();
    let ports = std::array::from_fn(|_| {
        let poll = next_upstream_poll(&mut board, false, 60_000);
        u16::from_be_bytes(poll.bytes[34..36].try_into().unwrap())
    });
    assert!(ports.into_iter().all(|port| (49152..=65535).contains(&port)));
    assert_ne!(ports[0], ports[1], "two associations share a port");
    ports
}

#[test]
fn rfc6056_s3_3_upstream_udp_ports_depend_on_the_seed_for_each_association() {
    let boots = [
        first_upstream_ports_for_seed::<0>(),
        first_upstream_ports_for_seed::<0x0123_4567_89ab_cdef>(),
        first_upstream_ports_for_seed::<{ u64::MAX }>(),
    ];
    // A collision across boots is allowed. A constant allocation for the
    // same association across all three deterministic boots is a regression.
    for slot in 0..2 {
        assert!(
            boots[1..].iter().any(|ports| ports[slot] != boots[0][slot]),
            "the seed does not change the port of association {slot}: {boots:?}"
        );
    }
}

#[test]
fn rfc9109_s4_distinct_ports_demultiplex_two_polls_to_the_same_upstream() {
    let mut board = pins::<CliCfg4<4, 0, 0, true, true>, WarpClock<A_PINS>>();
    let polls = [
        next_upstream_poll(&mut board, false, 60_000),
        next_upstream_poll(&mut board, false, 60_000),
    ];
    let ports = polls.each_ref().map(|p| u16::from_be_bytes(p.bytes[34..36].try_into().unwrap()));
    assert_eq!(ports.map(|p| p & 3), [0, 1]);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let frame = |port, payload: &[u8]| udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, port, payload);
    let Kind::Req(false, nonce) = kind(&polls[1].bytes) else { unreachable!() };
    let t = board.up_time(polls[1].sfd_tick, 0);
    let reply = build_reply(1, reference, nonce, t, t + 1);
    let mut deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    deny[0] |= 0xc0;
    let flags = [board.p.m_fl.read(0usize).raw(), board.p.m_fl.read(1usize).raw()];
    for packet in [&deny, &reply] {
        board.send(&frame(ports[0], packet), 12);
        assert!(board.run(850).is_empty());
        assert_eq!([board.p.m_fl.read(0usize).raw(), board.p.m_fl.read(1usize).raw()], flags);
        assert!(board.p.out(0) && board.p.out(1));
    }
    board.send(&frame(ports[1], &reply), 12);
    assert!(board.run(1500).is_empty());
    assert!(board.p.out(0) && !board.p.out(1));
    assert_eq!(board.p.rid1.get().raw(), u128::from(reference));
}

fn check_signed_reference_time<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else { unreachable!() };
    let slot = usize::from(v6);
    let t2 = board.up_time(poll.sfd_tick, 0);
    let t3 = t2 + 1;
    let reference = u32::from_be_bytes(*b"GPS\0");
    let mut reply = build_reply(1, reference, nonce, t2, t3);
    for reference_time in [t3 + 1, t3] {
        reply[16..24].copy_from_slice(&reference_time.to_be_bytes());
        let signed = signed_request(&reply, CMAC_ID, CMAC_KEY);
        board.send(&client_upstream_frame(v6, &signed), 12);
        assert!(board.run(2_000).is_empty());
        assert_eq!(board.p.out(slot), reference_time > t3);
        if reference_time > t3 {
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
    }
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc5905_s7_3_signed_future_reference_preserves_poll_until_valid_reply() {
    check_signed_reference_time::<CmacPeer>(false);
    check_signed_reference_time::<Signed6>(true);
}

fn check_upstream_zero_udp_checksum<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let mut payload = build_reply(1, reference, nonce, t, t + 1);
    // One opaque extension, with a final word chosen so the uncomplemented
    // UDP checksum is all ones. The trailer is 28 octets per RFC 7822 §3.
    payload.extend_from_slice(&[0xf9, 0, 0, 28]);
    payload.resize(76, 0);
    let mut frame = client_upstream_frame(v6, &payload);
    let udp = if v6 { 54 } else { 34 };
    frame[udp + 6..udp + 8].fill(0);
    let tail = frame.len() - 2;
    let correction = !fold(sum16(giga_udp_pseudo(&frame, udp), &frame[udp..]));
    frame[tail..].copy_from_slice(&correction.to_be_bytes());
    giga_set_udp_checksum(&mut frame);
    assert_eq!(&frame[udp + 6..udp + 8], &[0xff; 2]);
    let mut absent = frame.clone();
    absent[udp + 6..udp + 8].fill(0);
    let slot = usize::from(v6);
    board.send(&absent, 12);
    assert!(board.run(2_000).is_empty());
    assert_eq!(board.p.out(slot), v6);
    if v6 {
        assert_eq!(board.p.t41.get().raw(), 0);
        board.send(&frame, 12);
        assert!(board.run(2_000).is_empty());
        assert!(!board.p.out(slot));
    }
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc8200_s8_1_upstream_distinguishes_absent_and_encoded_zero_udp_checksum() {
    check_upstream_zero_udp_checksum::<CliCfg4>(false);
    check_upstream_zero_udp_checksum::<CliCfg6>(true);
}

fn check_ipv6_upstream_checksum_bits<C: ConfigSet + 'static>(signed: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, true, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let mut deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    deny[0] |= 0xc0;
    let payload = if signed {
        signed_request(&deny, CMAC_ID, CMAC_KEY)
    } else {
        deny
    };
    let frame = client_upstream_frame(true, &payload);
    let csum = u16::from_be_bytes(frame[60..62].try_into().unwrap());
    for bit in 0..16 {
        let mut bad = frame.clone();
        let changed = csum ^ (1 << bit);
        bad[60..62].copy_from_slice(&changed.to_be_bytes());
        board.send(&bad, 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(1), "checksum bit {bit}, signed={signed}");
        assert_eq!(board.p.t41.get().raw(), 0);
    }
    let normal = build_reply(1, reference, nonce, t, t + 1);
    let payload = if signed {
        signed_request(&normal, CMAC_ID, CMAC_KEY)
    } else {
        normal
    };
    board.send(&client_upstream_frame(true, &payload), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(1));
    check_upstream_sample(&board.p, true, reference);
}

#[test]
fn rfc8200_s8_1_upstream_drops_checksum_bit_errors_even_with_valid_cmac() {
    check_ipv6_upstream_checksum_bits::<CliCfg6>(false);
    check_ipv6_upstream_checksum_bits::<Signed6>(true);
}

fn timestamp_checksum_complement(old_time: u64, new_time: u64) -> [u8; 2] {
    // RFC 7821 Appendix A. Subtract the new timestamp's sum from the old.
    let old = fold(sum16(0, &old_time.to_be_bytes()));
    let new = fold(sum16(0, &new_time.to_be_bytes()));
    fold(u32::from(old) + u32::from(!new)).to_be_bytes()
}

fn check_received_checksum_complement<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let initial_t3 = t + 1;
    let actual_t3 = t + (2 << 16);
    let mut payload = build_reply(1, reference, nonce, t, initial_t3);
    payload.extend_from_slice(&[0x20, 0x05, 0, 28]);
    payload.resize(76, 0);
    let mut frame = client_upstream_frame(v6, &payload);
    let udp = if v6 { 54 } else { 34 };
    let ntp = udp + 8;
    let tail = frame.len() - 2;
    let pseudo = giga_udp_pseudo(&frame, udp);
    assert_eq!(fold(sum16(pseudo, &frame[udp..])), 0xffff);

    // Apply the timestamp correction without changing the UDP header.
    frame[ntp + 40..ntp + 48].copy_from_slice(&actual_t3.to_be_bytes());
    assert_ne!(fold(sum16(pseudo, &frame[udp..])), 0xffff);
    board.send(&frame, 12);
    assert!(board.run(850).is_empty());
    let slot = usize::from(v6);
    assert!(board.p.out(slot), "uncompensated update, IPv6={v6}");
    assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);

    frame[tail..].copy_from_slice(&timestamp_checksum_complement(initial_t3, actual_t3));
    assert_eq!(fold(sum16(pseudo, &frame[udp..])), 0xffff);
    board.send(&frame, 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc7821_s3_2_4_upstream_accepts_a_compensated_timestamp_update() {
    check_received_checksum_complement::<CliCfg4>(false);
    check_received_checksum_complement::<CliCfg6>(true);
}

#[test]
fn rfc7821_a_ipv6_timestamp_compensation_preserves_encoded_zero_udp_checksum() {
    const UDP: usize = 54;
    const NTP: usize = UDP + 8;
    let mut board = pins::<CliCfg6, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, true, 60_000);
    let Kind::Req(true, nonce) = kind(&poll.bytes) else { unreachable!() };
    let t2 = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let initial_t3 = t2 + 1;
    let corrected_t3 = t2 + (3 << 16);
    let mut reply = build_reply(1, reference, nonce, t2, initial_t3);
    reply.extend_from_slice(&[0xf9, 0, 0, 16]);
    reply.resize(64, 0);
    reply.extend_from_slice(&[0x20, 0x05, 0, 28]);
    reply.resize(92, 0);
    let mut frame = client_upstream_frame(true, &reply);

    // Balance the initial UDP sum in the opaque first extension, leaving
    // the final Checksum Complement field zero before the T3 correction.
    let pseudo = giga_udp_pseudo(&frame, UDP);
    frame[UDP + 6..UDP + 8].fill(0);
    let balance = !fold(sum16(pseudo, &frame[UDP..]));
    frame[NTP + 62..NTP + 64].copy_from_slice(&balance.to_be_bytes());
    assert_eq!(fold(sum16(pseudo, &frame[UDP..])), u16::MAX);
    giga_set_udp_checksum(&mut frame);
    assert_eq!(&frame[UDP + 6..UDP + 8], &[0xff; 2]);

    frame[NTP + 40..NTP + 48].copy_from_slice(&corrected_t3.to_be_bytes());
    assert_ne!(fold(sum16(pseudo, &frame[UDP..])), u16::MAX);
    let end = frame.len();
    let mut compensated = frame.clone();
    compensated[end - 2..end]
        .copy_from_slice(&timestamp_checksum_complement(initial_t3, corrected_t3));
    assert_eq!(fold(sum16(pseudo, &compensated[UDP..])), u16::MAX);
    let mut absent = compensated.clone();
    absent[UDP + 6..UDP + 8].fill(0);
    for rejected in [frame, absent] {
        board.send(&rejected, 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(1));
        assert_eq!(board.p.t41.get().raw(), 0);
    }

    board.send(&compensated, 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(1));
    check_upstream_sample(&board.p, true, reference);
}

#[test]
fn rfc7821_a_server_echoes_a_compensated_t1_and_ignores_invalid_checksums() {
    const INITIAL: u64 = 0x3210_fedc_a980_7654;
    const PORT: u16 = 39000;
    let quota = Test::RATE_LIMIT_PER_S;
    for v6 in [false, true] {
        let udp = if v6 { 54 } else { 34 };
        let ntp = udp + 8;
        let mut frames = Vec::new();
        let corrected = |i: u16| INITIAL + (u64::from(i + 1) << 16);
        for i in 0..quota {
            let mut query = build_request(6, 0xec, INITIAL);
            query.extend_from_slice(&[0x20, 0x05, 0, 28]);
            query.resize(76, 0);
            let mut frame = rfc_request_from_port(v6, PORT + i, &query);
            let pseudo = giga_udp_pseudo(&frame, udp);
            let tail = frame.len() - 2;
            frame[ntp + 40..ntp + 48].copy_from_slice(&(corrected(i) + 1).to_be_bytes());
            assert_ne!(fold(sum16(pseudo, &frame[udp..])), 0xffff);
            frames.push((frame.clone(), 120));

            frame[ntp + 40..ntp + 48].copy_from_slice(&corrected(i).to_be_bytes());
            frame[tail..].copy_from_slice(&timestamp_checksum_complement(INITIAL, corrected(i)));
            assert_eq!(fold(sum16(pseudo, &frame[udp..])), 0xffff);
            frames.push((frame, 120));
        }
        let mut replies = 0;
        let seen = clocks_with_keys::<Rx40b, Tx40b, GigaCfg<true>, DisciplinedClock>(
            &frames,
            100_000,
            &[],
            |frame, _, _, _| {
                assert!(replies < quota);
                let eth = body(frame, frame.len() - 4, "Checksum Complement reply");
                let packet = &eth[ntp..];
                assert_eq!(packet.len(), 48);
                assert_eq!(packet[1], 16, "rejected requests consumed the quota");
                assert_eq!(&eth[udp + 2..udp + 4], &(PORT + replies).to_be_bytes());
                assert_eq!(be64(&packet[24..32]), corrected(replies));
                replies += 1;
                (vec![], false)
            },
        );
        assert_eq!(seen.len(), frames.len());
        assert_eq!(replies, quota);
    }
}
