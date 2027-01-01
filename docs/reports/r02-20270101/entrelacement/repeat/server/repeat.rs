// SPDX-License-Identifier: Apache-2.0
// Included only in a private copy of ntp_server_native32.rs.
#[test]
fn r02_e2_two_ways_then_repeated_date() {
    let mut cases = String::from("family,era,mode,target,field,classic_after,interleaved_next\n");
    for (v6, peer) in CLOCK_PEERS {
        for wrap in [false, true] {
            let a = if wrap {
                u64::MAX - SECOND / 2
            } else {
                23 * SECOND
            };
            let b = a.wrapping_add(SECOND);
            let fresh = b + SECOND;
            for (target, key) in [("older", a), ("newer", b)] {
                for (mode, step, alarm) in [
                    ("same", false, false),
                    ("step", true, false),
                    ("alarm", true, true),
                ] {
                    for field in ["T2", "T3"] {
                        with_xleave_completion_cookie(
                            LAT,
                            v6,
                            |cookie| cookie,
                            |poll, sync| {
                                // Two distinct pairs are available in the same set.
                                poll(peer, a, 0, false, Some(a + 31));
                                poll(peer, b, 0, false, Some(b + 37));
                                if alarm {
                                    sync.set(Bit::Zero);
                                }
                                // Exercise the non-monotone branch at the server interface.
                                // The fixed predictor gives the desired T3 on a basic reply.
                                let current = if field == "T2" { key } else { key - LAT };
                                let (t2, t3, flags) =
                                    poll(peer, current, key, step, Some(current + 43));
                                assert_eq!((t2, t3, flags & 12), (current, current + LAT, 4));
                                assert_eq!(if field == "T2" { t2 } else { t3 }, key);
                                sync.set(Bit::One);
                                let (_, tx, flags) = poll(peer, fresh, key, step, Some(fresh + 47));
                                assert_eq!((tx, flags & 12), (fresh + LAT, 4));
                                let (_, tx, flags) = poll(peer, fresh + SECOND, fresh, step, None);
                                assert_eq!((tx, flags & 12), (fresh + 47, 8));
                            },
                        );
                        let family = if v6 { 6 } else { 4 };
                        let era = if wrap { "wrap" } else { "steady" };
                        cases.push_str(&format!("{family},{era},{mode},{target},{field},1,1\n"));
                    }
                }
                // Independent positive controls for each way, before invalidation.
                with_xleave_completion_cookie(
                    LAT,
                    v6,
                    |cookie| cookie,
                    |poll, _| {
                        poll(peer, a, 0, false, Some(a + 31));
                        poll(peer, b, 0, false, Some(b + 37));
                        let (_, tx, flags) = poll(peer, fresh, key, false, None);
                        assert_eq!(
                            (tx, flags & 12),
                            (if key == a { a + 31 } else { b + 37 }, 8)
                        );
                    },
                );
            }
        }
    }
    assert_eq!(cases.lines().count(), 49);
    std::fs::write("two_ways.csv", cases).unwrap();
}
