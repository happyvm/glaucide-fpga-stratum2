// SPDX-License-Identifier: Apache-2.0
// RFC 9109 §4. Exercise changing source ports across both IP families and
// signing profiles through the UDP and MII paths, including RATE responses.
// Both provisioned keys and plain requests from one address share its quota.
#[test]
fn rfc9109_s4_mixed_wire_replies_preserve_entropy_ports_even_when_rate_limited() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    const BASE: u64 = 0x8012_0410_2003_0405;
    let quota = usize::from(Mixed::RATE_LIMIT_PER_S);
    assert!(quota >= 2);
    let ports = [0xffff, 0xc000, 0xd005, 123, 0xfffe, 0xc001];
    let keys = [CMAC_KEY, CMAC_KEY_LAST];
    let mut requests = Vec::new();
    for i in 0..quota + 3 {
        for v6 in [i % 2 != 0, i % 2 == 0] {
            let port = ports[(i + 2 * usize::from(v6)) % ports.len()];
            let key = match (i + usize::from(v6)) % 3 {
                0 => None,
                mode => Some((mode as u32, keys[mode - 1])),
            };
            let nonce = BASE + requests.len() as u64;
            let header = build_request(6, 0xec, nonce);
            let packet = if let Some((id, secret)) = key {
                signed_request(&header, id, secret)
            } else {
                header
            };
            let frame = rfc_request_from_port(v6, port, &packet);
            requests.push(((frame, 260), (v6, port as u16, key, i >= quota)));
        }
    }

    let frames: Vec<_> = requests.iter().map(|(frame, _)| frame.clone()).collect();
    let mut seen = vec![false; requests.len()];
    let outcomes = clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
        &frames,
        150_000,
        &keys.map(U::from),
        |wire, _, _, _| {
            let Kind::Reply(v6, stratum, _, code) = kind(wire) else {
                panic!("unexpected transmitted packet");
            };
            let payload_start = if v6 { 62 } else { 42 };
            let ethernet = body(wire, wire.len() - 4, "dynamic UDP destination");
            let payload = &ethernet[payload_start..];
            let index = be64(&payload[24..32]).checked_sub(BASE).unwrap() as usize;
            let (_, (family, client_port, key, rate)) = requests[index];
            assert!(!std::mem::replace(&mut seen[index], true));
            assert_eq!(v6, family);
            assert_eq!(
                &ethernet[payload_start - 8..payload_start - 6],
                &123u16.to_be_bytes()
            );
            assert_eq!(
                &ethernet[payload_start - 6..payload_start - 4],
                &client_port.to_be_bytes()
            );
            assert_eq!(stratum, if rate { 0 } else { 16 });
            assert_eq!(
                code,
                if rate {
                    u32::from_be_bytes(*b"RATE")
                } else {
                    0
                }
            );
            assert_eq!(payload.len(), if key.is_some() { 68 } else { 48 });
            if let Some((id, secret)) = key {
                assert_eq!(&payload[48..52], &id.to_be_bytes());
                assert_eq!(&payload[52..], &cmac48_with_key(&payload[..48], secret));
            }
            (vec![], false)
        },
    );
    assert_eq!(outcomes.len(), frames.len());
    assert!(seen.into_iter().all(|received| received));
}

fn check_unsupported_upstream_modes<C: ConfigSet + 'static>(v6: bool, modes: &[u8]) {
    const REF: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<C, WarpClock<1_000>>();
    let poll = next_upstream_poll(&mut board, v6, 60_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!()
    };
    let stamp = board.up_time(poll.sfd_tick, 0);
    let slot = usize::from(v6);
    let header = build_reply(1, REF, nonce, stamp, stamp + 1);
    for mode in modes {
        for version in [3u8, 4] {
            let mut other = header.clone();
            other[0] = (version << 3) | mode;
            let signed = signed_request(&other, CMAC_ID, CMAC_KEY);
            for packet in [&other, &signed] {
                board.send(&client_upstream_frame(v6, packet), 12);
                assert!(board.run(850).is_empty(), "mode {mode} generated traffic");
                assert!(board.p.out(slot), "mode {mode} closed the poll");
                assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
            }
        }
    }
    let signed = signed_request(&header, CMAC_ID, CMAC_KEY);
    board.send(&client_upstream_frame(v6, &signed), 12);
    assert!(board.run(2_000).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF);
}

// The firmware has no broadcast associations. Even a known unicast
// source carrying a valid tag in a mode-5 header cannot alter its clock.
#[test]
fn rfc8633_s5_5_broadcast_mode_cannot_act_as_a_unicast_reply() {
    check_unsupported_upstream_modes::<CmacPeer>(false, &[5]);
    check_unsupported_upstream_modes::<Signed6>(true, &[5]);
}

#[test]
fn rfc8633_s5_6_symmetric_modes_cannot_mobilize_an_association() {
    check_unsupported_upstream_modes::<CmacPeer>(false, &[1, 2]);
    check_unsupported_upstream_modes::<Signed6>(true, &[1, 2]);
}
