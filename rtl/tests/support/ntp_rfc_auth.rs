// SPDX-License-Identifier: Apache-2.0
// These helpers live in the bench because the NTP hardware only signs a
// complete 48-byte header. Construct alternate RFC 4493 messages here.
fn cmac_test_message(message: &[u8], key: u128) -> [u8; 16] {
    use ntp_fpga::ntp_cmac::{schedule, subkey};
    if !message.is_empty() && message.len().is_multiple_of(16) {
        return cmac_full_blocks(message, key);
    }
    let k1 = subkey(schedule(key));
    let k2 = (k1 << 1) ^ if k1 >> 127 != 0 { 0x87 } else { 0 };
    let mut padded = message.to_vec();
    padded.push(0x80);
    padded.resize(padded.len().next_multiple_of(16), 0);
    // cmac_full_blocks applies K1 at the last block. Pre-XOR K1 ^ K2
    // so the intended K2 is the only effective subkey.
    let last = padded.len() - 16;
    for (byte, mask) in padded[last..].iter_mut().zip((k1 ^ k2).to_be_bytes()) {
        *byte ^= mask;
    }
    cmac_full_blocks(&padded, key)
}

#[test]
fn rfc4493_s4_empty_and_incomplete_block_vectors_use_k2() {
    let m: Vec<u8> = [
        0x6bc1bee22e409f96e93d7e117393172au128,
        0xae2d8a571e03ac9c9eb76fac45af8e51,
        0x30c81c46a35ce411e5fbc1191a0a52ef,
    ]
    .into_iter()
    .flat_map(u128::to_be_bytes)
    .collect();
    for (length, tag) in [
        (0, 0xbb1d6929e95937287fa37d129b756746u128),
        (40, 0xdfa66747de9ae63030ca32611497c827),
    ] {
        assert_eq!(cmac_test_message(&m[..length], CMAC_KEY), tag.to_be_bytes());
    }
}

#[test]
fn rfc4493_s2_3_key_schedule_and_provisioned_subkeys_agree_for_sparse_keys() {
    use ntp_fpga::ntp_cmac::{next_key, schedule, server_subkeys, subkey, xtime};
    // OpenSSL AES-128-ECB of zero, followed by CMAC doubling. Cover both
    // branches of the carry into the reduction polynomial.
    let keys_and_k1 = [
        (0u128, 0xcdd297a9df1458771099f4b39468565c_u128),
        (CMAC_KEY, 0xfbeed618357133667c85e08f7236a8de),
        (
            0xffffffffffffffffffffffffffffffff,
            0x43ec4b190efabf9b12c8908a717f92df,
        ),
    ];
    let all_keys: Vec<_> = keys_and_k1
        .into_iter()
        .map(|(key, _)| key)
        .chain((0..128).map(|bit| 1u128 << bit))
        .collect();
    let provisioned = server_subkeys(&all_keys);
    assert_eq!(provisioned.len(), all_keys.len());
    for (index, key) in all_keys.into_iter().enumerate() {
        let expected = schedule(key);
        let mut current = U::from(key);
        let mut rcon = U::<8>::from(1u8);
        for &round in &expected[1..] {
            current = next_key(current, rcon);
            rcon = xtime(rcon);
            assert_eq!(current.raw(), round, "key index {index}");
        }
        let k1 = subkey(expected);
        if index < keys_and_k1.len() {
            assert_eq!(k1, keys_and_k1[index].1, "key index {index}");
        }
        assert_eq!(provisioned[index], if key == 0 { 0 } else { k1 });
    }
}

fn auth_extension_message(header: &[u8], key_id: u32, key: u128, lengths: &[usize]) -> Vec<u8> {
    let mut packet = header.to_vec();
    for (i, &length) in lengths.iter().enumerate() {
        packet.extend_from_slice(&(0xf914u16 + i as u16).to_be_bytes());
        packet.extend_from_slice(&(length as u16).to_be_bytes());
        packet.extend((4..length).map(|byte| (byte * 7 + i) as u8));
    }
    let tag = cmac_test_message(&packet, key);
    packet.extend_from_slice(&key_id.to_be_bytes());
    packet.extend_from_slice(&tag);
    packet
}

#[test]
fn rfc7822_s3_mixed_server_rejects_unsupported_extensions_in_both_profiles() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    for v6 in [false, true] {
        let nonce = 0x7318_a93a_f00d_0001;
        let h = build_request(6, 0xec, nonce);
        let signed = signed_request(&h, 1, CMAC_KEY);
        let mut frames = Vec::new();
        for lengths in [&[16][..], &[28], &[16, 28], &[16, 32], &[64, 124]] {
            let extended = auth_extension_message(&h, 1, CMAC_KEY, lengths);
            // Both a valid tag covering the extensions and an unsupported
            // unsigned tail must fail in the fixed-size mixed profile.
            frames.push((cmac_request_frame(v6, &extended), 120));
            let bare = &extended[..extended.len() - 20];
            frames.push((cmac_request_frame(v6, bare), 120));
        }
        let mut expected = VecDeque::new();
        let limit = Test::RATE_LIMIT_PER_S;
        for i in 0..=limit {
            let packet = if i % 2 == 0 { &h } else { &signed };
            frames.push((rfc_request_from_port(v6, 40000 + i, packet), 120));
            expected.push_back((40000 + i, i % 2 != 0, i == limit));
        }
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &frames,
            160_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let (port, auth, rate) = expected.pop_front().expect("unexpected reply");
                let eth = body(frame, frame.len() - 4, "RFC 7822");
                let off = if v6 { 62 } else { 42 };
                let p = &eth[off..];
                assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
                assert_eq!(be64(&p[24..32]), nonce);
                assert_eq!(p.len(), if auth { 68 } else { 48 });
                assert_eq!(p[1], if rate { 0 } else { 16 });
                if auth {
                    assert_eq!(&p[48..52], &1u32.to_be_bytes());
                    assert_eq!(&p[52..], &cmac48(&p[..48]));
                }
                (vec![], false)
            },
        );
        assert_eq!(sent.len(), frames.len());
        assert!(expected.is_empty());
    }
}

