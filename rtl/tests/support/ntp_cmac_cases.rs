// SPDX-License-Identifier: Apache-2.0
// Signed NTP exchanges through the complete split-clock MII model. Rebuild
// UDP and Ethernet checksums after mutation so only NTP can reject the packet.

fn signed_client_exchange<C: ConfigSet + 'static>(v6: bool, code: [u8; 4]) {
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let request = next_upstream_poll(&mut board, v6, 15_000);
    let Kind::Req(_, nonce) = kind(&request.bytes) else {
        unreachable!()
    };
    let slot = usize::from(v6);
    let first = if v6 { 62 } else { 42 };
    let payload = &request.bytes[first..request.bytes.len() - 4];
    assert_eq!(payload.len(), 68);
    assert_eq!(&payload[48..52], &CMAC_ID.to_be_bytes());
    assert_eq!(&payload[52..], &cmac48(&payload[..48]));

    let mut kiss = build_reply(0, u32::from_be_bytes(code), nonce, nonce, nonce);
    kiss[0] |= 0xc0;
    let signed = signed_request(&kiss, CMAC_ID, CMAC_KEY);
    let mut damaged = signed.clone();
    damaged[52] ^= 0x80;
    let mut stale = kiss.clone();
    stale[24] ^= 1;
    let mut extended = signed.clone();
    extended.extend_from_slice(&[0; 4]);
    for bad in [
        kiss.clone(),
        signed_request(&kiss, CMAC_ID + 1, CMAC_KEY),
        signed_request(&kiss, CMAC_ID, CMAC_KEY_LAST),
        signed_request(&stale, CMAC_ID, CMAC_KEY),
        signed[..67].to_vec(),
        extended,
        damaged,
    ] {
        board.send(&client_upstream_frame(v6, &bad), 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(slot), "bad {code:?} closed slot {slot}");
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }

    board.send(&client_upstream_frame(v6, &signed), 12);
    assert!(board.run(1000).is_empty());
    assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    if code == *b"INIT" {
        // Even a valid CMAC does not make INIT actionable. Leave the first
        // request unanswered until its normal deadline.
        assert!(board.p.out(slot), "signed INIT consumed the poll");
        let next = next_upstream_poll(&mut board, v6, 20_000);
        let elapsed = board.up_time(next.sfd_tick, 0) - board.up_time(request.sfd_tick, 0);
        assert!(elapsed.abs_diff(2u64 << 32) < 1u64 << 29);
        let Kind::Req(_, new_nonce) = kind(&next.bytes) else {
            unreachable!()
        };
        assert_ne!(new_nonce, nonce);
        board.send(&client_upstream_frame(v6, &signed), 12);
        assert!(board.run(850).is_empty());
        assert!(board.p.out(slot), "replay consumed the new poll");
        // Check a stale actionable code as well as two correctly addressed,
        // authenticated codes that must leave the new poll open.
        for (code, origin) in [(*b"RATE", nonce), (*b"STEP", new_nonce), (*b"ZZZZ", new_nonce)] {
            let mut header = build_reply(0, u32::from_be_bytes(code), origin, 0, 0);
            header[0] |= 0xc0;
            let message = signed_request(&header, CMAC_ID, CMAC_KEY);
            board.send(&client_upstream_frame(v6, &message), 12);
            assert!(board.run(850).is_empty());
            assert!(board.p.out(slot), "{code:?} consumed the new poll");
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
        let stamp = board.up_time(next.sfd_tick, 0);
        let id = u32::from_be_bytes(*b"RATE");
        let mut reply = build_reply(1, id, new_nonce, stamp, board.up_time(board.n * 2, 0));
        reply[0] = 0x9c; // LI=2, VN=3, server mode. A stratum-1 RefID is not a KoD.
        let answer = signed_request(&reply, CMAC_ID, CMAC_KEY);
        board.send(&client_upstream_frame(v6, &answer), 12);
        assert!(board.run(2_000).is_empty());
        assert!(!board.p.out(slot));
        check_upstream_sample(&board.p, v6, id);
    } else {
        // RATE, DENY and RSTR all cancel the next two-second poll.
        assert!(!board.p.out(slot), "authenticated {code:?} left the poll open");
        assert!(
            board.run(25_000).is_empty(),
            "unexpected retry after {code:?}"
        );
    }
}

#[test]
fn signed_kisses_require_a_valid_tag_key_and_current_nonce() {
    for code in [*b"RATE", *b"DENY", *b"RSTR", *b"INIT"] {
        signed_client_exchange::<CmacPeer>(false, code);
        signed_client_exchange::<Signed6>(true, code);
    }
}

#[test]
fn every_signed_request_byte_is_checked_before_spending_quota() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    let keys = [U::<128>::from(CMAC_KEY), U::from(CMAC_KEY_LAST)];
    for v6 in [false, true] {
        let header = build_request(6, 0xec, 0x1020_3040_5060_7080);
        let signed = signed_request(&header, 1, CMAC_KEY);
        let mut frames = Vec::new();
        for i in 0..signed.len() {
            let mut corrupted = signed.clone();
            // Even the first byte keeps a valid version and mode.
            corrupted[i] ^= 0x40;
            frames.push((cmac_request_frame(v6, &corrupted), 80));
        }
        // A syntactically valid key ID with a different provisioned key.
        let mut switched = signed.clone();
        switched[51] = 2;
        frames.push((cmac_request_frame(v6, &switched), 80));
        // All partial final words and trailing full words are invalid.
        for len in (49..=72).filter(|&len| len != 68) {
            let mut invalid = signed.clone();
            invalid.resize(len, 0);
            frames.push((cmac_request_frame(v6, &invalid), 80));
        }
        let limit = usize::from(Test::RATE_LIMIT_PER_S);
        for i in 0..=limit {
            let mut valid = build_request(6, 0xec, 100 + i as u64);
            valid[0] = if i % 2 == 0 { 0x1b } else { 0x23 };
            let packet = signed_request(&valid, 2, CMAC_KEY_LAST);
            frames.push((cmac_request_frame(v6, &packet), 80));
        }
        let mut replies = 0;
        let seen = clocks_with_keys::<Rx40a, Tx40a, Mixed, DisciplinedClock>(
            &frames,
            400_000,
            &keys,
            |frame, _, _, _| {
                let eth = body(frame, frame.len() - 4, "signed quota");
                let p = &eth[if v6 { 62 } else { 42 }..];
                assert_eq!(p.len(), 68);
                assert_eq!(be64(&p[24..32]), 100 + replies as u64);
                assert_eq!(p[0], if replies % 2 == 0 { 0xdc } else { 0xe4 });
                assert_eq!(&p[48..52], &2u32.to_be_bytes());
                assert_eq!(&p[52..], &cmac48_with_key(&p[..48], CMAC_KEY_LAST));
                if replies == limit {
                    assert_eq!(p[1], 0);
                    assert_eq!(&p[12..16], b"RATE");
                    assert_eq!(&p[16..24], &[0; 8]);
                    check_rate_dates(p);
                } else {
                    assert_eq!(p[1], 16, "early KoD");
                }
                replies += 1;
                (vec![], false)
            },
        );
        assert_eq!(seen.len(), frames.len());
        assert_eq!(replies, limit + 1);
    }
}
