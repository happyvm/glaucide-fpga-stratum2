// SPDX-License-Identifier: Apache-2.0
// Extended from the cadence fixture. Both integrated units run from reset.
mod qualification {
    use super::*;
    use ntp_fpga::{
        client_sync::ClientSync,
        clock::{INCR, MAXTRIM},
    };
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
    const WINDOW: i64 = 64_000;
    const ROUNDS: usize = 56;
    const Q: i64 = SEC as i64;

    // Wall time t is in local ns, without phase jumps. Phase changes are Q32
    // and affect all dates, including the grid used by the poll scheduler.
    fn now(t: i64, phase: i64, epoch: u16) -> u128 {
        let v = ((i128::from(START) << 64)
            + (i128::from(phase) << 32)
            + (i128::from(t) << 64) / i128::from(NS)) as u128;
        (v & !0xffff) | epoch as u128
    }
    fn anchor(t: i64, phase: i64, quantum: i64) -> i64 {
        // Latest NET edge at which the local grid tick last changed.
        let aligned = (i128::from(phase) * i128::from(NS))
            .div_euclid(i128::from(NET) * i128::from(Q)) as i64
            * NET;
        (t + aligned).div_euclid(quantum) * quantum - aligned
    }
    fn arm(wake: &mut BTreeSet<i64>, t: i64, phase: i64, epoch: u16) {
        let mut start = anchor(t, phase, GRID);
        if epoch < 2 {
            if epoch == 1 {
                start += 2 * NS;
            }
            for n in 0..4 {
                for p in 0..4 {
                    wake.insert(start + 2 * n * NS + p * NS / 4);
                }
            }
            start += 6 * NS;
        }
        for n in 1..=ROUNDS as i64 + 128 {
            for p in 0..if epoch < 2 { 4 } else { 1 } {
                wake.insert(start + n * 64 * NS + p * NS / 4);
            }
        }
    }

    // Local advance relative to an ideal reference. Apply oscillator drift
    // and the emitted trim over actual local time, not nominal real time.
    struct Rate {
        ppm: i64,
        mark: i64,
        trim: i32,
        sum: i128,
    }
    impl Rate {
        fn integral(&self, t: i64) -> i128 {
            let nominal = INCR as i128 * 1_000_000;
            let effective =
                (INCR as i128 + i128::from(self.trim)) * (1_000_000 + i128::from(self.ppm));
            self.sum + i128::from(t - self.mark) * (effective - nominal) * i128::from(Q) / effective
        }
        fn drift(&self, t: i64) -> i64 {
            (self.integral(t) / i128::from(NS)) as i64
        }
        fn set(&mut self, t: i64, trim: i32) {
            assert!(trim.unsigned_abs() as u128 <= MAXTRIM);
            if trim != self.trim {
                self.sum = self.integral(t);
                self.mark = t;
                self.trim = trim;
            }
        }
    }

    #[derive(Debug, Copy, Clone, PartialEq)]
    enum Plan {
        // The previous variable/early.rs regression, then additional variations.
        Fixed,
        Twenty,
        Continuous,
        Silent,
        Intermittent,
        OneShifted,
        TwoShifted,
        FourthLi,
        Asymmetric,
    }

    impl Plan {
        fn error(self, p: usize, sign: i64) -> i64 {
            match self {
                Self::OneShifted if p > 0 => 0,
                Self::TwoShifted if p > 1 => 0,
                _ => sign * Q,
            }
        }
        fn lost(self, p: usize, n: usize) -> bool {
            match self {
                Self::Silent => p == 3,
                Self::Intermittent => (n % 8 == 3 && p == 0) || (n % 8 == 6 && p == 1),
                _ => false,
            }
        }
        fn variable(self, service: bool, n: usize) -> bool {
            !matches!(self, Self::Fixed | Self::FourthLi)
                && (self != Self::Twenty || (!service && n < 20))
        }
    }

    const HEADER: &str = concat!(
        "case,acquisition,sign,drift_ppm,withdrawal_ns,armed_ns,command_ns,feedback_ns,",
        "recovery_ns,after_feedback_ns,step_q32,feedback_error_us,recovery_error_us,",
        "first_trim_ns,misses_before,misses_after,samples,discarded,fresh,late_losses,",
        "fourth_veto_observed,late_intervals_ns,groups,selection_gap_s,min_gap_q32,",
        "release_offset_us,updates_ns\n"
    );
    fn show(v: Option<i64>) -> String {
        v.map(|x| x.to_string()).unwrap_or_default()
    }
    fn micros(x: i64) -> i64 {
        (i128::from(x) * 1_000_000 / i128::from(Q)) as i64
    }

