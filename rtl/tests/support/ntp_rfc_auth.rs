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
fn rfc4493_s2_4_padding_matches_openssl_at_every_final_block_length() {
    // OpenSSL AES-128-CBC CMAC with the key from RFC 4493 §4.
    // Vector n authenticates the first n bytes of 00 01 02 ... 1f.
    const TAGS: [u128; 33] = [
        0xbb1d6929e95937287fa37d129b756746,
        0x2beceaa81bbd0f09a26bc4ad28b7dd18,
        0x211a9792c8485ef94af554694afcf301,
        0x91ea709961f279e840b1f4a5545a5695,
        0xf094c567e65d63f205ab7b336401ea13,
        0xbe94d527e7a61a0808a66691193af651,
        0x9b572ea92e7ae50d3e1198aeb11f78f2,
        0x2100a51b59ef580e11e60693faa74934,
        0x19a9b1e855ff77859261d2ee682b3a0b,
        0xa03ad99457d0520a39a74ded6797fb5b,
        0x2949fcc4b59e67656cc0dd60e948f244,
        0xf6a468741f488f758b2a59dc8ca4e070,
        0xf519413b937f87352e480b964c7f51e8,
        0x00282b7322d2b544400c78b4ba5bbd6b,
        0xfe7d2683a9e389d45db57c5a5a9bc8d8,
        0xca408858080e7bd3b33d01bacf371965,
        0x5c7efb43900da87c2b8d87ee066d791b,
        0x039b5275a5bb111e9d2daf0c79442ea1,
        0x8deda026ec207220bf9dc23346259583,
        0x806c52fbbbac9a66b4b9e2a0843a3c88,
        0xb917fe970f3d5a2d722211c6d7329416,
        0xec26f07c0bee2e40fa3699d9ea8fe266,
        0x2d390afe1bca7e6bc11b848d25b4c998,
        0xc41eb0fe68fb865d2b39a4e8c097bed4,
        0x2a8574da1a6d949ca6496a642cb5a651,
        0x50a9e55674c44e960a12687c554f226e,
        0x609b4181ad7b687d0a9a0f71b6458f7a,
        0x5c8101ea99580f726437ad9bbadae2d8,
        0xcb22e85500b29c05b9293450eaaccb6c,
        0x83cd2f25bb4a71215bfca12bdff2fee9,
        0xb616d82115ba6863f4fa19580c211400,
        0xd4798230bf11307900db0f0266145ab9,
        0xe9085e5b1ceb861cd00b0bf72ff5111b,
    ];
    let message: Vec<u8> = (0..32).collect();
    for (length, tag) in TAGS.into_iter().enumerate() {
        assert_eq!(
            cmac_test_message(&message[..length], CMAC_KEY),
            tag.to_be_bytes(),
            "message length {length}"
        );
    }
}

