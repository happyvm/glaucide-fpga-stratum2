// SPDX-License-Identifier: Apache-2.0
// Two complete waves on the MII model. Signed and plain clients share
// IPv4 addresses. Change ports between waves and verify each previous SFD.
#[test]
fn xleave_separate_client_sets_at_minimum_mii_gap() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let n: usize = std::env::var("NTP_XLEAVE_CLIENTS")
        .map_or(32, |s| s.parse().expect("invalid NTP_XLEAVE_CLIENTS"));
    assert!((1..=1024).contains(&n));
    let keys: Vec<_> = (0..n).map(|id| U::<128>::new(CMAC_KEY ^ id as u128)).collect();
    let wave_len = 2 * n;
    const BASE: u64 = 0x4123_5324_5000_0000;
    const CLIENT: u64 = 0x1856_5364_1000_0000;
    let request = |i: usize, cookie: u64| {
        let id = i % n;
        let mut h = build_request(6, 0xec, BASE + i as u64);
        if cookie != 0 {
            h[24..32].copy_from_slice(&cookie.to_be_bytes());
            h[32..40].copy_from_slice(&(CLIENT + i as u64).to_be_bytes());
        }
        let src = u32::from_be_bytes([10, 77, 0, 0]) + id as u32;
        let port = if cookie == 0 { 32123 } else { 40123 } + i as u16;
        let p = if i < n { h } else { signed_request(&h, id as u32 + 1, keys[id].raw()) };
        (udp4_frame(MAC, UP4_MAC, src, IP4, port, 123, &p), 24)
    };
    let mut wave: Vec<_> = (0..wave_len).map(|i| request(i, 0)).collect();
    wave[0].1 += XLEAVE_RX_INIT_GAP;
    let mut next = Vec::new();
    let mut first = vec![0; wave_len];
    let mut count = 0;
    let mut max_err = 0.0f64;
    let mut hits = [0; 2];
    let mut first_wave_start = 0;
    let mut first_wave_end = 0;
    clocks_with_keys::<Rx40a, Tx40a, Mixed, DisciplinedClock>(
        &wave, wave_len as u64 * 6200 + 50000, &keys, |frame, sfd, _, _| {
            let eth = body(frame, frame.len() - 4, "xleave wave");
            let p = &eth[42..];
            let i = count % wave_len;
            let port = if count < wave_len { 32123 } else { 40123 } + i as u16;
            assert_eq!(u16::from_be_bytes([eth[36], eth[37]]), port);
            let id = i % n;
            assert_eq!(p.len(), if i < n { 48 } else { 68 });
            if i >= n {
                assert_eq!(&p[48..52], &(id as u32 + 1).to_be_bytes());
                assert_eq!(&p[52..68], &cmac48_with_key(&p[..48], keys[id].raw()));
            }
            if count < wave_len {
                assert_eq!(be64(&p[24..32]), BASE + i as u64);
                let cookie = be64(&p[32..40]);
                assert_ne!(cookie, 0);
                first[i] = sfd;
                next.push(request(i, cookie));
                if i == n { first_wave_start = sfd; }
                if i == wave_len - 1 { first_wave_end = sfd; }
            } else {
                assert_eq!(be64(&p[24..32]), CLIENT + i as u64, "fallback for client {i}");
                let err = diff_ns(be64(&p[40..48]), ntp_at(first[i])).abs();
                assert!(err <= 45.0, "client {i} SFD error {err} ns");
                max_err = max_err.max(err);
                hits[usize::from(i >= n)] += 1;
            }
            count += 1;
            (if count == wave_len { std::mem::take(&mut next) } else { vec![] },
             count == 2 * wave_len)
        },
    );
    assert_eq!(count, 2 * wave_len);
    assert_eq!(hits, [n, n]);
    println!("xleave plain={} signed={} replies={count} max_sfd_ns={max_err:.2} signed_span_ns={}",
             hits[0], hits[1], 5 * (first_wave_end - first_wave_start));
}

