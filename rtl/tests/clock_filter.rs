// SPDX-License-Identifier: Apache-2.0
//! Tests of the RFC 5905 clock filter (T4.3): replay of the Python model's
//! vectors (`tools/golden/ntpclient/vectors/filter.txt`), multi-peer
//! interleaving, back-to-back events, a stalled consumer, extreme offsets,
//! delay ties, the cycles per event against the documented bound, and the
//! Verilog lowering.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::clock_filter::{ClockFilter, MAXDISP, MAX_EVENT_CYCLES};
use ntp_fpga::ntp_types::{PeerStat, Sample};
use txhdl::comp::{chan, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

const SEC: u64 = 1 << 32;
const MS: u64 = SEC / 1000;
const T0: u64 = 0xEC00_0000 * SEC;

#[path = "support/ntp_rfc_filter_matrix.rs"]
mod rfc_filter_matrix;

#[derive(Clone, Debug, PartialEq, Eq)]
struct Smp {
    epoch: bool,
    peer: u8,
    offset: u64,
    delay: u64,
    disp: u64,
    t4: u64,
    stratum: u8,
    leap: u8,
    ref_id: u32,
    rd: u32,
    rdisp: u32,
}

impl Smp {
    fn new(peer: u8, offset: i64, delay: u64, disp: u64, t4: u64) -> Smp {
        Smp {
            epoch: false,
            peer,
            offset: offset as u64,
            delay,
            disp,
            t4,
            stratum: 2,
            leap: 0,
            ref_id: 0xC000_0201,
            rd: 0x123,
            rdisp: 0x456,
        }
    }
    fn to_sample(&self) -> Sample {
        Sample {
            epoch: Bit::from_bool(self.epoch),
            peer: U::<2>::from(self.peer),
            offset: U::<64>::from(self.offset),
            delay: U::<64>::from(self.delay),
            disp: U::<64>::from(self.disp),
            t4: U::<64>::from(self.t4),
            stratum: U::<8>::from(self.stratum),
            leap: U::<2>::from(self.leap),
            ref_id: U::<32>::from(self.ref_id),
            root_delay: U::<32>::from(self.rd),
            root_disp: U::<32>::from(self.rdisp),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
enum Ev {
    S(Smp),
    M(u8),
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct Stat {
    peer: u8,
    valid: bool,
    offset: u64,
    delay: u64,
    disp: u64,
    jitter: u64,
    reach: u8,
    stratum: u8,
    leap: u8,
    ref_id: u32,
    rd: u32,
    rdisp: u32,
    t4: u64,
}

fn stat_of(p: &PeerStat) -> Stat {
    Stat {
        peer: p.peer.raw() as u8,
        valid: p.valid.to_bool(),
        offset: p.offset.raw() as u64,
        delay: p.delay.raw() as u64,
        disp: p.disp.raw() as u64,
        jitter: p.jitter.raw() as u64,
        reach: p.reach.raw() as u8,
        stratum: p.stratum.raw() as u8,
        leap: p.leap.raw() as u8,
        ref_id: p.ref_id.raw() as u32,
        rd: p.root_delay.raw() as u32,
        rdisp: p.root_disp.raw() as u32,
        t4: p.t4.raw() as u64,
    }
}

// ------------------------------------------------------------ vectors

fn num(s: &str) -> u64 {
    match s.strip_prefix("0x") {
        Some(h) => u64::from_str_radix(h, 16).unwrap(),
        None => s.parse().unwrap(),
    }
}

fn parse_vectors() -> Vec<(Ev, Stat)> {
    let p = format!(
        "{}/../tools/golden/ntpclient/vectors/filter.txt",
        env!("CARGO_MANIFEST_DIR")
    );
    let text = std::fs::read_to_string(&p).unwrap_or_else(|e| panic!("{p}: {e}"));
    let mut v = vec![];
    for l in text.lines() {
        let l = l.trim();
        if l.is_empty() || l.starts_with('#') {
            continue;
        }
        let (a, b) = l.split_once(" -> ").unwrap();
        let a: Vec<&str> = a.split_whitespace().collect();
        let b: Vec<u64> = b.split_whitespace().map(num).collect();
        let ev = match a[0] {
            "sample" => Ev::S(Smp {
                epoch: false,
                peer: num(a[1]) as u8,
                offset: num(a[2]),
                delay: num(a[3]),
                disp: num(a[4]),
                t4: num(a[5]),
                stratum: num(a[6]) as u8,
                leap: num(a[7]) as u8,
                ref_id: num(a[8]) as u32,
                rd: num(a[9]) as u32,
                rdisp: num(a[10]) as u32,
            }),
            "miss" => Ev::M(num(a[1]) as u8),
            k => panic!("unknown event {k}"),
        };
        let st = Stat {
            peer: b[0] as u8,
            valid: b[1] == 1,
            offset: b[2],
            delay: b[3],
            disp: b[4],
            jitter: b[5],
            reach: b[6] as u8,
            stratum: b[7] as u8,
            leap: b[8] as u8,
            ref_id: b[9] as u32,
            rd: b[10] as u32,
            rdisp: b[11] as u32,
            t4: b[12],
        };
        v.push((ev, st));
    }
    v
}

// ------------------------------------------------------------ harness

#[derive(Debug)]
struct Result {
    stat: Stat,
    epoch: bool,
    /// Cycle `send` was called / cycle `recv` returned the PeerStat.
    sent: usize,
    got: usize,
}

/// Plays `evs` in order. `seq`: one event at a time (the next is sent when the
/// previous PeerStat is back); otherwise as fast as the channels allow, but a
/// sample is never sent behind a miss (or the reverse) that has not been
/// answered (the unit takes a sample before a miss when both wait, so the
/// order across the two channels is only defined for an idle unit). `take(t)`:
/// the consumer reads `stats` in cycle t.
fn run(evs: &[Ev], seq: bool, take: impl Fn(usize) -> bool) -> Vec<Result> {
    run_with_reset(evs, seq, take, None)
}

fn run_with_reset(
    evs: &[Ev],
    seq: bool,
    take: impl Fn(usize) -> bool,
    mut reset_before: Option<usize>,
) -> Vec<Result> {
    let (st_t, st_r) = chan::<Sample, DefaultClock>();
    let (mi_t, mi_r) = chan::<U<2>, DefaultClock>();
    let (ou_t, ou_r) = chan::<PeerStat, DefaultClock>();
    let mut dut = ClockFilter::default();
    let local_ids = tie(U::new(0x9e6f8000_76474715_c000020a));
    let peer_ids = tie(U::new(0xcb007107_c6336404_b70a6091_c0000263));
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (st_r, mi_r, local_ids, peer_ids), ou_t));
    let mut out: Vec<Result> = vec![];
    let mut sent_at: Vec<usize> = vec![];
    let mut next = 0usize;
    let mut t = 0usize;
    while out.len() < evs.len() {
        assert!(
            t < 3_000 * (evs.len() + 1),
            "timeout: {} of {}",
            out.len(),
            evs.len()
        );
        if next < evs.len() {
            let answered = out.len() == next;
            if answered && reset_before == Some(next) {
                txhdl::comp::set_reset(true);
                sim.cycle();
                txhdl::comp::set_reset(false);
                reset_before = None;
                t += 1;
            }
            let kind_ok = next == 0
                || answered
                || std::mem::discriminant(&evs[next]) == std::mem::discriminant(&evs[next - 1]);
            if kind_ok && (!seq || answered) {
                match &evs[next] {
                    Ev::S(s) => {
                        if st_t.ready().to_bool() {
                            st_t.send(s.to_sample());
                            sent_at.push(t);
                            next += 1;
                        }
                    }
                    Ev::M(p) => {
                        if mi_t.ready().to_bool() {
                            mi_t.send(U::<2>::from(*p));
                            sent_at.push(t);
                            next += 1;
                        }
                    }
                }
            }
        }
        if take(t) {
            if let Some(p) = ou_r.recv() {
                let k = out.len();
                out.push(Result {
                    stat: stat_of(&p),
                    epoch: p.epoch.to_bool(),
                    sent: sent_at[k],
                    got: t,
                });
            }
        }
        sim.cycle();
        t += 1;
    }
    out
}

fn check_all(evs: &[(Ev, Stat)], res: &[Result]) {
    assert_eq!(evs.len(), res.len());
    for (i, ((ev, want), r)) in evs.iter().zip(res).enumerate() {
        assert_eq!(&r.stat, want, "event {i}: {ev:?}");
    }
}

fn evs_of(v: &[(Ev, Stat)]) -> Vec<Ev> {
    v.iter().map(|(e, _)| e.clone()).collect()
}

// ------------------------------------------------------------ vector replay

#[test]
fn vectors_one_event_at_a_time_and_cycles() {
    let v = parse_vectors();
    assert!(v.len() >= 1000);
    let res = run(&evs_of(&v), true, |_| true);
    check_all(&v, &res);
    let lat: Vec<usize> = res.iter().map(|r| r.got - r.sent).collect();
    let max = *lat.iter().max().unwrap();
    let avg = lat.iter().sum::<usize>() as f64 / lat.len() as f64;
    println!("cycles per event: max {max}, mean {avg:.1} (bound {MAX_EVENT_CYCLES})");
    assert!(max as u64 <= MAX_EVENT_CYCLES);
}

#[test]
fn vectors_back_to_back() {
    // Events sent as fast as the channels take them (same-kind runs queue behind a
    // busy unit).
    let v = parse_vectors();
    let n = 400;
    let res = run(&evs_of(&v[..n]), false, |_| true);
    check_all(&v[..n], &res);
}

#[test]
fn vectors_with_a_stalled_consumer() {
    // The consumer reads one PeerStat in 700 cycles, in bursts: the unit waits in
    // its last state, the next events wait on their channels, nothing is lost.
    let v = parse_vectors();
    let n = 60;
    let res = run(&evs_of(&v[..n]), false, |t| {
        t % 700 < 2 || (t / 3000) % 2 == 1
    });
    check_all(&v[..n], &res);
    let res = run(&evs_of(&v[..n]), true, |t| t % 211 == 0);
    check_all(&v[..n], &res);
}

// ------------------------------------------------------------ hand-derived cases

fn tail(from_rank: u32) -> u64 {
    (from_rank..8).map(|r| MAXDISP >> (r + 1)).sum()
}

#[test]
fn single_sample() {
    let mut s = Smp::new(2, -5 * MS as i64, 7 * MS, 1 << 20, T0);
    s.stratum = 1;
    let r = run(&[Ev::S(s.clone())], true, |_| true);
    let want = Stat {
        peer: 2,
        valid: true,
        offset: s.offset,
        delay: 7 * MS,
        disp: (1 << 19) + tail(1),
        jitter: 0,
        reach: 1,
        stratum: 1,
        leap: 0,
        ref_id: s.ref_id,
        rd: s.rd,
        rdisp: s.rdisp,
        t4: T0,
    };
    assert_eq!(r[0].stat, want);
}

#[test]
fn miss_on_a_fresh_peer_and_reach_register() {
    let mut evs = vec![Ev::M(1), Ev::S(Smp::new(1, 0, 5 * MS, 0, T0))];
    for _ in 0..8 {
        evs.push(Ev::M(1));
    }
    let r = run(&evs, true, |_| true);
    assert!(!r[0].stat.valid && r[0].stat.reach == 0 && r[0].stat.offset == 0 && r[0].stat.t4 == 0);
    assert!(r[1].stat.valid && r[1].stat.reach == 1);
    for k in 1..8 {
        assert!(r[1 + k].stat.valid);
        assert_eq!(r[1 + k].stat.reach, (1u32 << k) as u8);
        assert_eq!(
            r[1 + k].stat.delay,
            5 * MS,
            "the result is kept over the misses"
        );
    }
    assert!(!r[9].stat.valid);
    assert_eq!(r[9].stat.reach, 0);
}

#[test]
fn warm_reset_forgets_every_peer_even_when_the_clock_epoch_repeats() {
    let mut evs = vec![];
    // Fill each history with a lower-delay winner and a later T4. Without
    // invalidation the old estimate can win over every fresh measurement.
    for i in 0..8 {
        for p in 0..4 {
            let mut s = Smp::new(p, -1234, MS, 500, T0 + (100 + i) * SEC);
            s.epoch = p == 3;
            evs.push(Ev::S(s));
        }
    }
    let reset = evs.len();
    evs.extend([Ev::M(3), Ev::M(1)]);
    for p in [2, 1, 0, 3] {
        evs.push(Ev::S(Smp::new(p, 987654, 30 * MS, 1000, T0)));
        evs.push(Ev::M(p));
    }
    let cold = run(&evs[reset..], true, |_| true);
    let warm = run_with_reset(&evs, true, |_| true, Some(reset));
    for (a, b) in warm[reset..].iter().zip(&cold) {
        assert_eq!(a.stat, b.stat);
        assert_eq!(a.epoch, b.epoch);
        assert_eq!(a.got - a.sent, b.got - b.sent);
    }
    assert!(warm[reset..reset + 2].iter().all(|r| !r.stat.valid && r.stat.reach == 0));
    for pair in warm[reset + 2..].chunks_exact(2) {
        assert!(pair[0].stat.valid && pair[1].stat.valid);
        assert_eq!((pair[0].stat.reach, pair[1].stat.reach), (1, 2));
        assert_eq!(pair[1].stat.offset, 987654);
    }
}

#[test]
fn delay_tie_takes_the_newest() {
    let evs = [
        Ev::S(Smp::new(0, MS as i64, 10 * MS, 0, T0)),
        Ev::S(Smp::new(0, 2 * MS as i64, 10 * MS, 0, T0 + SEC)),
        Ev::S(Smp::new(0, 3 * MS as i64, 10 * MS, 0, T0 + 2 * SEC)),
    ];
    let r = run(&evs, true, |_| true);
    assert_eq!(r[0].stat.offset, MS);
    assert_eq!(r[1].stat.offset, 2 * MS);
    assert_eq!(r[2].stat.offset, 3 * MS);
    // jitter at the third: rms of (1 ms - 3 ms, 2 ms - 3 ms) over 2
    let d = [2 * MS as u128, MS as u128];
    let q = (d[0] * d[0] + d[1] * d[1]) / 2;
    assert_eq!(r[2].stat.jitter as u128, isqrt(q));
}

/// Exact floor square root.
fn isqrt(q: u128) -> u128 {
    let mut s = (q as f64).sqrt() as u128;
    while s * s > q {
        s -= 1;
    }
    while (s + 1) * (s + 1) <= q {
        s += 1;
    }
    s
}

#[test]
fn rfc5905_s10_dispersion_weights_follow_delay_rank_and_jitter_uses_the_best_sample() {
    // The freshest sample also has the shortest delay, making the final
    // window eligible. Seven ticks of age contribute zero Q32 ticks at
    // 15 ppm. Move a single dispersion term through every possible rank.
    let delays = [7u64, 3, 6, 2, 8, 4, 5, 1];
    const EXTRA: u64 = 1 << 28;
    const BEST: i64 = -2_000;
    for (marked, &rank) in delays.iter().enumerate() {
        let events: Vec<_> = delays
            .iter()
            .enumerate()
            .map(|(i, &delay)| {
                // All seven offsets differ from the best by exactly 5000
                // ticks in magnitude. Their RMS distance from it is 5000.
                let offset = BEST
                    + if delay == 1 {
                        0
                    } else if i % 2 == 0 {
                        5000
                    } else {
                        -5000
                    };
                Ev::S(Smp::new(
                    0,
                    offset,
                    delay * MS,
                    if i == marked { EXTRA } else { 0 },
                    T0 + i as u64,
                ))
            })
            .collect();
        let result = run(&events, false, |t| t % 61 > 42);
        let last = &result[7].stat;
        assert!(last.valid);
        assert_eq!((last.reach, last.t4), (0xff, T0 + 7));
        assert_eq!((last.delay, last.offset as i64), (MS, BEST));
        assert_eq!(last.disp, EXTRA >> rank, "rank {rank}");
        assert_eq!(last.jitter, 5000);
    }
}

#[test]
fn rfc5905_s13_2_every_reach_history_is_independent_for_four_peers() {
    // Outside bursts, the last eight polls determine reach. Feed each
    // history oldest first. XOR permutes the masks for each slot, so a
    // slot leak cannot hide behind four identical histories.
    let mask = |round: u8, peer: u8| round ^ (peer * 0x55);
    let mut evs = Vec::new();
    for round in 0..=u8::MAX {
        for bit in (0..8).rev() {
            for peer in 0..4 {
                let t4 = T0 + (evs.len() as u64) * SEC;
                evs.push(if mask(round, peer) & (1 << bit) != 0 {
                    Ev::S(Smp::new(peer, i64::from(peer), MS, 256, t4))
                } else {
                    Ev::M(peer)
                });
            }
        }
    }
    let out = run(&evs, false, |t| t % 103 > 68);
    for (round, group) in out.chunks_exact(32).enumerate() {
        for peer in 0..4u8 {
            let want = mask(round as u8, peer);
            let s = &group[28 + peer as usize].stat;
            assert_eq!((s.peer, s.reach, s.valid), (peer, want, want != 0));
            if want != 0 {
                // Equal delays select the newest answered poll, even when
                // it is the oldest remaining bit in the register.
                let index = 32 * round + 28 + peer as usize - 4 * want.trailing_zeros() as usize;
                assert_eq!((s.offset, s.t4), (u64::from(peer), T0 + index as u64 * SEC));
            }
        }
    }
}

#[test]
fn rfc5905_s10_sparse_windows_age_and_rank_only_answered_polls_across_the_era() {
    // The newest reply is always the best. Enumerate all subsets of the
    // seven older polls. Reconstruct the expected result in wide integers.
    let mut evs = Vec::new();
    let mut expected = Vec::new();
    for mask in (1..=255u8).step_by(2) {
        // The last window ends a third of a second into the new era.
        let end = (SEC / 3).wrapping_sub(u64::from(127 - mask / 2) * 256 * SEC);
        let mut ranked = Vec::new();
        let mut squares = 0u128;
        for age in (0..8u64).rev() {
            if mask & (1 << age) == 0 {
                evs.push(Ev::M(0));
                continue;
            }
            let elapsed = age * (16 * SEC + SEC / 7);
            let delay = (1 + (age * 5) % 8) * MS;
            let disp = 101 + 313 * age;
            let offset = (age * 4097) as i64 * if age % 2 == 0 { 1 } else { -1 };
            evs.push(Ev::S(Smp::new(
                0,
                offset,
                delay,
                disp,
                end.wrapping_sub(elapsed),
            )));
            let growth = (u128::from(elapsed) * 64_425) >> 32;
            ranked.push((delay, disp + growth as u64));
            squares += i128::from(offset).pow(2) as u128;
        }
        ranked.sort_unstable_by_key(|&(delay, _)| delay);
        let count = ranked.len();
        let dispersion = (0..8)
            .map(|r| ranked.get(r).map_or(16 * SEC, |&(_, d)| d) >> (r + 1))
            .sum::<u64>();
        let jitter = if count == 1 {
            0
        } else {
            isqrt(squares / (count - 1) as u128)
        };
        expected.push((mask, end, dispersion, jitter as u64));
    }
    let out = run(&evs, false, |t| t % 47 > 17);
    for (group, (mask, end, disp, jitter)) in out.chunks_exact(8).zip(expected) {
        let s = &group[7].stat;
        assert!(s.valid);
        assert_eq!((s.reach, s.t4, s.delay, s.offset), (mask, end, MS, 0));
        assert_eq!((s.disp, s.jitter), (disp, jitter), "reach {mask:08b}");
    }
}

#[test]
fn extreme_offsets() {
    let hi = (1u64 << 63) - 1; // +2^31 s - 1 LSB
    let lo = 1u64 << 63; // -2^31 s
    let evs = [
        Ev::S(Smp::new(0, hi as i64, 5 * MS, 0, T0)),
        Ev::S(Smp::new(0, lo as i64, 3 * MS, 0, T0 + SEC)),
        Ev::S(Smp::new(1, 0, 3 * MS, 0, T0)),
        Ev::S(Smp::new(1, 0, 2 * MS, 0, T0 + SEC)),
        Ev::S(Smp::new(2, -1, 1 * MS, 0, T0)),
    ];
    let r = run(&evs, true, |_| true);
    assert_eq!(r[0].stat.offset, hi);
    assert_eq!(r[1].stat.offset, lo);
    // |lo - hi| = 2^64 - 1 saturates at MAXDISP, not wrapped to 1
    assert_eq!(r[1].stat.jitter, MAXDISP);
    assert_eq!(r[3].stat.offset, 0);
    assert_eq!(r[3].stat.jitter, 0);
    assert_eq!(r[4].stat.offset, u64::MAX);
}

#[test]
fn jitter_saturates_at_maxdisp_in_both_directions() {
    for magnitude in [MAXDISP - 1, MAXDISP, MAXDISP + 1] {
        for sign in [-1, 1] {
            let first = -19;
            let second = first + sign * magnitude as i64;
            let events = [
                Ev::S(Smp::new(0, first, 5 * MS, 0, T0)),
                Ev::S(Smp::new(0, second, 3 * MS, 0, T0 + SEC)),
            ];
            let result = run(&events, true, |_| true);
            assert_eq!(result[1].stat.offset, second as u64);
            assert_eq!(result[1].stat.jitter, magnitude.min(MAXDISP));
        }
    }
}

#[test]
fn four_peers_interleaved_are_independent() {
    let mut evs = vec![];
    for k in 0..6u64 {
        for p in 0..4u8 {
            // each peer has its own offsets, delays decreasing so every sample is accepted
            evs.push(Ev::S(Smp::new(
                p,
                (p as i64 * 10 + k as i64) * MS as i64,
                (20 - k) * MS + p as u64 * 100,
                1000 * (p as u64 + 1),
                T0 + k * 16 * SEC + p as u64,
            )));
        }
    }
    let r = run(&evs, false, |_| true);
    // reference: each peer alone, one event at a time
    for p in 0..4u8 {
        let alone: Vec<Ev> = evs
            .iter()
            .filter(|e| matches!(e, Ev::S(s) if s.peer == p))
            .cloned()
            .collect();
        let ra = run(&alone, true, |_| true);
        let mine: Vec<&Result> = r.iter().filter(|x| x.stat.peer == p).collect();
        assert_eq!(mine.len(), ra.len());
        for (a, b) in mine.iter().zip(&ra) {
            assert_eq!(a.stat, b.stat);
        }
    }
}

// RFC 5905 A.5.5.3. A reference to the FPGA or to the peer itself
// invalidates the association before the delay ranking can retain it.
#[test]
fn rfc5905_s11_2_1_circular_sample_cannot_survive_a_refid_change() {
    let peers = [0xc000_0263, 0xb70a_6091, 0xc633_6404, 0xcb00_7107];
    for (i, own) in peers.into_iter().enumerate() {
        let peer = i as u8;
        for id in [own, 0xc000_020a, 0x7647_4715, 0x9e6f_8000] {
            let mut bad = Smp::new(peer, SEC as i64, 1, 1, T0 + SEC);
            bad.ref_id = id;
            let good = Smp::new(peer, 11, 80 * MS, 256, T0 + 2 * SEC);
            let first = Smp::new(peer, 7, MS, 256, T0);
            let ev = [Ev::S(first), Ev::S(bad), Ev::M(peer), Ev::S(good.clone())];
            let got = run(&ev, false, |t| t % 17 == 0);
            assert!(got[0].stat.valid);
            for r in &got[1..3] {
                assert!(!r.stat.valid, "slot={peer}, refid={id:08x}");
                assert_eq!((r.stat.reach, r.stat.t4, r.stat.offset), (0, 0, 0));
            }
            let clean = run(&[Ev::S(good)], true, |_| true);
            assert_eq!(got[3].stat, clean[0].stat);
        }
    }
}

#[test]
fn rfc5905_s7_3_address_comparison_preserves_all_refid_bits_and_primary_codes() {
    for id in [0xc000_020au32, 0x7647_4715, 0x9e6f_8000, 0xc000_0263] {
        let mut sample = Smp::new(0, 0, MS, 256, T0);
        sample.ref_id = id;
        sample.stratum = 1;
        let mut events = vec![Ev::S(sample.clone())];
        sample.stratum = 15;
        for bit in 0..32 {
            sample.ref_id = id ^ (1 << bit);
            sample.t4 += SEC;
            events.push(Ev::S(sample.clone()));
        }
        sample.ref_id = id;
        events.push(Ev::S(sample));
        let got = run(&events, false, |_| true);
        assert!(got[..33].iter().all(|r| r.stat.valid));
        assert!(!got[33].stat.valid);
    }
}

#[test]
fn rejected_dispersion_never_aliases_a_small_value_when_the_window_wraps() {
    // Every discarded high bit alone must exclude a minimum-delay sample,
    // even when its low bits would otherwise win the filter.
    let mut evs = Vec::new();
    for bit in 36..64 {
        for peer in 0..4 {
            let t = T0 + (bit - 36) * SEC;
            let disp = (1u64 << bit) | (peer as u64);
            evs.push(Ev::S(Smp::new(peer, 0, 1, disp, t)));
        }
    }
    for peer in 0..4 {
        evs.push(Ev::S(Smp::new(peer, 0, MS, MAXDISP - 1, T0 + 28 * SEC)));
    }
    let got = run(&evs, false, |t| t % 37 == 0);
    for (i, event) in got.iter().enumerate() {
        let s = &event.stat;
        assert_eq!(s.peer as usize, i % 4);
        assert_eq!(s.valid, i >= 28 * 4, "event {i}");
        if s.valid {
            assert_eq!(s.reach, 0xff);
            assert_eq!(s.delay, MS);
            assert_eq!(s.disp, ((MAXDISP - 1) >> 1) + tail(1));
        }
    }
}

#[test]
fn rfc5905_s10_best_sample_expires_at_exact_dispersion_limit_across_the_era() {
    // At one NTP second of age a sample gains exactly 64_425 Q32 units.
    // One timestamp tick earlier the truncated growth is 64_424.
    let dispersion = MAXDISP - 64_425;
    for start in [T0, u64::MAX - SEC / 2] {
        for age in [SEC - 1, SEC, SEC + 1] {
            let best = Smp::new(0, -5 * MS as i64, MS, dispersion, start);
            let backup = Smp::new(0, 3 * MS as i64, 4 * MS, 0, start.wrapping_add(age));
            // Separate runs keep the prior accepted sample identical for every age.
            let events = [Ev::S(best.clone()), Ev::S(backup.clone())];
            let actual = run(&events, false, |cycle| cycle > 900);
            assert_eq!(actual[0].stat.t4, best.t4);
            assert_eq!(actual[1].stat.reach, 3);
            assert!(actual[1].stat.valid);
            if age >= SEC {
                assert_eq!(actual[1].stat.t4, backup.t4);
                assert_eq!(actual[1].stat.offset, backup.offset);
                assert_eq!(actual[1].stat.delay, backup.delay);
                assert_eq!(actual[1].stat.disp, tail(1));
                assert_eq!(actual[1].stat.jitter, 0);
            } else {
                assert_eq!(
                    actual[1].stat,
                    Stat {
                        reach: 3,
                        disp: ((MAXDISP - 1) >> 1) + tail(2),
                        ..actual[0].stat.clone()
                    }
                );
            }
        }
    }
}

#[test]
fn filter_accepts_new_era_and_rejects_delayed_old_era_sample() {
    let before = Smp::new(2, 4 * MS as i64, 6 * MS, 0, u64::MAX - SEC / 2);
    let after = Smp::new(2, 2 * MS as i64, 4 * MS, 0, SEC / 2 - 1);
    let stale = Smp::new(2, -3 * MS as i64, MS, 0, before.t4 + SEC / 4);
    let events = [Ev::S(before), Ev::S(after.clone()), Ev::S(stale)];
    let actual = run(&events, false, |cycle| cycle % 61 > 42);
    let accepted = &actual[1].stat;
    assert!(accepted.valid);
    assert_eq!(
        (accepted.t4, accepted.offset, accepted.delay),
        (after.t4, after.offset, after.delay)
    );
    assert_eq!(accepted.jitter, 2 * MS);
    assert_eq!(accepted.disp, (64_425 >> 2) + tail(2));
    assert_eq!(
        actual[2].stat,
        Stat {
            reach: 7,
            ..accepted.clone()
        }
    );
}

#[test]
fn cold_step_releases_the_old_filter_epoch() {
    let before = 477u64;
    let after = 4_006_330_756u64;
    let old_offset = ((after - before) << 32) as i64;
    let events: Vec<_> = (0..20u64)
        .map(|i| {
            let (seconds, offset) = if i < 8 {
                (before + 64 * i, old_offset)
            } else {
                (after + 64 * (i - 8), 0)
            };
            let mut sample = Smp::new(0, offset, (80 - i) * MS, 0, seconds * SEC);
            sample.epoch = i >= 8;
            Ev::S(sample)
        })
        .collect();
    let reports = run(&events, true, |_| true);
    let first = &reports[8].stat;
    assert_eq!((first.reach, first.t4, first.offset), (1, after * SEC, 0));
    // The window now contains only measurements from the corrected clock.
    let last = &reports[19].stat;
    assert_eq!(last.t4, (after + 64 * 11) * SEC);
    assert_eq!(last.offset, 0);
}

#[test]
fn every_peer_discards_its_pre_step_window_under_backpressure() {
    // Fill each window with much better delays than the post-step samples.
    let mut history = Vec::new();
    for i in 0..8 {
        for peer in 0..4 {
            history.push(Ev::S(Smp::new(peer, -900_000, MS, 0, T0 + i * SEC)));
        }
    }
    let mut fresh = Vec::new();
    for i in 0..3 {
        for peer in [3, 0, 2, 1] {
            let mut s = Smp::new(peer, 500 + i as i64, (30 - i) * MS, MS, T0 - (8 - i) * SEC);
            s.epoch = true;
            s.stratum = peer + 1;
            s.ref_id = 0x1234_5670 + u32::from(peer);
            s.leap = peer % 3;
            fresh.push(Ev::S(s));
        }
        fresh.push(Ev::M(i as u8));
    }
    let expected = run(&fresh, true, |_| true);
    let start = history.len();
    history.extend(fresh);
    let actual = run(&history, false, |t| t % 257 >= 241);
    assert!(actual[..start].iter().all(|r| !r.epoch));
    for (i, (a, e)) in actual[start..].iter().zip(&expected).enumerate() {
        assert!(a.epoch, "stale epoch on post-step event {i}");
        assert_eq!(a.stat, e.stat, "post-step event {i}");
        if i < 4 {
            assert_eq!(a.stat.reach, 1);
            assert_eq!(a.stat.delay, 30 * MS);
        }
    }
}

#[test]
fn retained_best_delay_reports_lower_dispersion_as_window_fills() {
    let events: Vec<_> = (0..4)
        .map(|i| Ev::S(Smp::new(0, 0, (i + 1) * MS, 0, T0 + i * SEC)))
        .collect();
    let reports = run(&events, false, |_| true);
    assert!(reports[0].stat.disp > 3 * SEC / 2);
    assert!(reports[3].stat.disp < 3 * SEC / 2);
    assert!(reports.iter().all(|report| report.stat.t4 == T0));
}

#[test]
fn reachable_peer_recovers_with_fresh_statistics_after_eight_misses() {
    let former = Smp::new(1, -8 * MS as i64, MS, 1 << 20, T0);
    let continuing = Smp::new(2, 4 * MS as i64, 5 * MS, 0, T0 + SEC);
    let mut fresh = Smp::new(1, 3 * MS as i64, 12 * MS, 1 << 18, T0 + 20 * SEC);
    fresh.ref_id = 0x4e45_5721;
    fresh.stratum = 3;
    let mut events = vec![Ev::S(former), Ev::S(continuing.clone())];
    events.extend(std::iter::repeat_n(Ev::M(1), 8));
    events.push(Ev::S(fresh.clone()));
    events.push(Ev::M(2));
    let actual = run(&events, false, |cycle| cycle > 800 && cycle % 79 > 56);
    for missed in 1..8 {
        let stat = &actual[missed + 1].stat;
        assert!(stat.valid);
        assert_eq!(stat.reach, 1 << missed);
    }
    assert!(!actual[9].stat.valid);
    assert_eq!(actual[9].stat.reach, 0);
    let recovered = &actual[10].stat;
    assert!(recovered.valid);
    assert_eq!(
        (recovered.peer, recovered.reach, recovered.stratum),
        (1, 1, 3)
    );
    assert_eq!(
        (recovered.t4, recovered.offset, recovered.delay),
        (fresh.t4, fresh.offset, fresh.delay)
    );
    assert_eq!(recovered.ref_id, fresh.ref_id);
    assert_eq!(recovered.disp, (fresh.disp >> 1) + tail(1));
    assert_eq!(recovered.jitter, 0);
    assert_eq!(
        actual[11].stat,
        Stat {
            reach: 2,
            ..actual[1].stat.clone()
        }
    );
}

#[test]
fn worst_case_cycles_are_within_the_bound() {
    // 8 usable samples, each newer one better (accepted at every update), offsets
    // spread over hundreds of seconds so every squared difference is saturated and
    // the serial multiplier runs its full 37 steps.
    let mut evs = vec![];
    for k in 0..12u64 {
        let off = (k as i64) * 1000 * SEC as i64 * if k % 2 == 0 { 1 } else { -1 };
        evs.push(Ev::S(Smp::new(
            3,
            off,
            (100 - k) * MS,
            MAXDISP / 4,
            T0 + k * 16 * SEC,
        )));
    }
    let r = run(&evs, true, |_| true);
    let max = r.iter().map(|x| x.got - x.sent).max().unwrap();
    println!("worst-case event: {max} cycles (bound {MAX_EVENT_CYCLES})");
    assert!(max as u64 <= MAX_EVENT_CYCLES);
    assert!(
        max > 450,
        "the scenario should exercise the long path, got {max}"
    );
    assert_eq!(r[11].stat.jitter, MAXDISP);
}

#[test]
fn lowers_to_verilog() {
    let v = crate::cosim::generated("clock_filter", ClockFilter::verilog("clock_filter"));
    assert!(v.contains("module clock_filter"));
}