#[test]
fn rfc4493_s2_3_key_schedule_and_provisioned_subkeys_agree_for_sparse_keys() {
    use ntp_fpga::ntp_cmac::{schedule, server_subkeys, subkey};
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
fn rfc7822_s3_mixed_server_validates_signed_extensions_before_rate_limiting() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    for v6 in [false, true] {
        let nonce = 0x7318_a93a_f00d_0001;
        let h = build_request(6, 0xec, nonce);
        let signed = signed_request(&h, 1, CMAC_KEY);
        let mut frames = Vec::new();
        mod tails {
            include!("ntp_extension_tails.rs");
        }
        for (i, (_, tail)) in tails::cases().into_iter().enumerate() {
            let mut bare = h.clone();
            bare.extend(tail);
            frames.push((rfc_request_from_port(v6, 41000 + i as u16, &bare), 120));
        }
        let mut expected = VecDeque::new();
        let limit = Test::RATE_LIMIT_PER_S;
        for (i, lengths) in [&[16][..], &[20], &[24], &[28], &[16, 28], &[16, 32], &[64, 124]].into_iter().enumerate() {
            let extended = auth_extension_message(&h, 1, CMAC_KEY, lengths);
            let end = extended.len() - 20;
            let mut corrupted = extended.clone();
            corrupted[52] ^= 1;
            let mut header_only = extended.clone();
            header_only[end + 4..].copy_from_slice(&cmac48(&h));
            let mut bad_length = extended[..end].to_vec();
            bad_length[50..52].copy_from_slice(&12u16.to_be_bytes());
            let tag = cmac_test_message(&bad_length, CMAC_KEY);
            bad_length.extend_from_slice(&1u32.to_be_bytes());
            bad_length.extend_from_slice(&tag);
            let mut wrong_id = extended.clone();
            wrong_id[end..end + 4].copy_from_slice(&2u32.to_be_bytes());
            for packet in [&extended[..end], &corrupted, &header_only, &bad_length, &wrong_id, &extended[..extended.len()-1]] {
                frames.push((cmac_request_frame(v6, packet), 120));
            }
            let port = 42000 + i as u16;
            frames.push((rfc_request_from_port(v6, port, &extended), 120));
            expected.push_back((port, true, i as u16 >= limit));
        }
        let accepted = expected.len() as u16;
        for i in 0..limit + 8 {
            let packet = if i % 2 == 0 { &h } else { &signed };
            frames.push((rfc_request_from_port(v6, 40000 + i, packet), 120));
            expected.push_back((40000 + i, i % 2 != 0, i + accepted >= limit));
        }
        let mut saw_rate = false;
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &frames,
            600_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let (port, auth, rate) = expected.pop_front().expect("unexpected reply");
                let eth = body(frame, frame.len() - 4, "RFC 7822");
                let off = if v6 { 62 } else { 42 };
                let p = &eth[off..];
                assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
                assert_eq!(be64(&p[24..32]), nonce);
                assert_eq!(p.len(), if auth { 68 } else { 48 });
                if p[1] == 0 {
                    assert!(rate, "early RATE on port {port}");
                    assert_eq!(&p[12..16], b"RATE");
                    saw_rate = true;
                } else {
                    // The limiter can leak a normal reply beyond the quota.
                    assert_eq!(p[1], 16);
                }
                if auth {
                    assert_eq!(&p[48..52], &1u32.to_be_bytes());
                    assert_eq!(&p[52..], &cmac48(&p[..48]));
                }
                (vec![], false)
            },
        );
        assert_eq!(sent.len(), frames.len());
        assert!(expected.is_empty());
        assert!(saw_rate, "IPv6={v6}");
    }
}

fn mtu_auth_extension_lengths(v6: bool) -> [usize; 2] {
    // A total IP length of 1500 includes IP, UDP, 48 NTP header
    // octets, the extension chain and the 20-octet Key ID and tag.
    let ip_header = if v6 { 40 } else { 20 };
    let extensions = 1500 - ip_header - 8 - 48 - 20;
    [16, extensions - 16]
}

#[test]
fn rfc8573_s3_mtu_extended_request_and_short_requests_coexist_on_mii() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const PORT: u16 = 41000;
    const BASE_NONCE: u64 = 0x7527_9133_1234_5678;
    for v6 in [false, true] {
        let header = build_request(6, PREC, BASE_NONCE);
        let extended = auth_extension_message(&header, 1, CMAC_KEY, &mtu_auth_extension_lengths(v6));
        let mtu_frame = rfc_request_from_port(v6, PORT, &extended);
        assert_eq!(mtu_frame.len(), 1514);
        let mut corrupted = extended.clone();
        let last_extension_byte = corrupted.len() - 21;
        corrupted[last_extension_byte] ^= 1;
        let bad_mtu = rfc_request_from_port(v6, PORT + 3, &corrupted);
        let plain = build_request(6, PREC, BASE_NONCE + 1);
        let signed = signed_request(&build_request(6, PREC, BASE_NONCE + 2), 1, CMAC_KEY);
        let frames = [
            (bad_mtu, 12),
            (mtu_frame.clone(), 12),
            (rfc_request_from_port(v6, PORT + 1, &plain), 12),
            (mtu_frame, 12),
            (rfc_request_from_port(v6, PORT + 2, &signed), 12),
        ];
        let mut origins = Vec::new();
        clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &frames,
            220_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let eth = body(frame, frame.len() - 4, "MTU AES-CMAC server");
                let off = if v6 { 62 } else { 42 };
                let response = &eth[off..];
                let expected = [0u16, 1, 0, 2];
                let index = expected[origins.len()];
                let port = PORT + index;
                assert_eq!(&eth[off - 6..off - 4], &port.to_be_bytes());
                let origin = be64(&response[24..32]);
                assert_eq!(origin, BASE_NONCE + index as u64);
                if index == 1 {
                    assert_eq!(response.len(), 48);
                } else {
                    assert_eq!(response.len(), 68);
                    assert_eq!(&response[48..52], &1u32.to_be_bytes());
                    assert_eq!(&response[52..], &cmac48(&response[..48]));
                }
                origins.push(origin);
                (vec![], false)
            },
        );
        assert_eq!(origins, [BASE_NONCE, BASE_NONCE + 1, BASE_NONCE, BASE_NONCE + 2]);
    }
}