    fn exercise(report: &mut String, pre: bool, plan: Plan, sign: i64, ppm: i64) {
        eprintln!("Running {plan:?} pre={pre} sign={sign} ppm={ppm}");
        let mut b = bench_config::<true, BoardFrance>();
        b.all_found = true;
        b.hold_miss = true;
        b.tick = 0;
        b.rnd_seq = true;
        b.poll.set(U::from(BoardFrance::POLL_LOG2));
        b.prec.set(U::from(BoardFrance::PRECISION_LOG2 as u8));
        for p in 0..4 {
            b.slot(p, PEER4 as u128 + p as u128, false, true);
        }
        let (time, input) = signal::<U<96>, DefaultClock>();
        let (sample, samples) = chan::<Sample, DefaultClock>();
        let (miss, misses) = chan::<PollMiss, DefaultClock>();
        let (ok, synced) = signal();
        let (level, stratum) = signal();
        let (tr, trim) = signal();
        let (delta, step) = signal();
        let (en, pulse) = signal();
        let mut dut = ClientSync::<BoardFrance, true>::default();
        let armed = dut.servo.armed_step.clone();
        let confirmed = dut.servo.m_confirmed.clone();
        let armed_second = dut.servo.witness_second.clone();
        let selected_at = dut.selection.now_r.clone();
        let correction = dut.servo.update_time.clone();
        let blocked = dut.servo.requalify.clone();
        let estimate = dut.servo.m_th.clone();
        let sel_state = dut.selection.st.clone();
        let sel_ok = dut.selection.ok.clone();
        let vote3 = dut.selection.lp3.clone();
        let survivors = [
            dut.selection.sv0.clone(),
            dut.selection.sv1.clone(),
            dut.selection.sv2.clone(),
            dut.selection.sv3.clone(),
        ];
        let veto = dut.selection.step_veto.clone();
        let leap = dut.selection.leap_vote.clone();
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
        let mut pending_misses = VecDeque::new();
        let mut epoch = 0u16;
        let mut phase = 0i64;
        let acquisition = if pre { 10 * Q } else { 0 };
        let mut feedback = None;
        let mut amount = 0;
        let mut shifted = [0; 4];
        let mut entered = false;
        let mut accepted = [None; 4];
        let mut groups = Vec::new();
        let mut witness = None;
        let mut selection_gap = None;
        let mut min_gap = None;
        let mut sent = [0; 4];
        let mut fresh = [0; 4];
        let mut states = Vec::new();
        let mut latest = 0u128;
        let mut serial = 0;
        let mut previous = false;
        let mut reqs = 0;
        let mut samples_seen = 0;
        let mut lost = [0; 2];
        let mut discarded = 0;
        let mut missing = [false; 4];
        let mut expected_offset = [0; 4];
        let mut expected_li = [0; 4];
        let mut t = 0;
        let mut net_end = 0;
        let mut sync_end = 0;
        let mut last_shift = 0;
        let mut last_peer = [None; 4];
        let mut fault = if pre { i64::MAX } else { (6 + 8 * 64) * NS };
        let mut rate = Rate {
            ppm,
            mark: fault,
            trim: 0,
            sum: 0,
        };
        let mut arm_time = None;
        let mut command = None;
        let mut applied = None;
        let mut first_trim = None;
        let mut last_confirm = None;
        let mut resume = None;
        let mut step_error = None;
        let mut resume_error = None;
        let mut fourth_veto = false;
        let mut updates = Vec::new();
        let mut release_offset = None;
        let mut count_resume = None;
        let mut end = 4_100 * NS;
        arm(&mut net, 0, phase, epoch);

        while t <= end {
            if feedback == Some(t) {
                feedback = None;
                epoch += 1;
                last_shift = t;
                phase += amount;
                let service = epoch > u16::from(pre);
                // Old polls become unusable at an epoch transition. Count
                // them explicitly instead of carrying their T4 across it.
                assert!(stamp.is_empty() && pending.is_empty() && pending_misses.is_empty());
                discarded += replies.len() + missing.iter().filter(|&&m| m).count();
                assert_eq!(samples_seen + lost.iter().sum::<usize>() + discarded, reqs);
                missing = [false; 4];
                replies.clear();
                net.clear();
                sync.clear();
                net.insert(t);
                arm(&mut net, t, phase, epoch);
                last_peer = [None; 4];
                sent = [0; 4];
                accepted = [None; 4];
                if service {
                    assert!(applied.is_none());
                    applied = Some(t);
                    step_error = Some(micros(acquisition + sign * Q - phase - rate.drift(t)));
                    end = t + (if ppm != 0 { 180 } else { 25 } * 64 + 3) * NS;
                } else {
                    fault = anchor(t, phase, GRID) + (8 + 8 * 64) * NS;
                    rate.mark = fault;
                }
            }
            let service = epoch > u16::from(pre);
            let local = now(t, phase, epoch);
            if net.remove(&t) {
                net_end = t + 6_000;
            }
            if sync.remove(&t) {
                sync_end = t + WINDOW;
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
                if let Some(m) = b.miss.recv() {
                    let p = m.peer.raw() as usize;
                    assert!(missing[p] && !m.demobilize.to_bool());
                    assert_eq!(m.epoch.raw(), u128::from(epoch));
                    missing[p] = false;
                    pending_misses.push_back(m);
                    lost[usize::from(service)] += 1;
                    sync_end = t + WINDOW;
                }
                b.cycle();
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
                        let guard = match epoch {
                            0 => 0,
                            1 => 2 * NS,
                            _ => 64 * NS,
                        };
                        anchor(last_shift, phase, GRID)
                            + guard
                            + if epoch < 2 { p as i64 * NS / 4 } else { 0 }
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
                    last_peer[p] = Some(anchor(depart, phase, GRID));
                    let n = if service { sent[p] } else { shifted[p] };
                    sent[p] += 1;
                    if t >= fault && !service {
                        shifted[p] += 1;
                    }
                    reqs += 1;
                    assert!(!missing[p]);
                    if t >= fault && plan.lost(p, n) {
                        missing[p] = true;
                        net.insert(anchor(depart, phase, NS) + i64::from(DEADLINE_S) * NS);
                    } else {
                        let d_ns = if t >= fault && plan.variable(service, n) {
                            (10 + (n + 8 - 2 * p) % 8) as i64 * 500_000
                        } else {
                            (5 + p as i64) * 1_000_000
                        };
                        let rtime = depart + d_ns + 100_000;
                        let d = ((d_ns as u64) * SEC / NS as u64) & !1;
                        let t4 = (now(rtime, phase, epoch) >> 32) as u64;
                        let error = if t >= fault {
                            let asym = if plan == Plan::Asymmetric {
                                let us = [50, -100, 100, -50][(p + n) % 4];
                                us * Q / 1_000_000
                            } else {
                                0
                            };
                            plan.error(p, sign) + asym - rate.drift((rtime + depart) / 2)
                        } else {
                            0
                        };
                        let delta = acquisition + error - phase;
                        let li = u8::from(plan == Plan::FourthLi && p == 3 && t >= fault);
                        expected_offset[p] = delta;
                        expected_li[p] = li;
                        let t2 = (t1 + d / 2).wrapping_add_signed(delta);
                        let t3 = (t4 - d / 2).wrapping_add_signed(delta);
                        let mut pay = reply_bytes(li, 4, 4, 1, (-24i8) as u8, q.t1(), t2, t3);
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
                    }
                }
                if samples_seen < b.samples_got.len() {
                    let s = b.samples_got[samples_seen].0;
                    let p = s.peer.raw() as usize;
                    assert_eq!(s.epoch.raw(), epoch as u128);
                    assert_eq!(s.offset.raw() as i64, expected_offset[p]);
                    assert_eq!(s.leap.raw() as u8, expected_li[p]);
                    pending.push_back(s);
                    samples_seen += 1;
                    sync_end = t + WINDOW;
                }
            }
            if t % SYNC == 0 && t <= sync_end {
                time.set(U::new(local));
                if !pending.is_empty() && sample.ready().to_bool() {
                    let s = pending.pop_front().unwrap();
                    if service {
                        fresh[s.peer.raw() as usize] += 1;
                    }
                    accepted[s.peer.raw() as usize] = Some(s.t4.raw() as u64);
                    sample.send(s);
                    sync_end = t + WINDOW;
                    sync.insert(t + NS / 10);
                }
                if !pending_misses.is_empty() && miss.ready().to_bool() {
                    let m = pending_misses.pop_front().unwrap();
                    accepted[m.peer.raw() as usize] = None;
                    miss.send(m);
                    sync_end = t + WINDOW;
                    sync.insert(t + NS / 10);
                }
                engine.cycle();
                if correction.get().raw() != latest {
                    latest = correction.get().raw();
                    if service && resume.is_none() {
                        updates.push((t - fault).to_string());
                    }
                    for age in [64 * NS, 512 * NS] {
                        sync.insert(t + age - 20_000);
                    }
                }
                let lock = synced.get().to_bool();
                if t >= fault {
                    if !entered {
                        assert!(previous);
                        entered = true;
                    }
                    assert_eq!(stratum.get().raw(), if lock { 2 } else { 16 });
                    if service && !blocked.get().to_bool() && release_offset.is_none() {
                        let observed = estimate.get().raw() as i64;
                        assert!(observed.unsigned_abs() <= ntp_fpga::servo::SPKMIN_Q);
                        release_offset = Some(micros(observed));
                    }
                    let u = trim.get().raw() as i32;
                    rate.set(t, u);
                    if u != 0 {
                        first_trim.get_or_insert(t);
                    }
                    // Monitor the two actual groups at the servo. Use only
                    // T4 values from the client's accepted Sample stream.
                    let start = armed.get().to_bool()
                        && witness.is_none_or(|(sec, _)| sec != armed_second.get().raw());
                    let confirm = confirmed.get().to_bool();
                    if start || confirm {
                        assert!(!service && !lock && sel_ok.get().to_bool());
                        assert!(!veto.get().to_bool());
                        let sec = selected_at.get().raw() >> 32;
                        let mut dates = Vec::new();
                        let mut ids = String::new();
                        for (p, sv) in survivors.iter().enumerate() {
                            if sv.get().to_bool() {
                                let date = accepted[p].expect("missing T4 for surviving slot");
                                let age = sec.checked_sub(u128::from(date >> 32)).unwrap();
                                assert!(age <= 64);
                                dates.push(date);
                                write!(ids, "{p}").unwrap();
                            }
                        }
                        assert!(dates.len() >= 3);
                        groups.push(ids);
                        if start {
                            assert_eq!(sec, armed_second.get().raw());
                            arm_time.get_or_insert(t);
                            witness = Some((sec, *dates.iter().max().unwrap()));
                        } else {
                            let (earlier, latest) = witness.take().unwrap();
                            let earliest = *dates.iter().min().unwrap();
                            assert!(earliest > latest);
                            assert!((66..=192).contains(&(sec - earlier)));
                            min_gap = Some((earliest - latest) as i64);
                            selection_gap = Some((sec - earlier) as i64);
                            last_confirm = Some(t);
                        }
                    }
                    // Selection::OUT. LI=1 is a minority. Four survivors
                    // must veto the step, even with no majority leap warning.
                    if plan == Plan::FourthLi
                        && sel_state.get().raw() == 16
                        && sel_ok.get().to_bool()
                        && survivors.iter().all(|v| v.get().to_bool())
                        && vote3.get().raw() == 1
                        && leap.get().raw() == 0
                    {
                        assert!(veto.get().to_bool());
                        fourth_veto = true;
                    }
                    if lock != previous {
                        states.push((t, lock));
                        if lock && service && resume.is_none() {
                            assert!(!blocked.get().to_bool() && release_offset.is_some());
                            assert!(fresh.into_iter().filter(|&n| n >= 4).count() >= 3);
                            if ppm != 0 {
                                end = t + (8 * 64 + 3) * NS;
                            }
                            count_resume = Some(fresh);
                            resume_error =
                                Some(micros(acquisition + sign * Q - phase - rate.drift(t)));
                        }
                        if lock {
                            resume.get_or_insert(t);
                        }
                    }
                } else {
                    assert_eq!(trim.get().raw(), 0);
                }
                previous = lock;
                if pulse.get().to_bool() {
                    assert!(feedback.is_none() && !service);
                    amount = step.get().raw().wrapping_shr(32) as i64;
                    if pre && epoch == 0 {
                        assert_eq!(amount, acquisition);
                    } else {
                        assert_eq!(last_confirm, Some(t - SYNC));
                        assert!(!lock && blocked.get().to_bool());
                        assert_eq!(amount.signum(), sign);
                        assert!(states.last().is_some_and(|x| !x.1 && x.0 < t));
                        assert!(arm_time.is_some_and(|at| at < t));
                        assert!(command.is_none());
                        command = Some(t);
                    }
                    feedback = Some(t + 8 * SYNC);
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
                if next - 640 > t + NET {
                    if net.first() == Some(&next) {
                        net_end = next;
                    }
                    if sync.first() == Some(&next) {
                        sync_end = next;
                    }
                    t = next - 640;
                    continue;
                }
            }
            t += NET;
        }
        assert!(
            pending.is_empty()
                && pending_misses.is_empty()
                && replies.is_empty()
                && stamp.is_empty()
        );
        assert_eq!(samples_seen + lost.iter().sum::<usize>() + discarded, reqs);
        assert!(missing.iter().all(|&m| !m));
        let show_time = |v: Option<i64>| show(v.map(|t| t - fault));
        let counts = |arr: [usize; 4]| arr.map(|n| n.to_string()).join("/");
        let extra_losses = states.iter().filter(|x| !x.1).count().saturating_sub(1);
        let interruptions = states
            .chunks(2)
            .skip(1)
            .map(|pair| {
                assert!(!pair[0].1);
                pair.get(1)
                    .map_or("open".to_string(), |v| (v.0 - pair[0].0).to_string())
            })
            .collect::<Vec<_>>()
            .join("/");
        let line = format!(
            "{plan:?},{pre},{sign},{ppm},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{fourth_veto},{interruptions},{},{},{},{},{}",
            show_time(states.first().map(|x|x.0)), show_time(arm_time),show_time(command),show_time(applied),
            show_time(resume),show(applied.zip(resume).map(|(a,b)|b-a)),show(applied.map(|_| amount)),
            show(step_error),show(resume_error),show_time(first_trim),lost[0],lost[1],
            samples_seen,discarded,count_resume.map(counts).unwrap_or_default(),extra_losses,groups.join("/"),show(selection_gap),show(min_gap),show(release_offset),updates.join("/"));
        assert_eq!(line.split(',').count(), HEADER.split(',').count());
        eprintln!("{line}");
        writeln!(report, "{line}").unwrap();
        assert!(entered && feedback.is_none());
        assert_eq!(fourth_veto, plan == Plan::FourthLi);
        if matches!(plan, Plan::OneShifted | Plan::TwoShifted | Plan::FourthLi) {
            assert!(applied.is_none() && command.is_none());
            if plan == Plan::FourthLi {
                // A vote by the remaining three is legal after clustering
                // removes slot 3. It cannot include the dissenting survivor.
                assert!(groups.iter().all(|ids| ids == "012"));
            } else {
                assert!(arm_time.is_none());
            }
            assert_eq!(shifted, [ROUNDS; 4]);
            if plan == Plan::OneShifted {
                assert!(states.is_empty());
            }
        } else {
            assert_eq!(groups.len(), 2);
            let t = applied.expect("missing service jump");
            assert_eq!(t, command.unwrap() + 8 * SYNC);
            assert!(t > arm_time.unwrap() && t < fault + 900 * NS);
            assert!(first_trim.is_none_or(|v| v >= t));
            assert_eq!(resume, states.get(1).map(|x| x.0));
            assert!(resume.is_some_and(|r| r > t));
            assert!(resume_error.is_some_and(|us| us.unsigned_abs() < 1_000));
            assert!(!updates.is_empty());
        }
    }
    fn campaign(file: &str, plans: &[Plan], acquisition: &[bool], rates: &[i64]) {
        let mut report = String::from(HEADER);
        for &plan in plans {
            for &pre in acquisition {
                for &ppm in rates {
                    for sign in [1, -1] {
                        exercise(&mut report, pre, plan, sign, ppm);
                    }
                }
            }
        }
        std::fs::write(file, report).unwrap();
    }
    #[test]
    fn cadence() {
        campaign(
            "cadence.csv",
            &[Plan::Twenty, Plan::Continuous],
            &[true, false],
            &[0],
        );
    }
    #[test]
    fn losses() {
        campaign(
            "losses.csv",
            &[Plan::Silent, Plan::Intermittent],
            &[true, false],
            &[0],
        );
    }
    #[test]
    fn drift() {
        campaign("drift.csv", &[Plan::Continuous], &[false, true], &[-5, 5]);
    }
    #[test]
    fn asymmetric_fast() {
        campaign(
            "asymmetric_fast.csv",
            &[Plan::Asymmetric],
            &[false],
            &[-5, 5],
        );
    }
    #[test]
    fn asymmetric() {
        campaign("asymmetric.csv", &[Plan::Asymmetric], &[true], &[-5, 5]);
    }
    #[test]
    fn guards() {
        campaign(
            "guards.csv",
            &[
                Plan::Fixed,
                Plan::OneShifted,
                Plan::TwoShifted,
                Plan::FourthLi,
            ],
            &[true],
            &[0],
        );
    }
}
