// SPDX-License-Identifier: Apache-2.0
// The full MII pin bench runs this sequence on both native 32-bit cores.

fn next_upstream_poll<F: Future<Output = ()>>(board: &mut Pins<F>, budget: u64) -> TxFrame {
    let stop = board.n + budget;
    while board.n < stop {
        let frame = board.next(stop - board.n).expect("upstream poll timed out");
        if matches!(kind(&frame.bytes), Kind::Req(false, _)) {
            return frame;
        }
        assert!(answer_resolution(board, &frame), "unexpected TX frame");
    }
    panic!("neighbor resolution did not lead to an NTP poll");
}

fn queue_upstream_kod<F: Future<Output = ()>>(
    board: &mut Pins<F>,
    request: &TxFrame,
    code: [u8; 4],
) {
    let Kind::Req(false, nonce) = kind(&request.bytes) else {
        panic!("expected an IPv4 client request");
    };
    let mut payload = build_reply(0, u32::from_be_bytes(code), nonce, nonce, nonce);
    payload[0] |= 0xc0;
    board.send(&udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, 123, &payload), 12);
}

#[test]
fn upstream_poll_recovers_after_late_reply_and_authentic_rate_on_wire() {
    const ACCELERATION: u64 = 100_000;
    const UPSTREAM_REFID: u32 = u32::from_be_bytes(*b"GPS\0");
    let mut board = pins::<CliCfg4, WarpClock<ACCELERATION>>();
    let expired = next_upstream_poll(&mut board, 10_000);
    let current = next_upstream_poll(&mut board, 5_000);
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

    let resumed = next_upstream_poll(&mut board, 160_000);
    let elapsed = board.up_time(resumed.sfd_tick, 0) - board.up_time(current.sfd_tick, 0);
    let expected = 1u64 << (POLL + 1 + 32);
    assert!(
        elapsed.abs_diff(expected) <= 1u64 << 27,
        "incorrect RATE interval"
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