fn malformed_auth_extension_upstream<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let kiss = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    let mtu = mtu_auth_extension_lengths(v6);
    for header in [&good, &kiss] {
        for lengths in [&[16][..], &[28], &[16, 28], &[16, 32], &[64, 124], &mtu] {
            let mut packet = auth_extension_message(header, CMAC_ID, CMAC_KEY, lengths);
            let tag_start = packet.len() - 16;
            // Keep the MAC valid while the first field claims more bytes than exist.
            let overrun = (lengths.iter().sum::<usize>() as u16 + 4).to_be_bytes();
            packet[50..52].copy_from_slice(&overrun);
            let tag = cmac_test_message(&packet[..tag_start - 4], CMAC_KEY);
            packet[tag_start..].copy_from_slice(&tag);
            let frame = client_upstream_frame(v6, &packet);
            board.send(&frame, 12);
            assert!(board.run(850.max(2 * frame.len() as u64 + 400)).is_empty());
            assert!(
                board.p.out(usize::from(v6)),
                "signed malformed extension chain closed the poll"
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
fn rfc8573_s3_upstream_keeps_poll_open_after_signed_malformed_extensions() {
    malformed_auth_extension_upstream::<CmacPeer>(false);
    malformed_auth_extension_upstream::<Signed6>(true);
}

fn check_upstream_authenticates_the_complete_extension_chain<C: ConfigSet + 'static>(
    v6: bool,
    lengths: &[usize],
) -> bool {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else { unreachable!() };
    let slot = usize::from(v6);
    let t2 = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let header = build_reply(1, reference, nonce, t2, t2 + 1);
    let valid = auth_extension_message(&header, CMAC_ID, CMAC_KEY, lengths);
    let tag_start = valid.len() - 16;

    let mut bad_first_value = valid.clone();
    bad_first_value[52] ^= 1;
    let mut bad_last_value = valid.clone();
    bad_last_value[tag_start - 5] ^= 1;
    let mut header_only_mac = valid.clone();
    header_only_mac[tag_start..].copy_from_slice(&cmac48(&header));
    let mut wrong_key_id = valid.clone();
    wrong_key_id[tag_start - 4..tag_start].copy_from_slice(&(CMAC_ID + 1).to_be_bytes());
    let mut truncated_mac = valid.clone();
    truncated_mac.pop();

    for packet in [&bad_first_value, &bad_last_value, &header_only_mac, &wrong_key_id, &truncated_mac] {
        let frame = client_upstream_frame(v6, packet);
        board.send(&frame, 12);
        assert!(board.run(10 * frame.len() as u64 + 800).is_empty());
        assert!(board.p.out(slot), "invalid extended MAC closed the poll, v6={v6}");
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }
    let frame = client_upstream_frame(v6, &valid);
    board.send(&frame, 12);
    assert!(board.run(10 * frame.len() as u64 + 800).is_empty());
    let accepted = !board.p.out(slot);
    if accepted {
        check_upstream_sample(&board.p, v6, reference);
    }
    accepted
}

#[test]
fn rfc8573_s3_upstream_authenticates_the_complete_extension_chain() {
    // Exercise all four final-block lengths, plus extension chains up to MTU.
    for lengths in [[16], [20], [24], [28]] {
        assert!(check_upstream_authenticates_the_complete_extension_chain::<CmacPeer>(false, &lengths));
        assert!(check_upstream_authenticates_the_complete_extension_chain::<Signed6>(true, &lengths));
    }
    assert!(check_upstream_authenticates_the_complete_extension_chain::<CmacPeer>(
        false, &mtu_auth_extension_lengths(false),
    ));
    assert!(check_upstream_authenticates_the_complete_extension_chain::<Signed6>(
        true, &mtu_auth_extension_lengths(true),
    ));
}

struct PerPeerCmac<const LATE: bool, const MODE: u8>;

impl<const LATE: bool, const MODE: u8> ConfigSet for PerPeerCmac<LATE, MODE> {
    const LOCAL_MAC: u64 = CliCfg::LOCAL_MAC;
    const LOCAL_IP4: u32 = CliCfg::LOCAL_IP4;
    const GATEWAY_IP4: u32 = CliCfg::GATEWAY_IP4;
    const NETMASK4: u32 = CliCfg::NETMASK4;
    const GATEWAY_IP6: u128 = CliCfg::GATEWAY_IP6;
    const LOCAL_GUA: u128 = CliCfg::LOCAL_GUA;
    const GUA_ENABLED: bool = CliCfg::GUA_ENABLED;
    const POLL_LOG2: u8 = 4;
    const PRECISION_LOG2: i8 = CliCfg::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = CliCfg::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = false;
    const RATE_SECRET: u64 = CliCfg::RATE_SECRET;
    const ENTROPY_SEED: u64 = CliCfg::ENTROPY_SEED;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, UP4 as u128, !LATE), (true, UP6, !LATE),
        (false, UP4 as u128, LATE), (true, UP6, LATE),
    ];
    const UPSTREAM_CMAC: [(u32, u128); 4] = {
        let v4 = if MODE == 1 { (0, 0) } else { (CMAC_ID, CMAC_KEY) };
        let v6 = if MODE == 2 { (0, 0) } else { (CMAC_ID, CMAC_KEY_LAST) };
        if LATE { [(0, 0), (0, 0), v4, v6] } else { [v4, v6, (0, 0), (0, 0)] }
    };
}

