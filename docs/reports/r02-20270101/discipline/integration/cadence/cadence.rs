// SPDX-License-Identifier: Apache-2.0
// Included only in a private copy of rtl/tests/ntp_client.rs.
mod cadence {
    use super::*;
    use ntp_fpga::client_sync::ClientSync;
    use std::{
        collections::{BTreeMap, BTreeSet},
        fmt::Write,
    };
    use txhdl::comp::tie;

    const NS: i64 = 1_000_000_000;
    const GRID: i64 = NS / 64;
    const NET: i64 = 20;
    const SYNC: i64 = 40;
    const START: i64 = 3_970_000_000;
    fn now(t: i64, phase: i64, epoch: u16) -> u128 {
        let v = (((START + phase) as u128) << 64) + (((t as u128) << 64) / NS as u128);
        (v & !0xffff) | epoch as u128
    }

    #[derive(Debug, Copy, Clone, PartialEq)]
    enum Plan {
        Fixed,
        Variable,
        Before(bool),
    }
    include!("early.rs");

    // Only the DUT decides when to send. Check the NET cycles before each
    // expected opportunity, then keep the window open throughout SCAN.
    fn arm(wake: &mut BTreeSet<i64>, t: i64, burst: bool, rounds: i64) {
        let mut start = t / GRID * GRID;
        if burst {
            if t > 0 {
                start += 2 * NS;
            }
            for n in 0..4 {
                for p in 0..4 {
                    wake.insert(start + 2 * n * NS + p * NS / 4);
                }
            }
            start += 6 * NS;
        }
        for n in 1..=rounds {
            for p in 0..if burst { 4 } else { 1 } {
                wake.insert(start + n * 64 * NS + p * NS / 4);
            }
        }
    }