#[test]
fn xleave_authentication_and_family_are_part_of_the_identity() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let keys = [U::<128>::from(CMAC_KEY), U::from(CMAC_KEY_LAST)];
    // (family, key ID or zero, prior response selected by the request,
    //  may it be used?). One key shared by v4 and v6 exercises both ways.
    let steps: [(bool, u32, Option<usize>, bool); 10] = [
        (false, 1, None, false),
        (true, 1, Some(0), false),
        (false, 0, Some(0), false),
        (false, 2, Some(0), false),
        (false, 1, Some(0), true),
        (true, 1, Some(1), true),
        (false, 1, Some(0), false),
        (false, 1, Some(2), false),
        (false, 0, Some(2), true),
        (false, 2, Some(3), true),
    ];
    const BASE: u64 = 0x1122_3344_5500_0000;
    const RX: u64 = 0x1234_5678_0000_0000;
    let request = |i: usize, seen: &[(u64, u64)]| {
        let (v6, id, prior, _) = steps[i];
        let mut h = build_request(6, 0xec, BASE + i as u64);
        if let Some(j) = prior {
            let (cookie, _): (u64, u64) = seen[j];
            h[24..32].copy_from_slice(&cookie.to_be_bytes());
            h[32..40].copy_from_slice(&(RX + i as u64).to_be_bytes());
        }
        let p = if id == 0 { h } else { signed_request(&h, id, keys[id as usize - 1].raw()) };
        (cmac_request_frame(v6, &p), 24)
    };
    let mut seen: Vec<(u64, u64)> = Vec::new();
    clocks_with_keys::<Rx40a, Tx40a, Mixed, DisciplinedClock>(
        &[after_xleave_cache_init(request(0, &[]))], 110_000, &keys, |frame, sfd, _, _| {
            let i = seen.len();
            let (v6, id, prior, hit) = steps[i];
            let eth = body(frame, frame.len() - 4, "xleave identity");
            let off = if v6 { 62 } else { 42 };
            let h = &eth[off..];
            assert_eq!(h.len(), if id == 0 { 48 } else { 68 });
            if id != 0 {
                assert_eq!(&h[48..52], &id.to_be_bytes());
                assert_eq!(&h[52..], &cmac48_with_key(&h[..48], keys[id as usize - 1].raw()));
            }
            assert_eq!(be64(&h[24..32]), if hit { RX } else { BASE } + i as u64, "step {i}");
            if hit {
                let err = diff_ns(be64(&h[40..48]), ntp_at(seen[prior.unwrap()].1));
                assert!(err.abs() <= 45.0);
            }
            seen.push((be64(&h[32..40]), sfd));
            if seen.len() == steps.len() {
                (vec![], true)
            } else {
                (vec![request(i + 1, &seen)], false)
            }
        },
    );
    assert_eq!(seen.len(), steps.len());
}

#[test]
fn xleave_rejects_ambiguous_stamps_and_v3_then_recovers() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const BASE: u64 = 0x1122_3344_5500_0000;
    const CLIENT: u64 = 0x1234_5678_0000_0000;
    for v6 in [false, true] {
        for signed in [false, true] {
            // Each pair starts with a new basic exchange. V3 cannot use a
            // cached timestamp. Neither a zero receive stamp nor an echo of
            // the transmit field unambiguously requests interleaved mode.
            let request = |i: usize, cookie: u64| {
                let nonce = BASE + i as u64;
                let mut h = build_request(6, 0xec, nonce);
                if i == 1 { h[0] = 0x1b; }
                let client_rx = match i {
                    1 | 7 | 8 => CLIENT + i as u64,
                    5 => nonce,
                    _ => 0,
                };
                h[24..32].copy_from_slice(&cookie.to_be_bytes());
                h[32..40].copy_from_slice(&client_rx.to_be_bytes());
                let p = if signed { signed_request(&h, 1, CMAC_KEY) } else { h };
                (cmac_request_frame(v6, &p), 24)
            };
            let mut replies = Vec::new();
            clocks_with_keys::<Rx40b, Tx40b, Mixed, DisciplinedClock>(
                &[request(0, 0)], 65_000, &[U::from(CMAC_KEY)], |frame, sfd, _, _| {
                    let i = replies.len();
                    let eth = body(frame, frame.len() - 4, "xleave fallback");
                    let p = &eth[if v6 { 62 } else { 42 }..];
                    assert_eq!(p.len(), if signed { 68 } else { 48 });
                    assert_eq!(p[0] & 0x3f, if i == 1 { 0x1c } else { 0x24 });
                    if signed {
                        assert_eq!(&p[48..52], &1u32.to_be_bytes());
                        assert_eq!(&p[52..], &cmac48(&p[..48]));
                    }
                    let t2 = be64(&p[32..40]);
                    let t3 = be64(&p[40..48]);
                    assert_ne!(t2, t3);
                    replies.push((t2, sfd));
                    if i == 7 {
                        assert_eq!(be64(&p[24..32]), CLIENT + 7);
                        assert!(diff_ns(t3, ntp_at(replies[6].1)).abs() <= 45.0);
                    } else {
                        assert_eq!(be64(&p[24..32]), BASE + i as u64, "reply {i}");
                        assert!(t3 > t2);
                    }
                    let cookie = match i {
                        0 | 2 | 4 | 6 => t2,
                        7 => replies[6].0, // replay the already consumed cookie
                        8 => return (vec![], true),
                        _ => 0,
                    };
                    (vec![request(i + 1, cookie)], false)
                },
            );
            assert_eq!(replies.len(), 9);
        }
    }
}