fn check_per_peer_cmac<const LATE: bool, const MODE: u8>() {
    type C<const L: bool, const M: u8> = PerPeerCmac<L, M>;
    let mut board = pins::<C<LATE, MODE>, WarpClock<1_000>>();
    let mut pending = VecDeque::new();
    let mut completed = [false; 2];
    let deadline = board.n + 600_000;
    while !completed.into_iter().all(|done| done) {
        let frame = pending.pop_front().unwrap_or_else(|| {
            board.next(deadline.saturating_sub(board.n)).unwrap_or_else(|| {
                panic!("mixed upstream poll: late={LATE}, mode={MODE}, completed={completed:?}")
            })
        });
        if answer_resolution(&mut board, &frame) {
            continue;
        }
        let Kind::Req(v6, nonce) = kind(&frame.bytes) else { panic!("unexpected frame") };
        let family = usize::from(v6);
        let slot = if LATE { 2 } else { 0 } + family;
        if completed[family] {
            continue;
        }
        let (id, key) = C::<LATE, MODE>::UPSTREAM_CMAC[slot];
        let offset = if v6 { 62 } else { 42 };
        let request = &frame.bytes[offset..frame.bytes.len() - 4];
        if id == 0 {
            assert_eq!(request.len(), 48);
        } else {
            assert_eq!(request.len(), 68);
            assert_eq!(&request[48..52], &id.to_be_bytes());
            assert_eq!(&request[52..], &cmac48_with_key(&request[..48], key));
        }
        let t = board.up_time(frame.sfd_tick, 0);
        let header = build_reply(1, u32::from_be_bytes(*b"GPS\0"), nonce, t, t + 1);
        let wrong_key = if v6 { CMAC_KEY } else { CMAC_KEY_LAST };
        let mut rejected = vec![signed_request(&header, CMAC_ID, wrong_key)];
        if id != 0 {
            rejected.push(header.clone());
            rejected.push(signed_request(&header, id + 1, key));
        }
        for packet in rejected {
            board.send(&client_upstream_frame(v6, &packet), 12);
            pending.extend(board.run(750));
            assert!(board.p.out(slot), "another association's credentials closed slot {slot}");
        }
        let accepted = if id == 0 { header } else { auth_extension_message(&header, id, key, &[20]) };
        board.send(&client_upstream_frame(v6, &accepted), 12);
        pending.extend(board.run(900));
        assert!(!board.p.out(slot), "correct response did not complete slot {slot}");
        completed[family] = true;
    }
}

