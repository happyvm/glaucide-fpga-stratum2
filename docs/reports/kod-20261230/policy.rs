// SPDX-License-Identifier: Apache-2.0
// Observe the policy without making the present outcomes golden assertions.
#[test]
fn observe_kod_policy() {
    fn observe<C: ConfigSet>(mode: &str, peer: u128, v6: bool) {
        let version = if v6 { 6 } else { 4 };
        for code in [
            b"XENY", b"INIT", b"STEP", b"ZZZZ", b"RATE", b"DENY", b"RSTR",
        ] {
            let mut b = bench_config::<true, C>();
            b.slot(0, peer, v6, true);
            b.poll.set(U::from(4u8));
            b.rnd.set(U::from(0x1357_9bdfu64));
            let q = x_kod_request::<C>(&mut b, 1, T0);
            b.confirm(q.t1(), T0);
            let mut kiss = kod_reply(&q, peer, code);
            kiss.rx_ts = T0 + SEC / 1000;
            kiss.pay[32..48].fill(0);
            x_kod_feed::<C>(&mut b, kiss, false);
            let immediate = b.misses.len();
            assert!(b.samples_got.is_empty());
            x_kod_feed::<C>(&mut b, rfc_time_reply(&q, T0), false);
            let code = std::str::from_utf8(code).unwrap();
            println!(
                "OBS {version},{mode},{code},1,{immediate},{},{},",
                b.samples_got.len(),
                b.withdrawals.len()
            );
        }
        // Two independent pending polls to the same IP and remote port.
        for limited in 0..2 {
            let mut b = bench_config::<true, C>();
            b.poll.set(U::from(4u8));
            for slot in 0..2 {
                b.slot(slot, peer, v6, true);
            }
            b.wait_reqs(2);
            let polls = b.reqs.clone();
            assert_ne!(polls[0].sport, polls[1].sport);
            for q in &polls {
                b.confirm(q.t1(), q.t1());
            }
            feed_kod_slot::<C>(
                &mut b,
                limited,
                kod_reply(&polls[limited], peer, b"RATE"),
                false,
            );
            let immediate = b.misses.len();
            let other = 1 - limited;
            let q = &polls[other];
            feed_kod_slot::<C>(&mut b, other, rfc_time_reply(q, q.t1()), false);
            let samples = b.samples_got.len();
            b.advance(2 * SEC, 32, 300);
            let retries = b.reqs.len() - 2;
            println!(
                "OBS {version},{mode},RATE{limited},2,{immediate},{samples},{},{retries}",
                b.withdrawals.len()
            );
        }
    }
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        observe::<BoardFrance>("plain", peer, v6);
        observe::<SignedKodPeer<false, true>>("signed", peer, v6);
    }
}