fn auth_extension_upstream<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let kiss = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    for header in [&good, &kiss] {
        for lengths in [&[16][..], &[28], &[16, 28], &[16, 32], &[64, 124]] {
            let packet = auth_extension_message(header, CMAC_ID, CMAC_KEY, lengths);
            board.send(&client_upstream_frame(v6, &packet), 12);
            assert!(board.run(850).is_empty());
            assert!(
                board.p.out(usize::from(v6)),
                "extended signed reply closed the poll"
            );
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
    }
    let valid = signed_request(&good, CMAC_ID, CMAC_KEY);
    board.send(&client_upstream_frame(v6, &valid), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(usize::from(v6)));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc8573_s3_upstream_keeps_poll_open_after_correctly_signed_unsupported_extensions() {
    auth_extension_upstream::<CmacPeer>(false);
    auth_extension_upstream::<Signed6>(true);
}

#[test]
fn rfc8573_s3_sparse_key_ids_select_the_correct_key_in_both_directions() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let mut keys = vec![U::<128>::from(0u8); 1024];
    // Walk each address bit in the key RAM and include the last slot.
    let ids: Vec<_> = [1u32, 1024]
        .into_iter()
        .chain((0..10).map(|bit| 1 + (1 << bit)))
        .collect();
    for &id in &ids {
        keys[id as usize - 1] = U::from(CMAC_KEY ^ u128::from(id).rotate_left(71));
    }
    let mut frames = Vec::new();
    let mut replies = VecDeque::new();
    for v6 in [false, true] {
        for &id in ids.iter().rev() {
            let nonce = 0x7710_0000_0000_0000 + frames.len() as u64;
            let port = 49000 + frames.len() as u16;
            let h = build_request(6, 0xec, nonce);
            let key = keys[id as usize - 1].raw();
            // The high ID bits must participate in validation even though
            // only ten bits participate in the hardware address.
            let alias = id + 1024;
            for packet in [
                signed_request(&h, alias, key),
                signed_request(&h, id, key ^ 1),
            ] {
                frames.push((rfc_request_from_port(v6, port, &packet), 120));
            }
            frames.push((
                rfc_request_from_port(v6, port, &signed_request(&h, id, key)),
                120,
            ));
            replies.push_back((v6, nonce, port, id, key));
        }
    }
    let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
        &frames,
        260_000,
        &keys,
        |frame, _, _, _| {
            let (v6, nonce, port, id, key) = replies.pop_front().expect("unexpected reply");
            let eth = body(frame, frame.len() - 4, "sparse keys");
            let off = if v6 { 62 } else { 42 };
            let p = &eth[off..];
            assert_eq!(p.len(), 68);
            assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
            assert_eq!(be64(&p[24..32]), nonce);
            assert_eq!(&p[48..52], &id.to_be_bytes());
            assert_eq!(&p[52..], &cmac48_with_key(&p[..48], key));
            (vec![], false)
        },
    );
    assert_eq!(seen.len(), frames.len());
    assert!(replies.is_empty());
}

// Keep each NTP byte intact so only the transport checksum changes.
fn bad_auth_udp_checksum(mut frame: Vec<u8>, v6: bool) -> Vec<u8> {
    let at = if v6 { 60 } else { 40 };
    let good = u16::from_be_bytes(frame[at..at + 2].try_into().unwrap());
    // IPv4 permits a zero checksum, so choose a different nonzero one.
    let bad = if good == 1 { 2u16 } else { 1u16 };
    frame[at..at + 2].copy_from_slice(&bad.to_be_bytes());
    frame
}

#[test]
fn rfc8573_s3_signed_server_requests_also_require_a_valid_udp_checksum() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    for v6 in [false, true] {
        let header = build_request(6, 0xec, 0x3210_fedc_a980_7654);
        let signed = signed_request(&header, 1, CMAC_KEY);
        let limit = Test::RATE_LIMIT_PER_S;
        let mut frames: Vec<_> = (0..=limit)
            .map(|i| {
                (
                    bad_auth_udp_checksum(rfc_request_from_port(v6, 32000 + i, &signed), v6),
                    120,
                )
            })
            .collect();
        frames.extend((0..=limit).map(|i| (rfc_request_from_port(v6, 33000 + i, &signed), 120)));
        let mut count = 0u16;
        let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &frames,
            160_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let eth = body(frame, frame.len() - 4, "signed UDP checksum");
                let off = if v6 { 62 } else { 42 };
                let p = &eth[off..];
                assert_eq!(&eth[off - 6..off - 4], &(33000 + count).to_be_bytes());
                assert_eq!(p.len(), 68);
                assert_eq!(p[1], if count == limit { 0 } else { 16 });
                assert_eq!(&p[52..], &cmac48(&p[..48]));
                count += 1;
                (vec![], false)
            },
        );
        assert_eq!(seen.len(), frames.len());
        assert_eq!(count, limit + 1);
    }
}