#[test]
fn rfc8573_s3_upstream_keys_and_authentication_are_isolated_by_association() {
    check_per_peer_cmac::<false, 0>();
    check_per_peer_cmac::<false, 1>();
    check_per_peer_cmac::<true, 0>();
    check_per_peer_cmac::<true, 2>();
}

fn check_signed_upstream_xleave<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let offset = if v6 { 62 } else { 42 };
    let slot = usize::from(v6);
    let first = next_upstream_poll(&mut board, v6, 60_000);
    let request = &first.bytes[offset..offset + 68];
    assert_eq!(&request[24..40], &[0; 16]);
    assert_eq!(&request[52..], &cmac48(&request[..48]));
    let t2 = board.up_time(first.sfd_tick, 0);
    let t3 = t2 + 1;
    let reference = u32::from_be_bytes(*b"GPS\0");
    let header = build_reply(1, reference, be64(&request[40..48]), t2, t3);
    board.send(&client_upstream_frame(v6, &signed_request(&header, CMAC_ID, CMAC_KEY)), 12);
    assert!(board.run(1_500).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);

    let second = next_upstream_poll(&mut board, v6, 600_000);
    let request = &second.bytes[offset..offset + 68];
    assert_eq!(be64(&request[24..32]), t2);
    assert_ne!(be64(&request[32..40]), 0);
    assert_ne!(be64(&request[32..40]), be64(&request[40..48]));
    assert_eq!(&request[52..], &cmac48(&request[..48]), "CMAC covers the request cookie and token");
    let next_t2 = board.up_time(second.sfd_tick, 0);
    let header = build_reply(1, reference, be64(&request[32..40]), next_t2, t3);
    let valid = auth_extension_message(&header, CMAC_ID, CMAC_KEY, &[20]);
    let mut corrupt = valid.clone();
    corrupt[52] ^= 1;
    board.send(&client_upstream_frame(v6, &corrupt), 12);
    assert!(board.run(1_500).is_empty());
    assert!(board.p.out(slot), "altered extension closed the interleaved poll");
    board.send(&client_upstream_frame(v6, &valid), 12);
    assert!(board.run(1_500).is_empty());
    assert!(!board.p.out(slot), "valid interleaved reply did not complete the poll");

    let third = next_upstream_poll(&mut board, v6, 600_000);
    let request = &third.bytes[offset..offset + 68];
    assert_eq!(be64(&request[24..32]), next_t2, "the validated reply feeds the next exchange");
    assert_eq!(&request[52..], &cmac48(&request[..48]));
}

#[test]
fn rfc9769_s2_upstream_interleaved_cmac_covers_the_timestamps_and_extensions() {
    type Signed4X = CliCfg4<4, CMAC_KEY, CMAC_ID, false, false, { CliCfg::ENTROPY_SEED }, true>;
    check_signed_upstream_xleave::<Signed4X>(false);
    check_signed_upstream_xleave::<Signed6<false, true>>(true);
}