    fn exercise(report: &mut String, gaps: &mut String, pre: bool, plan: Plan, sign: i64) {
        let mut b = bench_config::<true, BoardFrance>();
        b.all_found = true;
        b.tick = 0;
        b.rnd_seq = true;
        b.poll.set(U::from(BoardFrance::POLL_LOG2));
        b.prec.set(U::from(BoardFrance::PRECISION_LOG2 as u8));
        for p in 0..4 {
            b.slot(p, PEER4 as u128 + p as u128, false, true);
        }
        let (time, input) = signal::<U<96>, DefaultClock>();
        let (sample, samples) = chan::<Sample, DefaultClock>();
        let (_miss, misses) = chan::<PollMiss, DefaultClock>();
        let (ok, synced) = signal();
        let (level, stratum) = signal();
        let (tr, trim) = signal();
        let (delta, step) = signal();
        let (en, pulse) = signal();
        let mut dut = ClientSync::<BoardFrance, true>::default();
        let arm_flag = dut.servo.armed_step.clone();
        let confirmed = dut.servo.m_confirmed.clone();
        let before = matches!(plan, Plan::Before(_));
        let mut early = Early::default();
        let mut expected_offset = [0; 4];
        let mut shifted = [0; 4];
        let rounds = if before { 66 } else { 28 };
        let age_flag = dut.servo.x8.clone();
        let correction = dut.servo.update_time.clone();
        let mut engine = txhdl::comp::Running::new(dut.run(
            (
                input,
                tie(U::from(BoardFrance::PRECISION_LOG2 as u8)),
                tie(U::from(BoardFrance::POLL_LOG2)),
                samples,
                misses,
            ),
            (
                ok,
                level,
                signal().0,
                signal().0,
                signal().0,
                signal().0,
                signal().0,
                tr,
                delta,
                en,
            ),
        ));

        let mut net = BTreeSet::new();
        let mut sync = BTreeSet::new();
        let mut stamp: BTreeMap<i64, (u64, u64)> = BTreeMap::new();
        let mut replies = BTreeMap::new();
        let mut pending = VecDeque::new();
        let mut epoch = 0u16;
        let mut phase = 0;
        let acquisition = if pre { 10 } else { 0 };
        let mut feedback = None;
        let mut fault = if pre { i64::MAX } else { (6 + 8 * 64) * NS };
        let mut sent = [0; 4];
        let mut fresh = [0; 4];
        let mut shifts = Vec::new();
        let mut states = Vec::new();
        let mut correction_at = 0;
        let mut latest = 0u128;
        let mut last_input = (0, 0, 0);
        let mut ages = Vec::new();
        let mut expiry_edges = Vec::new();
        let mut expired = false;
        let mut first_post = [0; 4];
        let mut last_pre = [0; 4];
        let mut first_rx = [0; 4];
        let mut serial = 0;
        let mut previous = false;
        let mut reqs = 0;
        let mut samples_seen = 0;
        let mut t = 0;
        let mut net_end = 0;
        let mut sync_end = 0;
        let mut count_resume = None;
        let mut last_peer = [None; 4];
        arm(&mut net, 0, true, rounds);
        let mut end = if before { 4_100 } else { 2_000 } * NS;

        while t <= end {
            if feedback == Some(t) {
                feedback = None;
                epoch += 1;
                let service = epoch > u16::from(pre);
                phase += if service { sign } else { acquisition };
                assert!(stamp.is_empty() && replies.is_empty() && pending.is_empty());
                assert_eq!(samples_seen, reqs);
                net.clear();
                sync.clear();
                net.insert(t);
                arm(&mut net, t, epoch == 1, rounds);
                last_peer = [None; 4];
                sent = [0; 4];
                if service {
                    end = t + 25 * 64 * NS + NS;
                } else {
                    fault = t / GRID * GRID + (8 + 8 * 64) * NS;
                }
            }
            let service = epoch > u16::from(pre);
            let local = now(t, phase, epoch);
            if net.remove(&t) {
                net_end = t + 6_000;
            }
            if sync.remove(&t) {
                sync_end = t + 64_000;
            }
            if t <= net_end {
                b.now = local;
                b.stamp_present.set(Bit::Zero);
                if let Some((nonce, t1)) = stamp.remove(&t) {
                    b.tx_stamp.set(U::new(((nonce as u128) << 64) | t1 as u128));
                    b.stamp_present.set(Bit::One);
                }
                if let Some(reply) = replies.remove(&t) {
                    b.reply(reply);
                }
                b.cycle();
                assert!(b.misses.is_empty());
                if reqs < b.reqs.len() {
                    let q = &b.reqs[reqs];
                    let p = (q.dst_ip - PEER4 as u128) as usize;
                    let due = if let Some(last) = last_peer[p] {
                        last + if epoch < 2 && sent[p] < 4 {
                            2 * NS
                        } else {
                            64 * NS
                        }
                    } else {
                        let guard = if epoch == 0 {
                            0
                        } else if epoch == 1 {
                            2 * NS
                        } else {
                            64 * NS
                        };
                        let base = shifts.last().copied().unwrap_or(0) / GRID * GRID;
                        base + guard + if epoch < 2 { p as i64 * NS / 4 } else { 0 }
                    };
                    assert!(
                        (due..due + 6_000).contains(&t),
                        "poll {epoch} {p} {t} expected {due}"
                    );
                    let depart = (t + 8_000).max(serial);
                    serial = depart + 12_000;
                    let t1 = (now(depart, phase, epoch) >> 32) as u64;
                    assert!(stamp.insert(depart, (q.t1(), t1)).is_none());
                    net.insert(depart);
                    last_peer[p] = Some(depart / GRID * GRID);
                    let n = sent[p];
                    sent[p] += 1;
                    let variable = if before && t >= fault {
                        let shift = shifted[p];
                        shifted[p] += 1;
                        Some(shift)
                    } else if service && plan == Plan::Variable {
                        Some(n)
                    } else {
                        None
                    };
                    let d_ns = if let Some(n) = variable.filter(|n| *n < 20) {
                        (10 + (n + 8 - 2 * p) % 8) as i64 * 500_000
                    } else {
                        (5 + p as i64) * 1_000_000
                    };
                    let rtime = depart + d_ns + 100_000;
                    let d = ((d_ns as u64) * SEC / NS as u64) & !1;
                    let t4 = (now(rtime, phase, epoch) >> 32) as u64;
                    let offset = acquisition + if t >= fault { sign } else { 0 } - phase;
                    let delta = offset.wrapping_mul(SEC as i64) - early.drift((rtime + depart) / 2);
                    expected_offset[p] = delta;
                    let t2 = (t1 + d / 2).wrapping_add_signed(delta);
                    let t3 = (t4 - d / 2).wrapping_add_signed(delta);
                    let mut pay = reply_bytes(0, 4, 4, 1, (-24i8) as u8, q.t1(), t2, t3);
                    pay[4..8].fill(0);
                    pay[8..12].copy_from_slice(&1u32.to_be_bytes());
                    let reply = Reply {
                        v6: false,
                        src: q.dst_ip,
                        sport: 123,
                        dport: q.sport,
                        rx_ts: t4,
                        pay,
                        err: false,
                    };
                    assert!(replies.insert(rtime, reply).is_none());
                    net.insert(rtime);
                    if t >= fault && !service && last_pre[p] == 0 {
                        last_pre[p] = depart - fault;
                    }
                    if service && n == 0 {
                        first_post[p] = depart - shifts.last().unwrap();
                        first_rx[p] = rtime - shifts.last().unwrap();
                    }
                    reqs += 1;
                }
                if samples_seen < b.samples_got.len() {
                    let s = b.samples_got[samples_seen].0;
                    assert_eq!(s.epoch.raw(), epoch as u128);
                    assert_eq!(
                        s.offset.raw() as i64,
                        expected_offset[s.peer.raw() as usize]
                    );
                    pending.push_back(s);
                    samples_seen += 1;
                    sync_end = t + 64_000;
                    for age in [NS / 10, 512 * NS] {
                        sync.insert(t + age);
                    }
                }
            }
            if t % SYNC == 0 && t <= sync_end {
                time.set(U::new(local));
                if !pending.is_empty() && sample.ready().to_bool() {
                    let s = pending.pop_front().unwrap();
                    let rx = ((s.t4.raw() - (((START + phase) as u128) << 32)) * NS as u128
                        + (1 << 31))
                        >> 32;
                    last_input = (t, rx as i64, s.peer.raw());
                    if service {
                        fresh[s.peer.raw() as usize] += 1;
                    }
                    sample.send(s);
                }
                engine.cycle();
                let at = (local >> 32) as i64;
                let next = correction.get().raw();
                if count_resume.is_some() && age_flag.get().to_bool() && !expired {
                    expiry_edges.push(t);
                }
                expired = age_flag.get().to_bool();
                if next != latest {
                    if count_resume.is_some() && (next as i64 - latest as i64) > 511 * (SEC as i64)
                    {
                        assert_eq!(at, next as i64);
                        ages.push((correction_at, t, latest as i64, next as i64, last_input));
                    }
                    latest = next;
                    correction_at = t;
                    // Exercise both the former 16-bit fractional boundary
                    // and the unrounded anniversary of this correction.
                    sync.insert(t + 512 * NS - 20_000);
                    if before {
                        sync.insert(t + 64 * NS - 20_000);
                    }
                }
                if before && t >= fault {
                    early.advance(plan, t, trim.get().raw() as i32);
                    if arm_flag.get().to_bool() && early.armed.is_none() {
                        early.armed = Some(t);
                    }
                    if confirmed.get().to_bool() {
                        early.confirm = Some(t);
                    }
                    if pulse.get().to_bool() {
                        assert_eq!(early.confirm, Some(t - SYNC));
                        early.command = Some(t);
                        break;
                    }
                } else {
                    assert_eq!(trim.get().raw(), 0);
                }
                let lock = synced.get().to_bool();
                if t >= fault {
                    assert_eq!(stratum.get().raw(), if lock { 2 } else { 16 });
                    if lock != previous {
                        states.push((t, lock));
                        if service && lock {
                            count_resume.get_or_insert(fresh);
                        }
                    }
                }
                previous = lock;
                if pulse.get().to_bool() {
                    let expected = if pre && epoch == 0 { acquisition } else { sign };
                    assert_eq!(
                        ((step.get().raw() << 32) as i128) >> 32,
                        (expected as i128) << 64
                    );
                    assert!(feedback.is_none() && !service);
                    assert!(!lock);
                    feedback = Some(t + 8 * SYNC);
                    shifts.push(feedback.unwrap());
                }
            }
            if t + NET > net_end && t + NET > sync_end {
                let next = net
                    .first()
                    .into_iter()
                    .chain(sync.first())
                    .copied()
                    .min()
                    .unwrap_or(end + 10_000);
                let resume = next - 640;
                if resume > t + NET {
                    if net.first() == Some(&next) {
                        net_end = next;
                    }
                    if sync.first() == Some(&next) {
                        sync_end = next;
                    }
                    t = resume;
                    continue;
                }
            }
            t += NET;
        }

        if before {
            assert_eq!(reqs, samples_seen);
            assert!(pending.is_empty() && replies.is_empty() && stamp.is_empty());
            early.report(report, pre, plan, sign, fault, shifted, states);
            return;
        }
        assert_eq!(reqs, samples_seen);
        assert!(pending.is_empty() && replies.is_empty() && stamp.is_empty());
        assert_eq!(shifts.len(), 1 + usize::from(pre));
        assert!(previous);
        let expected = match (pre, plan) {
            (true, Plan::Variable) => 1,
            (false, Plan::Variable) => 2,
            _ => 0,
        };
        assert_eq!(ages.len(), expected);
        assert!(states.len() >= 2 && states.len() % 2 == 0);
        let applied = *shifts.last().unwrap();
        assert!(!states[0].1 && states[0].0 < applied && states[1].1 && states[1].0 > applied);
        assert!(count_resume.unwrap().iter().filter(|n| **n >= 4).count() >= 3);
        assert_eq!(fresh, [if pre { 25 } else { 28 }; 4]);
        let print = |arr: [i64; 4]| arr.map(|i| i.to_string()).join("/");
        writeln!(
            report,
            "{pre},{plan:?},{sign},{reqs},{},{},{},{},{},{},{},{}",
            print(last_pre),
            states[0].0 - fault,
            applied - fault,
            print(first_post),
            print(first_rx),
            states[1].0 - applied,
            print(count_resume.unwrap()),
            states.len() / 2 - 1
        )
        .unwrap();
        let mut count = 0;
        for (i, (last, next, old, new, (input, rx, peer))) in ages.into_iter().enumerate() {
            assert!(last < next && input <= next);
            let elapsed = |a: i64| (now(a, phase, epoch) >> 32) as i64 - old;
            assert_eq!(elapsed(last), 0);
            let edge = expiry_edges
                .iter()
                .copied()
                .find(|t| *t > last && *t <= next);
            let mut onset = String::from(",,,,,,,,,");
            if let Some(pair) = states[2..]
                .chunks_exact(2)
                // At an exact tie the old correction can expire in the
                // same cycle as its replacement, before status propagates.
                .find(|p| p[0].0 > last + 1_000 && p[0].0 <= next + 1_000)
            {
                let (at, back) = (pair[0].0, pair[1].0);
                assert!(!pair[0].1 && pair[1].1 && back >= next && back - next < 1_000);
                let gate = edge.expect("alarm without eight-poll expiry");
                assert_eq!(at - gate, 4 * SYNC);
                assert_eq!(back - next, 5 * SYNC);
                onset = format!(
                    "{},{},{},{},{},{},{},{},{},{}",
                    at - applied,
                    back - at,
                    elapsed(gate),
                    elapsed(at),
                    elapsed(at) - if at >= next { new - old } else { 0 },
                    elapsed(back) - (new - old),
                    rx - at,
                    input - at,
                    next - at,
                    back - next
                );
                count += 1;
            }
            writeln!(
                gaps,
                "{pre},{sign},{},{},{},{},{peer},{onset}",
                i + 1,
                last - applied,
                next - applied,
                new - old
            )
            .unwrap();
        }
        assert_eq!(count, states.len() / 2 - 1);
    }
    #[test]
    fn scheduled_samples() {
        let mut report = String::from("acquisition,plan,sign,samples,before_t1_ns,withdrawal_ns,feedback_ns,after_t1_ns,after_t4_ns,recovery_ns,fresh,gaps\n");
        let mut gaps=String::from(concat!(
            "acquisition,sign,index,last_update_ns,next_update_ns,interval_q32,latest_peer,",
            "after_feedback_ns,duration_ns,x8_age_q32,onset_age_q32,visible_start_q32,visible_end_q32,last_t4_ns,last_input_ns,update_ns,publication_ns\n"
        ));
        assert_eq!(BoardFrance::POLL_LOG2, 6);
        for pre in [true, false] {
            for plan in [Plan::Fixed, Plan::Variable] {
                for sign in [1, -1] {
                    exercise(&mut report, &mut gaps, pre, plan, sign);
                }
            }
        }
        std::fs::write("cadence.csv", report).unwrap();
        std::fs::write("gaps.csv", gaps).unwrap();
    }
}
