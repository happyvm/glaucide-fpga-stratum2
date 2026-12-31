// SPDX-License-Identifier: Apache-2.0
// The full MII pin bench runs this sequence on both native 32-bit cores.

fn next_upstream_poll<F: Future<Output = ()>>(
    board: &mut Pins<F>,
    v6: bool,
    budget: u64,
) -> TxFrame {
    let stop = board.n + budget;
    while board.n < stop {
        let frame = board.next(stop - board.n).expect("upstream poll timed out");
        if matches!(kind(&frame.bytes), Kind::Req(family, _) if family == v6) {
            return frame;
        }
        assert!(answer_resolution(board, &frame), "unexpected TX frame");
    }
    panic!("neighbor resolution did not lead to an NTP poll");
}

fn client_upstream_frame(v6: bool, payload: &[u8]) -> Vec<u8> {
    if v6 {
        udp6_frame(MAC, UP6_MAC, UP6, LL, 123, 123, payload)
    } else {
        udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, 123, payload)
    }
}

fn queue_upstream_kod<F: Future<Output = ()>>(
    board: &mut Pins<F>,
    request: &TxFrame,
    code: [u8; 4],
) {
    let Kind::Req(v6, nonce) = kind(&request.bytes) else {
        panic!("expected an NTP client request");
    };
    let mut payload = build_reply(0, u32::from_be_bytes(code), nonce, nonce, nonce);
    payload[0] |= 0xc0;
    board.send(&client_upstream_frame(v6, &payload), 12);
}

#[test]
fn upstream_poll_recovers_after_late_reply_and_authentic_rate_on_wire() {
    const ACCELERATION: u64 = 100_000;
    const UPSTREAM_REFID: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<CliCfg4, WarpClock<ACCELERATION>>();
    let expired = next_upstream_poll(&mut board, false, 10_000);
    let current = next_upstream_poll(&mut board, false, 5_000);
    assert!(board.p.out(0));
    assert_eq!(board.p.t40.get().raw(), 0);

    // The first request has expired. Its late sample and DENY must leave
    // the second request outstanding and the slow-domain filter untouched.
    answer_request(&mut board, &expired, 2, 0x4f4c_4421, None, 0, 0, 12);
    queue_upstream_kod(&mut board, &expired, *b"DENY");
    assert!(board.run(550).is_empty());
    assert!(board.p.out(0), "late replies closed the live poll");
    assert_eq!(board.p.t40.get().raw(), 0);

    queue_upstream_kod(&mut board, &current, *b"RATE");
    assert!(board.run(350).is_empty());
    assert!(!board.p.out(0), "authentic RATE did not close the poll");
    assert_eq!(board.p.t40.get().raw(), 0);

    // At 100 000x, one pipeline cycle costs 1 ms on the simulated clock.
    // Check the poll decision against this client's T1 (SFD if confirmed)
    // before waiting for the new request to traverse the TX pipeline.
    let t1 = board.p.m_t1.read(0usize).raw() as u64;
    let stop = board.n + 160_000;
    while board.p.m_fl.read(0usize).raw() & 2 == 0 {
        assert!(board.n < stop, "RATE never released the slot");
        assert!(board.cycle().is_none(), "transmission before the next poll");
    }
    let decision = board.up_time(board.n * 2, 0);
    let expected = 1u64 << (POLL + 1 + 32);
    let elapsed = decision - t1;
    assert!(
        elapsed.abs_diff(expected) <= 1u64 << 27,
        "incorrect RATE decision after {:.6} s",
        elapsed as f64 / (1u64 << 32) as f64
    );
    let resumed = next_upstream_poll(&mut board, false, 1_000);
    let on_wire = board.up_time(resumed.sfd_tick, 0) - board.up_time(current.sfd_tick, 0);
    assert!(
        on_wire >= expected - (1u64 << 26),
        "RATE shortened on the wire"
    );
    eprintln!(
        "RATE decision {:.6} s, SFD to SFD {:.6} s",
        elapsed as f64 / (1u64 << 32) as f64,
        on_wire as f64 / (1u64 << 32) as f64
    );

    // Replaying the RATE nonce during the new poll cannot block a fresh
    // response from the same upstream.
    queue_upstream_kod(&mut board, &current, *b"RATE");
    assert!(board.run(300).is_empty());
    assert!(board.p.out(0));
    answer_request(&mut board, &resumed, 2, UPSTREAM_REFID, None, 0, 0, 12);
    assert!(board.run(1_500).is_empty());
    assert!(!board.p.out(0));
    assert_eq!(board.p.str0.get().raw(), 2);
    assert_eq!(board.p.rid0.get().raw(), u128::from(UPSTREAM_REFID));
    let recorded_t4 = board.p.t40.get().raw() as u64;
    assert!(recorded_t4 > board.up_time(resumed.sfd_tick, 0));
}