fn check_signed_upstream_checksum_complement<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    let mut extension = [0; 28];
    extension[..4].copy_from_slice(&[0x20, 0x05, 0, 28]);
    let slot = usize::from(v6);
    for header in [&good, &deny] {
        let mut before_mac = header.clone();
        before_mac.extend_from_slice(&extension);
        let tag = cmac_test_message(&before_mac, CMAC_KEY);
        before_mac.extend_from_slice(&CMAC_ID.to_be_bytes());
        before_mac.extend_from_slice(&tag);
        let mut after_mac = signed_request(header, CMAC_ID, CMAC_KEY);
        after_mac.extend_from_slice(&extension);
        for (position, packet) in [("before MAC", before_mac), ("after MAC", after_mac)] {
            board.send(&client_upstream_frame(v6, &packet), 12);
            assert!(board.run(850).is_empty());
            assert!(board.p.out(slot), "extension {position}, IPv6={v6}");
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
    }

    let valid = signed_request(&good, CMAC_ID, CMAC_KEY);
    board.send(&client_upstream_frame(v6, &valid), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc7821_s3_4_checksum_complement_cannot_complete_an_authenticated_poll() {
    check_signed_upstream_checksum_complement::<CmacPeer>(false);
    check_signed_upstream_checksum_complement::<Signed6>(true);
}

// Only a field header identifies a Checksum Complement. The same four
// octets in an opaque field's value must not affect the next boundary.
fn signed_field_chain(header: &[u8], id: u32, complement: Option<usize>) -> Vec<u8> {
    let mut packet = header.to_vec();
    for i in 0..3 {
        let mut field = [0u8; 28];
        if complement == Some(i) {
            field[..4].copy_from_slice(&[0x20, 0x05, 0, 28]);
        } else {
            field[..4].copy_from_slice(&[0xf9, 0x14, 0, 28]);
            field[4..8].copy_from_slice(&[0x20, 0x05, 0, 28]);
        }
        packet.extend_from_slice(&field);
    }
    let tag = cmac_test_message(&packet, CMAC_KEY);
    packet.extend_from_slice(&id.to_be_bytes());
    packet.extend_from_slice(&tag);
    packet
}

#[test]
fn rfc7821_s3_4_mixed_server_checks_each_signed_field_type() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const NONCE: u64 = 0x7821_0000_0000_0000;
    for v6 in [false, true] {
        let mut frames = Vec::new();
        for (i, position) in [Some(0), Some(1), Some(2), None].into_iter().enumerate() {
            let header = build_request(6, PREC, NONCE + i as u64);
            let packet = signed_field_chain(&header, 1, position);
            frames.push((rfc_request_from_port(v6, 43000 + i as u16, &packet), 12));
        }
        let mut replies = 0;
        let sent = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
            &frames,
            80_000,
            &[U::from(CMAC_KEY)],
            |frame, _, _, _| {
                let eth = body(frame, frame.len() - 4, "RFC 7821 signed chain");
                let off = if v6 { 62 } else { 42 };
                let response = &eth[off..];
                assert_eq!(&eth[off - 6..off - 4], &43003u16.to_be_bytes());
                assert_eq!(response.len(), 68);
                assert_eq!(be64(&response[24..32]), NONCE + 3);
                assert_eq!(&response[48..52], &1u32.to_be_bytes());
                assert_eq!(&response[52..], &cmac48(&response[..48]));
                replies += 1;
                (vec![], false)
            },
        );
        assert_eq!(sent.len(), frames.len());
        assert_eq!(replies, 1, "IPv6={v6}");
    }
}

fn check_signed_upstream_field_types<C: ConfigSet + 'static>(v6: bool) {
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let t = board.up_time(poll.sfd_tick, 0);
    let reference = u32::from_be_bytes(*b"GPS\0");
    let good = build_reply(1, reference, nonce, t, t + 1);
    let deny = build_reply(0, u32::from_be_bytes(*b"DENY"), nonce, 0, 0);
    let slot = usize::from(v6);
    for header in [&good, &deny] {
        for position in 0..3 {
            let packet = signed_field_chain(header, CMAC_ID, Some(position));
            board.send(&client_upstream_frame(v6, &packet), 12);
            assert!(board.run(1_500).is_empty());
            assert!(board.p.out(slot), "field {position}, IPv6={v6}");
            assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
        }
    }
    let valid = signed_field_chain(&good, CMAC_ID, None);
    board.send(&client_upstream_frame(v6, &valid), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, reference);
}

