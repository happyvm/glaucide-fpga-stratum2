// SPDX-License-Identifier: Apache-2.0
// Included only in the temporary copy of rtl/tests/ntp_client.rs.
fn e2_matrix<C: ConfigSet>(mode: &str, cases: &mut Vec<String>) {
    let v6 = mode.ends_with('6');
    let xl = C::UPSTREAM_XLEAVE;
    assert_eq!(C::UPSTREAM_CMAC[0].0 != 0, mode.starts_with("signed"));
    let rows: Vec<_> = include_str!("leap.csv")
        .lines()
        .skip(1)
        .map(|r| r.split(',').collect::<Vec<_>>())
        .filter(|r| r[0] == mode)
        .collect();
    assert_eq!(rows.len(), 2);
    assert_eq!(&rows[0][4..7], &rows[1][4..7]);
    assert_eq!(&rows[0][8..], ["1", "2", "1", "0"]);
    assert_eq!(&rows[1][8..], ["3", "16", "0", "0"]);
    let t2 = u64::from_str_radix(rows[0][4], 16).unwrap();
    let t3 = u64::from_str_radix(rows[0][5], 16).unwrap();
    let start = t2 - SEC / 1000;
    for (scenario, li, stratum, rx, tx, token, outcome) in [
        ("alarm", 3, 16, t2, t3, false, "miss"),
        ("alarm_adjusted", 3, 16, t2 + 1, t3 + 1, false, "miss"),
        ("li_only", 3, 2, t2, t3, false, "miss"),
        ("stratum_only", 0, 16, t2, t3, false, "miss"),
        ("sync", 0, 2, t2, t3, false, "ignore"),
        (
            "sync_t2_plus_one",
            0,
            2,
            t2 + 1,
            t3,
            false,
            if xl { "sample" } else { "ignore" },
        ),
        ("sync_t3_plus_one", 0, 2, t2, t3 + 1, false, "sample"),
        ("sync_both_plus_one", 0, 2, t2 + 1, t3 + 1, false, "sample"),
        ("xleave_same", 0, 2, t2, t3, true, "ignore"),
        ("xleave_new_t2", 0, 2, t2 + 2 * SEC, t3, true, "sample"),
    ] {
        if token && !xl {
            continue;
        }
        let mut b = bench_config::<true, C>();
        b.poll.set(U::from(4u8));
        b.rnd.set(U::from(0x1357_9bdf_8246_aaceu64));
        b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
        let q = x_kod_request::<C>(&mut b, 1, start);
        b.confirm(q.t1(), start);
        let mut first = rfc_time_reply(&q, start);
        first.pay = reply_bytes(1, 4, 4, 2, 0xE9, q.t1(), t2, t3);
        x_kod_feed::<C>(&mut b, first.clone(), false);
        assert_eq!(b.samples_got.len(), 1);
        assert!(b.misses.is_empty());
        check_good(&b.samples_got[0].0, &with_t1(&q, start), &first, 0);

        let now = start + 2 * SEC;
        let q2 = x_kod_request::<C>(&mut b, 2, now);
        assert_ne!(q.t1(), q2.t1());
        if xl {
            assert_eq!(q2.bytes[24..32], t2.to_be_bytes());
            assert_ne!(q2.bytes[32..40], [0; 8]);
        }
        b.confirm(q2.t1(), now);
        let org = if token {
            u64::from_be_bytes(q2.bytes[32..40].try_into().unwrap())
        } else {
            q2.t1()
        };
        let mut repeat = rfc_time_reply(&q2, now);
        repeat.pay = reply_bytes(li, 4, 4, stratum, 0xE9, org, rx, tx);
        x_kod_feed::<C>(&mut b, repeat.clone(), false);
        let status = (b.samples_got.len(), b.misses.len());
        let observed = match status {
            (1, 1) => "miss",
            (1, 0) => "ignore",
            (2, 0) => "sample",
            _ => panic!("unexpected status {status:?}"),
        };
        assert_eq!(observed, outcome, "{mode} xl={xl} {scenario}");
        if observed == "sample" {
            let current = &b.samples_got[1].0;
            let t4 = if token { first.rx_ts } else { repeat.rx_ts };
            assert_eq!(current.t4.raw(), t4 as u128);
            if token {
                assert_eq!(current.offset, b.samples_got[0].0.offset);
                assert_eq!(current.delay, b.samples_got[0].0.delay);
            }
        }

        // A fresh answer to the same poll can be used only after an ignored reply.
        let fresh = rfc_time_reply(&q2, now);
        x_kod_feed::<C>(&mut b, fresh.clone(), false);
        if observed == "ignore" {
            assert_eq!(b.samples_got.len(), 2);
            check_good(&b.samples_got[1].0, &with_t1(&q2, now), &fresh, 0);
        } else {
            assert_eq!(b.samples_got.len(), status.0);
        }
        assert_eq!(b.misses.len(), status.1);

        // A new poll always recovers with a fresh basic answer.
        let next = now + 2 * SEC;
        let q3 = x_kod_request::<C>(&mut b, 3, next);
        b.confirm(q3.t1(), next);
        let later = rfc_time_reply(&q3, next);
        let count = b.samples_got.len();
        x_kod_feed::<C>(&mut b, later.clone(), false);
        assert_eq!(b.samples_got.len(), count + 1);
        assert_eq!(b.misses.len(), status.1);
        assert!(b.withdrawals.is_empty());
        check_good(&b.samples_got[count].0, &with_t1(&q3, next), &later, 0);
        cases.push(format!(
            "{mode},{xl},{scenario},{observed},{},{}",
            count == status.0 + 1,
            b.samples_got.len() - count
        ));
    }
}

#[test]
fn r02_e2_repeated_second_client() {
    let mut cases = vec!["mode,xleave,scenario,second,fresh_same_poll,new_poll_samples".into()];
    for mode in ["plain4", "plain6"] {
        e2_matrix::<Board>(mode, &mut cases);
        e2_matrix::<InterleavedPeer>(mode, &mut cases);
    }
    for mode in ["signed4", "signed6"] {
        e2_matrix::<SignedKodPeer<false>>(mode, &mut cases);
        e2_matrix::<SignedKodPeer<true>>(mode, &mut cases);
    }
    assert_eq!(cases.len(), 73);
    std::fs::write("repeat.csv", cases.join("\n") + "\n").unwrap();
}