fn check_upstream_sample(probes: &Probes, v6: bool, ref_id: u32) {
    let (observed, t4) = if v6 {
        (probes.rid1.get().raw(), probes.t41.get().raw())
    } else {
        (probes.rid0.get().raw(), probes.t40.get().raw())
    };
    assert_eq!(observed, u128::from(ref_id));
    assert_ne!(t4, 0, "sample did not reach selection");
}

fn exercise_v3_extension<C: ConfigSet + 'static>(v6: bool) {
    const REF_ID: u32 = 0x4558_5421;
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let poll = next_upstream_poll(&mut board, v6, 15_000);
    let Kind::Req(_, nonce) = kind(&poll.bytes) else {
        unreachable!();
    };
    let stamp = board.up_time(poll.sfd_tick, 0);
    let mut payload = build_reply(2, REF_ID, nonce, stamp, stamp);
    payload[0] = 0x9c; // LI=2, VN=3, mode=4
    // A final extension without a MAC occupies at least 28 bytes.
    payload.extend_from_slice(&[0xf9, 0x34, 0, 28]);
    payload.resize(76, 0);
    let slot = usize::from(v6);
    let truncated = client_upstream_frame(v6, &payload[..47]);
    let mut corrupt = client_upstream_frame(v6, &payload);
    *corrupt.last_mut().unwrap() ^= 1;
    board.send(&truncated, 12);
    board.send(&corrupt, 12); // MII bench adds a valid Ethernet FCS.
    assert!(board.run(650).is_empty());
    assert!(
        board.p.out(slot),
        "a rejected UDP/NTP payload closed the poll"
    );
    assert_eq!(board.p.t40.get().raw(), 0);
    assert_eq!(board.p.t41.get().raw(), 0);

    board.send(&client_upstream_frame(v6, &payload), 12);
    assert!(board.run(1_500).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF_ID);
}

#[test]
fn v3_upstream_with_extension_requires_the_entire_udp_checksum() {
    exercise_v3_extension::<CliCfg4>(false);
    exercise_v3_extension::<CliCfg6>(true);
}

fn exercise_ignored_kisses<C: ConfigSet + 'static>(v6: bool) {
    const REF_ID: u32 = 0x4750_5300;
    let mut board = pins::<C, WarpClock<A_PINS>>();
    let slot = usize::from(v6);
    let request = next_upstream_poll(&mut board, v6, 15_000);
    // Let this poll expire normally, with INIT as its only response.
    queue_upstream_kod(&mut board, &request, *b"INIT");
    assert!(board.run(8_000).is_empty());
    assert!(board.p.out(slot), "INIT consumed the first poll");
    assert_eq!(board.p.t40.get().raw(), 0);
    assert_eq!(board.p.t41.get().raw(), 0);
    let retry = next_upstream_poll(&mut board, v6, 25_000);
    let elapsed = board.up_time(retry.sfd_tick, 0) - board.up_time(request.sfd_tick, 0);
    // Initial resolution must not eat into the first 2 s interval.
    assert!(
        elapsed >= (2u64 << 32) - (1u64 << 26) && elapsed <= (2u64 << 32) + (1u64 << 27),
        "first retry spacing {:.3} s",
        elapsed as f64 / (1u64 << 32) as f64
    );
    // A real time response can still complete this same poll.
    for code in [*b"STEP", *b"ZZZZ"] {
        queue_upstream_kod(&mut board, &retry, code);
        assert!(board.run(600).is_empty());
        assert!(board.p.out(slot), "{code:?} consumed the retry");
        assert_eq!(board.p.t40.get().raw() | board.p.t41.get().raw(), 0);
    }
    answer_request(&mut board, &retry, 2, REF_ID, None, 0, 0, 12);
    assert!(board.run(1_500).is_empty());
    assert!(!board.p.out(slot));
    check_upstream_sample(&board.p, v6, REF_ID);
    let third = next_upstream_poll(&mut board, v6, 25_000);
    let elapsed = board.up_time(third.sfd_tick, 0) - board.up_time(retry.sfd_tick, 0);
    assert!(
        elapsed.abs_diff(2u64 << 32) <= 1u64 << 27,
        "ignored KoD changed iburst"
    );
}

#[test]
fn ignored_kisses_keep_the_poll_open_and_preserve_iburst_on_the_wire() {
    exercise_ignored_kisses::<CliCfg4>(false);
    exercise_ignored_kisses::<CliCfg6>(true);
}