#[test]
fn rfc7821_s3_4_upstream_checks_each_signed_field_type() {
    check_signed_upstream_field_types::<CmacPeer>(false);
    check_signed_upstream_field_types::<Signed6>(true);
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
        for (index, &id) in ids.iter().rev().enumerate() {
            let nonce = 0x7710_0000_0000_0000 + frames.len() as u64;
            let port = 49000 + frames.len() as u16;
            let h = build_request(6, 0xec, nonce);
            let key = keys[id as usize - 1].raw();
            // The high ID bits must participate in validation even though
            // only ten bits participate in the hardware address.
            let alias_bits = std::iter::once(10).chain((11 + index..32).step_by(ids.len()));
            for bit in alias_bits {
                let alias = id + (1 << bit);
                let packet = signed_request(&h, alias, key);
                frames.push((rfc_request_from_port(v6, port, &packet), 120));
            }
            let wrong_key = signed_request(&h, id, key ^ 1);
            frames.push((rfc_request_from_port(v6, port, &wrong_key), 120));
            frames.push((
                rfc_request_from_port(v6, port, &signed_request(&h, id, key)),
                120,
            ));
            replies.push_back((v6, nonce, port, id, key));
        }
    }
    let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
        &frames,
        400_000,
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

#[test]
fn rfc8573_s3_every_provisioned_slot_signs_ipv4_and_ipv6_replies() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let keys: Vec<_> = (1..=1024u128)
        .map(|id| U::from(CMAC_KEY ^ id.rotate_left(71)))
        .collect();
    for v6 in [false, true] {
        for batch in 0..8u32 {
            let mut expected = VecDeque::new();
            let frames: Vec<_> = (0..128u32)
                .map(|offset| {
                    // Visit every address in a permuted order.
                    let id = 1 + ((128 * batch + offset) * 317) % 1024;
                    let nonce = 0x8573_0240_0000_0000 + u64::from(id);
                    let port = 49_152 + id as u16;
                    let key = keys[id as usize - 1].raw();
                    let header = build_request(6, 0xec, nonce);
                    expected.push_back((id, nonce, port, key));
                    (
                        rfc_request_from_port(v6, port, &signed_request(&header, id, key)),
                        120,
                    )
                })
                .collect();
            let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
                &frames,
                480_000,
                &keys,
                |frame, _, _, _| {
                    let (id, nonce, port, key) = expected.pop_front().expect("unexpected reply");
                    let packet = body(frame, frame.len() - 4, "full key table");
                    let off = if v6 { 62 } else { 42 };
                    let ntp = &packet[off..];
                    assert_eq!(ntp.len(), 68, "ID {id}, IPv6={v6}");
                    assert_eq!(&packet[off - 6..off - 4], &port.to_be_bytes());
                    assert_eq!(be64(&ntp[24..32]), nonce);
                    assert_eq!(&ntp[48..52], &id.to_be_bytes());
                    assert_eq!(
                        &ntp[52..],
                        &cmac48_with_key(&ntp[..48], key),
                        "ID {id}, IPv6={v6}"
                    );
                    (vec![], expected.is_empty())
                },
            );
            assert_eq!(seen.len(), frames.len());
            assert!(
                expected.is_empty(),
                "missing reply, batch {batch}, IPv6={v6}"
            );
        }
    }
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

#[test]
fn rfc768_s1_signed_ipv4_server_accepts_absent_and_encoded_zero_checksum() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const UDP: usize = 34;
    const NTP: usize = UDP + 8;
    const NONCE: u64 = 0x3210_fedc_a980_7654;
    const PORT: u16 = 39000;

    let signed = signed_request(&build_request(6, 0xec, NONCE), 1, CMAC_KEY);
    let mut invalid_tag = signed.clone();
    invalid_tag[67] ^= 1;
    let mut bad = rfc_request_from_port(false, PORT + 1, &invalid_tag);
    bad[UDP + 6..NTP].fill(0);
    let mut absent = rfc_request_from_port(false, PORT, &signed);
    absent[UDP + 6..NTP].fill(0);
    let mut encoded = rfc_request_from_port(false, 0, &signed);
    encoded[UDP + 6..NTP].fill(0);
    let port = !fold(sum16(giga_udp_pseudo(&encoded, UDP), &encoded[UDP..]));
    assert!(![0, 7, 13, 17, 19, 37, PORT, PORT + 1].contains(&port));
    encoded[UDP..UDP + 2].copy_from_slice(&port.to_be_bytes());
    giga_set_udp_checksum(&mut encoded);
    assert_eq!(&encoded[UDP + 6..NTP], &[0xff; 2]);

    let frames = [(bad, 120), (absent, 120), (encoded, 120)];
    let mut expected = VecDeque::from([PORT, port]);
    let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
        &frames,
        60_000,
        &[U::from(CMAC_KEY)],
        |frame, _, _, _| {
            let port = expected.pop_front().expect("unexpected signed IPv4 reply");
            let eth = body(frame, frame.len() - 4, "signed IPv4 reply");
            let p = &eth[NTP..];
            assert_eq!(p.len(), 68);
            assert_eq!(&eth[UDP + 2..UDP + 4], &port.to_be_bytes());
            assert_eq!(be64(&p[24..32]), NONCE);
            assert_eq!(&p[48..52], &1u32.to_be_bytes());
            assert_eq!(&p[52..], &cmac48(&p[..48]));
            (vec![], false)
        },
    );
    assert_eq!(seen.len(), frames.len());
    assert!(expected.is_empty());
}

#[test]
fn rfc8200_s8_1_signed_server_accepts_encoded_zero_and_drops_absent_checksum() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    const UDP: usize = 54;
    const NTP: usize = UDP + 8;
    const NONCE: u64 = 0x3210_fedc_a980_7654;

    let signed = signed_request(&build_request(6, 0xec, NONCE), 1, CMAC_KEY);
    let mut valid = rfc_request_from_port(true, 0, &signed);
    valid[UDP + 6..NTP].fill(0);
    // Balance the checksum with the source port, outside the signed NTP bytes.
    let port = !fold(sum16(giga_udp_pseudo(&valid, UDP), &valid[UDP..]));
    assert!(![0, 7, 13, 17, 19, 37].contains(&port));
    valid[UDP..UDP + 2].copy_from_slice(&port.to_be_bytes());
    assert_eq!(
        fold(sum16(giga_udp_pseudo(&valid, UDP), &valid[UDP..])),
        0xffff
    );
    giga_set_udp_checksum(&mut valid);
    assert_eq!(&valid[UDP + 6..NTP], &[0xff; 2]);

    // Give the rejected packets a distinct origin so even a RATE reply
    // incorrectly caused by one of them is distinguishable.
    let other = signed_request(&build_request(6, 0xec, NONCE + 1), 1, CMAC_KEY);
    let mut absent = rfc_request_from_port(true, port, &other);
    absent[UDP + 6..NTP].fill(0);
    let limit = Test::RATE_LIMIT_PER_S;
    let mut frames = vec![(absent, 120); usize::from(limit)];
    frames.extend((0..=limit).map(|_| (valid.clone(), 120)));
    let mut replies = 0;
    let seen = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
        &frames,
        160_000,
        &[U::from(CMAC_KEY)],
        |frame, _, _, _| {
            let eth = body(frame, frame.len() - 4, "signed IPv6 reply");
            let p = &eth[NTP..];
            assert_eq!(&eth[UDP + 2..UDP + 4], &port.to_be_bytes());
            assert_eq!(p.len(), 68);
            assert_eq!(be64(&p[24..32]), NONCE);
            assert_eq!(p[1], if replies == limit { 0 } else { 16 });
            assert_eq!(&p[52..], &cmac48(&p[..48]));
            replies += 1;
            (vec![], false)
        },
    );
    assert_eq!(seen.len(), frames.len());
    assert_eq!(replies, limit + 1);
}
