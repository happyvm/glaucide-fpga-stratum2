// SPDX-License-Identifier: Apache-2.0
//! Cycle-by-cycle tests of the clock selection unit (T4.4): replay of the
//! Python reference vectors (`tools/golden/ntpclient/vectors/selection.txt`),
//! back-to-back events, stalled consumer, cycle count per event, lowering.
#[path = "support/cosim.rs"]
mod cosim;
use cosim::Running;
use ntp_fpga::ntp_types::{PeerStat, Selected};
use ntp_fpga::selection::{event_cycles, Selection, MAX_EVENT_CYCLES};
use txhdl::comp::{chan, signal, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

#[path = "support/ntp_rfc_selection.rs"]
mod rfc_selection;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
struct Stat {
    epoch: u16,
    peer: u64,
    valid: u64,
    offset: u64,
    delay: u64,
    disp: u64,
    jitter: u64,
    reach: u64,
    stratum: u64,
    leap: u64,
    ref_id: u64,
    root_delay: u64,
    root_disp: u64,
    t4: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
struct Sel {
    valid: u64,
    peer: u64,
    offset: u64,
    jitter: u64,
    root_dist: u64,
    stratum: u64,
    leap: u64,
    ref_id: u64,
    root_delay: u64,
    root_disp: u64,
    delay: u64,
    disp: u64,
    t4: u64,
}

struct Event {
    now: u64,
    stat: Stat,
    want: Sel,
}

struct Scenario {
    name: String,
    /// Enabled upstream slots (the unit's `n_en`, start-up majority F4).
    n_en: u64,
    events: Vec<Event>,
}

fn load() -> Vec<Scenario> {
    let path = concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../tools/golden/ntpclient/vectors/selection.txt"
    );
    let text = std::fs::read_to_string(path).unwrap();
    let mut out: Vec<Scenario> = vec![];
    let mut pending: Option<(u64, Stat)> = None;
    for line in text.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let w: Vec<&str> = line.split_whitespace().collect();
        let v: Vec<u64> = w[1..]
            .iter()
            .map(|x| u64::from_str_radix(x, 16).unwrap_or(0))
            .collect();
        match w[0] {
            "scenario" => out.push(Scenario {
                name: w[1].to_string(),
                n_en: w[2].parse().unwrap(),
                events: vec![],
            }),
            "stat" => {
                let s = Stat {
                    epoch: 0,
                    peer: v[1],
                    valid: v[2],
                    offset: v[3],
                    delay: v[4],
                    disp: v[5],
                    jitter: v[6],
                    reach: v[7],
                    stratum: v[8],
                    leap: v[9],
                    ref_id: v[10],
                    root_delay: v[11],
                    root_disp: v[12],
                    t4: v[13],
                };
                pending = Some((v[0], s));
            }
            "sel" => {
                let want = Sel {
                    valid: v[0],
                    peer: v[1],
                    offset: v[2],
                    jitter: v[3],
                    root_dist: v[4],
                    stratum: v[5],
                    leap: v[6],
                    ref_id: v[7],
                    root_delay: v[8],
                    root_disp: v[9],
                    delay: v[10],
                    disp: v[11],
                    t4: v[12],
                };
                let (now, stat) = pending.take().unwrap();
                out.last_mut()
                    .unwrap()
                    .events
                    .push(Event { now, stat, want });
            }
            _ => panic!("bad vector line {line}"),
        }
    }
    out
}

fn to_hw(s: &Stat) -> PeerStat {
    PeerStat {
        witness_valid: Bit::from_bool(s.valid != 0),
        witness_second: U::from((s.t4 >> 32) as u32),
        epoch: U::from(s.epoch),
        peer: U::<2>::from(s.peer),
        valid: Bit::from_bool(s.valid != 0),
        offset: U::<64>::from(s.offset),
        delay: U::<64>::from(s.delay),
        disp: U::<64>::from(s.disp),
        jitter: U::<64>::from(s.jitter),
        reach: U::<8>::from(s.reach),
        stratum: U::<8>::from(s.stratum),
        leap: U::<2>::from(s.leap),
        ref_id: U::<32>::from(s.ref_id),
        root_delay: U::<32>::from(s.root_delay),
        root_disp: U::<32>::from(s.root_disp),
        t4: U::<64>::from(s.t4),
    }
}

fn from_hw(s: &Selected) -> Sel {
    Sel {
        valid: s.valid.to_bool() as u64,
        peer: s.peer.raw() as u64,
        offset: s.offset.raw() as u64,
        jitter: s.jitter.raw() as u64,
        root_dist: s.root_dist.raw() as u64,
        stratum: s.stratum.raw() as u64,
        leap: s.leap.raw() as u64,
        ref_id: s.ref_id.raw() as u64,
        root_delay: s.root_delay.raw() as u64,
        root_disp: s.root_disp.raw() as u64,
        delay: s.delay.raw() as u64,
        disp: s.disp.raw() as u64,
        t4: s.t4.raw() as u64,
    }
}

/// One output: the Selected, the cycle its PeerStat was offered (sent into
/// the input channel) and the cycle it was received from the output channel.
struct Got {
    sel: Sel,
    step: (bool, bool, bool),
    sent: usize,
    recv: usize,
}

/// Channel overhead seen by the testbench: one cycle through the input
/// channel, one through the output channel.
const CHAN: usize = 2;

/// Drives the events through one fresh unit and returns one `Got` per event.
/// One at a time (`back_to_back` false): event i is offered `gap(i)` cycles
/// after output i - 1 is received, and `now` is event i's `now` from then
/// on. Back to back: every event is offered as soon as the input channel has
/// room; all events must then share one `now`. `take(t)`: the consumer is
/// ready in cycle t.
fn drive(
    n_en: u64,
    events: &[(u64, Stat)],
    back_to_back: bool,
    gap: impl Fn(usize) -> usize,
    take: impl Fn(usize) -> bool,
) -> Vec<Got> {
    if back_to_back {
        assert!(
            events.iter().all(|e| e.0 == events[0].0),
            "back to back needs one `now`"
        );
    }
    let (now_o, now) = signal::<U<64>, DefaultClock>();
    let (st_tx, st_rx) = chan::<PeerStat, DefaultClock>();
    let (sel_tx, sel_rx) = chan::<Selected, DefaultClock>();
    let mut dut = Selection::default();
    let n_en = tie::<U<3>, DefaultClock>(U::<3>::from(n_en as u8));
    let mut sim = Running::new(cosim::replay_run!(dut, (st_rx, now, n_en, peer_ids()), sel_tx));
    let mut out: Vec<Got> = vec![];
    let mut sent_at: Vec<usize> = vec![];
    let mut wait_until = gap(0);
    let limit = events.len() * 20_000 + 2000;
    let mut t = 0usize;
    while out.len() < events.len() {
        assert!(t < limit, "no output (deadlock)");
        let next = sent_at.len();
        now_o.set(U::<64>::from(events[out.len().min(events.len() - 1)].0));
        let can_offer =
            next < events.len() && t >= wait_until && (back_to_back || next == out.len());
        if can_offer && st_tx.ready().to_bool() {
            st_tx.send(to_hw(&events[next].1));
            sent_at.push(t);
        }
        if take(t) {
            if let Some(s) = sel_rx.recv() {
                let i = out.len();
                assert_eq!(s.epoch.raw() as u16, events[i].1.epoch, "selection {i}");
                out.push(Got {
                    sel: from_hw(&s),
                    step: (s.renewal_quorum.to_bool(), s.step_quorum.to_bool(), s.step_refresh.to_bool()),
                    sent: sent_at[i],
                    recv: t,
                });
                if !back_to_back {
                    wait_until = t + 1 + gap(out.len());
                }
            }
        }
        sim.cycle();
        t += 1;
    }
    // Nothing more comes out.
    for _ in 0..1000 {
        assert!(sel_rx.recv().is_none(), "an output without a PeerStat");
        sim.cycle();
    }
    out
}

fn events_of(s: &Scenario) -> Vec<(u64, Stat)> {
    s.events.iter().map(|e| (e.now, e.stat)).collect()
}

fn find<'a>(sc: &'a [Scenario], name: &str) -> &'a Scenario {
    sc.iter()
        .find(|s| s.name == name)
        .unwrap_or_else(|| panic!("scenario {name}"))
}

fn check(s: &Scenario, got: &[Got]) {
    assert_eq!(got.len(), s.events.len());
    for (i, e) in s.events.iter().enumerate() {
        assert_eq!(got[i].sel, e.want, "scenario {} event {}", s.name, i);
    }
}

fn always(_: usize) -> bool {
    true
}

#[test]
fn lowers_to_verilog() {
    let v = crate::cosim::generated("selection", Selection::verilog("selection"));
    assert!(v.contains("module selection"));
}

#[test]
fn reference_vectors() {
    let sc = load();
    assert!(sc.len() > 300);
    let mut n = 0;
    for s in &sc {
        let got = drive(s.n_en, &events_of(s), false, |_| 0, always);
        check(s, &got);
        for g in &got {
            let l = (g.recv - g.sent - CHAN) as u64;
            assert!(l <= MAX_EVENT_CYCLES, "{}: {} cycles", s.name, l);
        }
        n += got.len();
    }
    assert!(n > 1000);
}

/// The cycle count of an event depends only on the number of survivors, as
/// `event_cycles` says, and stays within `MAX_EVENT_CYCLES`.
#[test]
fn cycles_per_event() {
    let sc = load();
    // (scenario, survivors of the last event, 4 truechimers)
    let cases = [
        ("two_disagree", 0, false),
        ("leap3_only", 0, false),
        ("single", 1, false),
        ("two_agree", 2, false),
        ("four_one_false", 3, false),
        ("cluster_drop", 3, true),
        ("cluster_keep", 4, true),
        ("widest_spread4_keep", 4, true),
        // F4: the start-up majority is not met (2 truechimers of 4 enabled
        // slots): no selection, in the cycles of an event without one.
        ("startup_gate_fails", 0, false),
        ("startup_four_cluster", 3, true),
    ];
    let mut max = 0;
    for (name, n, tc4) in cases {
        let s = find(&sc, name);
        let got = drive(s.n_en, &events_of(s), false, |i| 3 * i, always);
        check(s, &got);
        let g = got.last().unwrap();
        let l = (g.recv - g.sent - CHAN) as u64;
        assert_eq!(l, event_cycles(n, tc4), "{name}");
        max = max.max(l);
    }
    assert_eq!(max, MAX_EVENT_CYCLES);
    assert_eq!(event_cycles(4, true), MAX_EVENT_CYCLES);
}

/// Events offered back to back (the next PeerStat waits in its channel while
/// the unit computes) and idle gaps of various lengths: the state (latest
/// PeerStat of each peer, previous system peer) is kept between events.
#[test]
fn back_to_back_and_gaps() {
    let sc = load();
    for name in [
        "interleave_same_now",
        "hysteresis_keep",
        "hysteresis_lost",
        "hysteresis_after_none",
        "four_one_false",
        "cluster_drop",
        "tie_identical",
        "three_one_false_first",
    ] {
        let s = match sc.iter().find(|s| s.name == name) {
            Some(s) => s,
            None => continue,
        };
        let evs = events_of(s);
        if evs.iter().all(|e| e.0 == evs[0].0) {
            let got = drive(s.n_en, &evs, true, |_| 0, always);
            check(s, &got);
            // Back to back: each event is taken right after the previous output.
            for w in got.windows(2) {
                assert!(w[1].recv > w[0].recv);
            }
        }
        let got = drive(s.n_en, &evs, false, |i| (i * 37) % 101, always);
        check(s, &got);
    }
    // Random scenarios (each event has its own `now`) with gaps.
    for s in sc.iter().filter(|s| s.name.starts_with("random_")).take(60) {
        let got = drive(s.n_en, &events_of(s), false, |i| (i * 13) % 7, always);
        check(s, &got);
    }
}

/// A stalled consumer: the Selected waits, nothing is lost or duplicated, and
/// no new PeerStat is taken meanwhile.
#[test]
fn stalled_consumer() {
    let sc = load();
    for name in ["four_one_false", "hysteresis_switch_far", "cluster_keep"] {
        let s = find(&sc, name);
        let evs = events_of(s);
        // Ready one cycle in 97, and never during a long first stall.
        let got = drive(s.n_en, &evs, true, |_| 0, |t| t > 3000 && t % 97 == 0);
        check(s, &got);
        let got = drive(s.n_en, &evs, false, |_| 0, |t| t % 5 == 4);
        check(s, &got);
    }
    // Explicitly: the output channel buffers two Selected; with it full and
    // the consumer stalled, the unit holds the third in its OUT state and the
    // fourth PeerStat stays in its channel (nothing overwritten).
    let s = find(&sc, "four_one_false");
    let (now_o, now) = signal::<U<64>, DefaultClock>();
    let (st_tx, st_rx) = chan::<PeerStat, DefaultClock>();
    let (sel_tx, sel_rx) = chan::<Selected, DefaultClock>();
    let mut dut = Selection::default();
    let state = dut.st;
    let n_en = tie::<U<3>, DefaultClock>(U::<3>::from(1u8));
    let mut sim = Running::new(cosim::replay_run!(dut, (st_rx, now, n_en, peer_ids()), sel_tx));
    now_o.set(U::<64>::from(s.events[0].now));
    let mut sent = 0;
    for _ in 0..5000 {
        if sent < 4 && st_tx.ready().to_bool() {
            st_tx.send(to_hw(&s.events[sent].stat));
            sent += 1;
        }
        sim.cycle();
    }
    assert_eq!(sent, 4);
    assert_eq!(state.get().raw(), 16, "the unit waits in OUT");
    let mut got = vec![];
    for _ in 0..5000 {
        if let Some(x) = sel_rx.recv() {
            got.push(from_hw(&x));
        }
        sim.cycle();
    }
    assert_eq!(got.len(), 4);
    for (i, g) in got.iter().enumerate() {
        assert_eq!(*g, s.events[i].want, "event {i}");
    }
    assert_eq!(state.get().raw(), 0, "idle again");
}

/// Extremes of the ranges, through the reference vectors: offsets of
/// ±2^31 s, the MAXDIST boundary, saturating distances, survivors 3 s apart.
#[test]
fn extremes() {
    let sc = load();
    let last = |name: &str| {
        let s = find(&sc, name);
        let got = drive(s.n_en, &events_of(s), false, |_| 0, always);
        check(s, &got);
        got.last().unwrap().sel
    };
    let maxdist = 3u64 << 31;
    let a = last("maxdist_minus_1");
    assert_eq!((a.valid, a.root_dist), (1, maxdist - 1));
    assert_eq!(last("maxdist_exact").valid, 0);
    let a = last("offset_max");
    assert_eq!((a.valid, a.offset), (1, i64::MAX as u64));
    let a = last("offset_min");
    assert_eq!((a.valid, a.offset), (1, i64::MIN as u64));
    assert_eq!(last("offset_extremes").valid, 0);
    assert_eq!(last("offset_near_max_pair").valid, 1);
    assert_eq!(last("offset_near_min_three").valid, 1);
    assert_eq!(last("huge_delay").valid, 0);
    assert_eq!(last("age_clamp").valid, 0);
    for name in ["widest_spread3", "widest_spread4", "widest_spread4_keep"] {
        assert_eq!(last(name).valid, 1, "{name}");
    }
}

/// A falseticker does not influence the result: the third event of
/// `three_one_false` adds a peer far away, and the Selected is the one of the
/// two agreeing peers alone (second event).
#[test]
fn falseticker_ignored() {
    let sc = load();
    let s = find(&sc, "three_one_false");
    let got = drive(s.n_en, &events_of(s), false, |_| 0, always);
    check(s, &got);
    assert_eq!(got[2].sel.valid, 1);
    assert_eq!(got[2].sel, got[1].sel);
}

/// Security finding F4: until the first valid selection a majority of the
/// enabled slots (`n_en / 2 + 1` truechimers) is required. One liar of two
/// enabled slots never produces a selection (no start-up step); two of four
/// are not enough, three are; once a selection has been made, one peer
/// alone is accepted again. One enabled slot: the single source decides
/// (residual risk).
#[test]
fn startup_majority() {
    let sc = load();
    let valid = |name: &str| -> Vec<u64> {
        let s = find(&sc, name);
        let got = drive(s.n_en, &events_of(s), false, |_| 0, always);
        check(s, &got);
        got.iter().map(|g| g.sel.valid).collect()
    };
    assert_eq!(valid("startup_one_enabled"), vec![1]);
    assert_eq!(valid("startup_two_one_lies"), vec![0, 0, 0]);
    assert_eq!(valid("startup_two_need_both"), vec![0, 1, 1, 1]);
    assert_eq!(valid("startup_three"), vec![0, 0, 1]);
    assert_eq!(valid("startup_four"), vec![0, 0, 1, 1, 1, 1, 1]);
    assert_eq!(valid("startup_four_falseticker"), vec![0, 0, 0, 1]);
    assert_eq!(valid("startup_seven"), vec![0, 0, 0, 1]);
    // The same events with one enabled slot: selected at once.
    let s = find(&sc, "startup_two_need_both");
    let got = drive(1, &events_of(s), false, |_| 0, always);
    assert_eq!(got[0].sel.valid, 1);
}

#[test]
fn four_sources_isolate_a_transient_1739_ms_error_in_any_arrival_order() {
    // Model the transient seen by the lab observer, including the anomalous
    // peer's ~102 ms root dispersion. Exercise either sign of the clock error.
    const SEC: u64 = 1 << 32;
    const NOW: u64 = 100 * SEC;
    let make_peer = |peer: u64| Stat {
        peer,
        valid: 1,
        reach: 1,
        stratum: 1,
        ref_id: 0x4750_5300 + peer,
        delay: 12 * SEC / 1000,
        t4: NOW,
        ..Stat::default()
    };
    let orders = [
        [0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0],
    ];
    for bad in 0..4 {
        let healthy: Vec<_> = (0..4).filter(|&p| p != bad).map(make_peer).collect();
        for (position, order) in (0..4).flat_map(|p| orders.map(|o| (p, o))) {
            for sign in [-1i64, 1] {
                let mut outlier = make_peer(bad);
                outlier.offset = (sign * 1739 * SEC as i64 / 1000) as u64;
                outlier.root_disp = 102 * (1 << 16) / 1000;
                let mut inputs: Vec<_> = order.iter().map(|&i| healthy[i]).collect();
                inputs.insert(position, outlier);
                // Once the three agreeing peers have selected a clock,
                // the outlier recovers and becomes the only reachable peer.
                inputs.push(make_peer(bad));
                for peer in (0..4).filter(|&p| p != bad) {
                    inputs.push(Stat { reach: 0, ..make_peer(peer) });
                }
                let events: Vec<_> = inputs.into_iter().map(|s| (NOW, s)).collect();
                let got = drive(4, &events, true, |_| 0, |t| t % 41 > 29);
                for (i, event) in got[..4].iter().enumerate() {
                    let good = i + 1 - usize::from(i >= position);
                    assert_eq!(event.sel.valid, u64::from(good >= 3));
                    if event.sel.valid != 0 {
                        assert_ne!(event.sel.peer, bad);
                        assert_eq!(event.sel.offset, 0);
                        assert_eq!(event.sel.ref_id, make_peer(event.sel.peer).ref_id);
                    }
                }
                assert!(got[4..].iter().all(|event| event.sel.valid == 1));
                let recovered = got.last().unwrap().sel;
                assert_eq!((recovered.peer, recovered.offset, recovered.root_disp), (bad, 0, 0));
            }
        }
    }
}

#[test]
fn each_clock_step_requires_a_fresh_majority_even_under_output_stalls() {
    const NOW: u64 = 200 << 32;
    let mut events = Vec::new();
    // Include two and four missed steps and a change of bit 14 alone.
    for (era, epoch) in [0, 1, 2, 4, 8, 0x4008, 0x7fff].into_iter().enumerate() {
        for peer in [3, 0, 2, 1] {
            events.push((NOW, Stat {
                epoch,
                peer,
                valid: 1,
                reach: 1,
                stratum: 1,
                delay: 1 << 25,
                ref_id: 0x1000 * (era as u64 + 1) + peer,
                t4: NOW,
                ..Stat::default()
            }));
        }
    }
    let got = drive(4, &events, true, |_| 0, |t| t > 2500 && t % 103 == 0);
    for (i, event) in got.iter().enumerate() {
        if i % 4 < 2 {
            assert_eq!(event.sel, Sel::default(), "old majority reused at event {i}");
        } else {
            assert_eq!(event.sel.valid, 1);
            assert_eq!(event.sel.ref_id, 0x1000 * (i as u64 / 4 + 1) + event.sel.peer);
        }
    }
}

#[test]
fn generation_selection_ignores_regressions_and_recovers_from_exhaustion_on_reset() {
    const NOW: u64 = 200 << 32;
    let (tx, stats) = chan::<PeerStat, DefaultClock>();
    let (selected, rx) = chan::<Selected, DefaultClock>();
    let mut dut = Selection::default();
    let inputs = (stats, tie(U::<64>::from(NOW)), tie(U::<3>::from(4u8)), peer_ids());
    let mut sim = Running::new(cosim::replay_run!(dut, inputs, selected));
    let good = |epoch, peer| Stat {
        epoch,
        peer,
        valid: 1,
        reach: 1,
        stratum: 1,
        delay: 1 << 25,
        t4: NOW,
        ..Stat::default()
    };
    let mut run = |events: &[Stat], reset: bool| {
        if reset {
            txhdl::comp::set_reset(true);
            sim.cycle();
            txhdl::comp::set_reset(false);
        }
        let mut sent = 0;
        let mut got = Vec::new();
        for t in 0..(events.len() + 1) * (MAX_EVENT_CYCLES as usize + 100) {
            if sent < events.len() && tx.ready().to_bool() {
                tx.send(to_hw(&events[sent]));
                sent += 1;
            }
            if t % 83 == 0 {
                if let Some(s) = rx.recv() {
                    got.push((s.epoch.raw() as u16, s.valid.to_bool()));
                }
            }
            sim.cycle();
        }
        assert_eq!(sent, events.len());
        got
    };
    let before = [
        good(5, 0), good(5, 1), good(5, 2),
        // A delayed miss from generation 1 must neither remove peer 0
        // nor restart the majority gate when peer 2 drops out.
        Stat { epoch: 1, peer: 0, ..Stat::default() },
        Stat { epoch: 5, peer: 2, ..Stat::default() },
        // Even four agreeing peers cannot synchronize an exhausted clock.
        good(0x8000, 0), good(0x8000, 1), good(0x8000, 2), good(0x8000, 3),
        good(5, 2),
    ];
    assert_eq!(
        run(&before, false),
        [
            (5, false), (5, false), (5, true), (5, true),
            (0x8000, false), (0x8000, false), (0x8000, false), (0x8000, false),
        ]
    );
    assert_eq!(
        run(&[good(0, 0), good(0, 1), good(0, 2)], true),
        [(0, false), (0, false), (0, true)]
    );
}

#[test]
fn rfc5905_s11_2_1_age_alone_can_disqualify_the_incumbent_across_an_era() {
    // Both peers agree. At one second of age the incumbent crosses the
    // board's 1.5 s cutoff exactly. Only the backup is reporting updates.
    const SECOND: u64 = 1 << 32;
    const LIMIT: u64 = 3 << 31;
    const FIRST: u64 = u64::MAX - SECOND / 2;
    let primary = Stat {
        valid: 1,
        reach: 0x80,
        stratum: 1,
        ref_id: 0x0102_0304,
        delay: SECOND / 4,
        disp: LIMIT - SECOND / 8 - 256 - 64_425,
        t4: FIRST,
        ..Stat::default()
    };
    let backup = |now| Stat {
        peer: 1,
        reach: 1,
        stratum: 3,
        ref_id: 0x0506_0708,
        disp: 0,
        t4: now,
        ..primary
    };
    let at = FIRST.wrapping_add(SECOND);
    let events = [
        (FIRST, primary),
        (FIRST, backup(FIRST)),
        (at - 1, backup(at - 1)),
        (at, backup(at)),
        (
            at + 1,
            Stat {
                t4: at + 1,
                ..primary
            },
        ),
    ];
    let got = drive(2, &events, false, |i| i * 7, |t| t % 73 > 51);
    assert_eq!(got[0].sel, Sel::default());
    for (out, (peer, distance)) in got[1..].iter().zip([
        (0, LIMIT - 64_425),
        (0, LIMIT - 1),
        (1, SECOND / 8 + 256),
        (0, LIMIT - 64_425),
    ]) {
        assert_eq!(
            (out.sel.valid, out.sel.peer, out.sel.root_dist),
            (1, peer, distance)
        );
        assert_eq!(
            out.sel.ref_id,
            if peer == 0 {
                primary.ref_id
            } else {
                backup(at).ref_id
            }
        );
    }
}

#[test]
fn rfc5905_s11_2_1_root_distance_rounding_and_saturation_never_revive_a_bad_source() {
    // Appendix A.5.5.2. Use u128 throughout the reference calculation.
    // MINDISP, the precision contribution and strict cutoff are FPGA policy.
    const NOW: u64 = 1 << 32;
    let base = Stat {
        valid: 1,
        reach: 1,
        stratum: 1,
        ref_id: 0x0102_0304,
        t4: NOW,
        ..Stat::default()
    };
    let mut cases = Vec::new();
    for delay in [0, 42_949_672, 42_949_673, 42_949_674, 42_949_675, 1 << 30] {
        for root_delay in [0, 1, 0x1000, 0x3_ffff, 0x4_0000, u32::MAX as u64] {
            for age in [0, 0xffff, 0x10000, 0x20000, (1 << 32) + 77_777] {
                cases.push(Stat {
                    delay,
                    root_delay,
                    root_disp: 0x0123,
                    disp: 127,
                    jitter: 511,
                    t4: NOW.wrapping_sub(age),
                    ..base
                });
            }
        }
    }
    for bit in 0..64 {
        let value = 1u64 << bit;
        cases.extend([
            Stat {
                delay: value,
                ..base
            },
            Stat {
                disp: value,
                ..base
            },
            Stat {
                jitter: value,
                ..base
            },
        ]);
        if bit < 32 {
            cases.push(Stat {
                root_disp: value,
                ..base
            });
        }
    }
    cases.extend([
        Stat {
            delay: u64::MAX,
            disp: u64::MAX,
            jitter: u64::MAX,
            ..base
        },
        base,
    ]);
    let events: Vec<_> = cases.iter().map(|&s| (NOW, s)).collect();
    let got = drive(1, &events, true, |_| 0, |t| t % 47 > 17);
    for (s, out) in cases.into_iter().zip(got) {
        let delay = (i128::from(s.root_delay as i32) << 16) + i128::from(s.delay);
        let age = u128::from(NOW.wrapping_sub(s.t4));
        let distance = delay.max(42_949_673) as u128 / 2
            + (u128::from(s.root_disp) << 16)
            + u128::from(s.disp)
            + u128::from(s.jitter)
            + (age / 65_536 * 64_425) / 65_536
            + 256;
        if distance >= 3 << 31 {
            assert_eq!(
                out.sel,
                Sel::default(),
                "distance overflow or stale selection: {s:?}"
            );
        } else {
            assert_eq!(
                (out.sel.valid, out.sel.root_dist),
                (1, distance as u64),
                "{s:?}"
            );
            assert_eq!((out.sel.delay, out.sel.jitter), (s.delay, s.jitter));
        }
    }
}

#[test]
fn rfc5905_s11_2_1_each_distance_term_can_cross_the_strict_cutoff() {
    const SECOND: u64 = 1 << 32;
    const NOW: u64 = 2 * SECOND;
    const LIMIT: u64 = 3 << 31;
    const PHI_ONE_SECOND: u64 = 64_425;

    // Root delay is negative: −1 unit of 16.16. The exact combined
    // distance is initially one 32.32 tick below the FPGA cutoff.
    let base = Stat {
        valid: 1,
        reach: 1,
        stratum: 1,
        t4: NOW,
        delay: SECOND,
        root_delay: u64::from(u32::MAX),
        root_disp: 0x2000,
        jitter: 511,
        disp: LIMIT - 1 - (SECOND - 65_536) / 2 - (0x2000 << 16) - 511 - 256,
        ..Stat::default()
    };
    let changes = [
        ("round-trip delay", 1, Stat { delay: SECOND + 2, ..base }),
        ("local dispersion", 1, Stat { disp: base.disp + 1, ..base }),
        ("jitter", 1, Stat { jitter: base.jitter + 1, ..base }),
        ("age", PHI_ONE_SECOND, Stat { t4: NOW - SECOND, ..base }),
        ("root delay", 32_768, Stat { root_delay: 0, ..base }),
        ("root dispersion", 65_536, Stat { root_disp: base.root_disp + 1, ..base }),
    ];
    for (term, delta, mut at_limit) in changes {
        let below = Stat { disp: base.disp - (delta - 1), ..base };
        at_limit.disp -= delta - 1;
        let above = Stat { disp: at_limit.disp + 1, ..at_limit };
        let events = [(NOW, below), (NOW, at_limit), (NOW, above), (NOW, base)];
        let got = drive(1, &events, true, |_| 0, |tick| tick % 47 > 17);
        assert_eq!((got[0].sel.valid, got[0].sel.root_dist), (1, LIMIT - delta), "{term}");
        assert_eq!(got[1].sel, Sel::default(), "{term} at the cutoff");
        assert_eq!(got[2].sel, Sel::default(), "{term} above the cutoff");
        assert_eq!((got[3].sel.valid, got[3].sel.root_dist), (1, LIMIT - 1), "{term} recovery");
    }
}

#[test]
fn rfc5905_s11_2_1_alarm_and_unreachable_sources_cannot_count_towards_startup() {
    const NOW: u64 = 70 << 32;
    let source = Stat {
        valid: 1,
        reach: 1,
        stratum: 2,
        delay: 1 << 26,
        t4: NOW,
        ..Stat::default()
    };
    for p in 0..4 {
        let third = Stat {
            peer: p,
            stratum: 1,
            ..source
        };
        let events = [
            Stat {
                peer: (p + 1) % 4,
                ..source
            },
            Stat {
                peer: (p + 2) % 4,
                ..source
            },
            Stat { leap: 3, ..third },
            Stat {
                stratum: 0,
                ..third
            },
            Stat {
                stratum: 16,
                ..third
            },
            Stat {
                stratum: 255,
                ..third
            },
            Stat { valid: 0, ..third },
            Stat { reach: 0, ..third },
            Stat {
                leap: 1,
                reach: 0x80,
                ..third
            },
            Stat { leap: 2, ..third },
            Stat { leap: 3, ..third },
        ]
        .map(|s| (NOW, s));
        let got = drive(4, &events, true, |_| 0, |t| t % 91 >= 63);
        assert!(got[..8].iter().all(|o| o.sel == Sel::default()));
        for i in [8, 9] {
            assert_eq!(
                (got[i].sel.valid, got[i].sel.peer, got[i].sel.leap),
                (1, p, 0)
            );
        }
        // After the initial quorum the two remaining usable peers suffice.
        assert_eq!(
            (got[10].sel.valid, got[10].sel.stratum, got[10].sel.leap),
            (1, 2, 0)
        );
        assert_ne!(got[10].sel.peer, p);
    }
}

#[test]
fn rfc8633_a4_leap_vote_requires_a_majority_of_configured_sources() {
    const NOW: u64 = 70 << 32;
    let source = Stat {
        valid: 1,
        reach: 1,
        stratum: 1,
        delay: 1 << 26,
        jitter: 1 << 12,
        t4: NOW,
        ..Stat::default()
    };
    for warning in [1, 2] {
        let lone = Stat { leap: warning, ..source };
        assert_eq!(drive(1, &[(NOW, lone)], false, |_| 0, |_| true)[0].sel.leap, 0);
        let other = 3 - warning;
        let events = [
            lone,
            Stat { peer: 1, leap: warning, ..source },
            Stat { peer: 2, leap: other, ..source },
            Stat { peer: 3, leap: other, ..source },
            Stat { peer: 2, leap: warning, ..source },
            Stat { peer: 2, leap: warning, reach: 0, ..source },
            Stat { peer: 2, leap: warning, offset: 10 << 32, ..source },
            Stat { peer: 2, leap: warning, ..source },
            Stat { peer: 3, leap: warning, ..source },
        ].map(|stat| (NOW, stat));
        let got = drive(4, &events, true, |_| 0, |tick| tick % 61 > 12);
        assert!(got[2..].iter().all(|result| result.sel.valid == 1));
        assert_eq!(got.into_iter().map(|result| result.sel.leap).collect::<Vec<_>>(),
            [0, 0, 0, 0, warning, 0, 0, warning, warning]);
    }
}

#[test]
fn one_poll_round_can_temporarily_lose_a_majority_before_recovering() {
    const NOW: u64 = 350 << 32;
    const OFFSET: u64 = (1u64 << 32) / 50; // 20 ms, below the servo step threshold.
    let stat = |peer, offset| (NOW, Stat {
        peer, valid: 1, reach: 255, stratum: 1,
        delay: 1 << 22, offset, t4: NOW, ..Stat::default()
    });
    let mut events: Vec<_> = (0..4).map(|p| stat(p, OFFSET.wrapping_neg())).collect();
    events.extend((0..4).map(|p| stat(p, OFFSET)));
    let output = drive(4, &events, true, |_| 0, |_| true);
    assert_eq!(output[3].sel.valid, 1);
    assert_eq!(output[4].sel.valid, 1);
    assert_eq!(output[5].sel, Sel::default());
    assert_eq!(output[6].sel.valid, 1);
    assert_eq!(output[7].sel.valid, 1);
}

#[test]
fn rfc5905_s11_2_1_two_disjoint_pairs_cannot_retain_an_old_majority() {
    const NOW: u64 = 350 << 32;
    // Exercise every partition into two disjoint pairs, both at startup
    // and after lock. Neither side alone is a strict majority of four.
    for pair in [0b0011u8, 0b0101, 0b0110, 0b1001, 0b1010, 0b1100] {
        let peer = |p: u64, positive: bool| {
            (
                NOW,
                Stat {
                    peer: p,
                    valid: 1,
                    reach: 1,
                    stratum: 1,
                    delay: 1 << 26,
                    offset: if positive {
                        1 << 30
                    } else {
                        (1u64 << 30).wrapping_neg()
                    },
                    t4: NOW,
                    ..Stat::default()
                },
            )
        };
        let mut events: Vec<_> = (0..4).map(|p| peer(p, pair & (1 << p) != 0)).collect();
        let changed = u64::from(pair.trailing_zeros());
        events.push(peer(changed, false)); // 3:1
        events.push(peer(changed, true)); // 2:2
        events.push(peer(u64::from(pair.trailing_ones()), true)); // 1:3
        let output = drive(4, &events, true, |_| 0, |t| t % 67 >= 45);
        assert!(output[..4].iter().all(|e| e.sel.valid == 0));
        assert_eq!(
            (output[4].sel.valid, output[4].sel.offset as i64),
            (1, -(1 << 30))
        );
        assert_eq!(output[5].sel, Sel::default(), "partition {pair:04b}");
        assert_eq!((output[6].sel.valid, output[6].sel.offset), (1, 1 << 30));
    }
}

#[test]
fn rfc5905_s11_2_2_cluster_stops_strictly_below_minimum_peer_jitter() {
    const NOW: u64 = 500 << 32;
    const JITTER: u64 = 4001;
    // All four uncertainty intervals overlap. For offsets [0,0,0,d]
    // the largest selection jitter is exactly |d|. Give that peer the
    // best stratum so membership is observable via the selected ID.
    for outlier in 0..4 {
        for delta in [JITTER - 1, JITTER, JITTER + 1] {
            let events: Vec<_> = (0..4)
                .map(|p| {
                    (
                        NOW,
                        Stat {
                            peer: p,
                            valid: 1,
                            reach: 1,
                            stratum: if p == outlier { 1 } else { 2 },
                            delay: 1 << 26,
                            jitter: JITTER,
                            offset: if p == outlier { delta } else { 0 },
                            t4: NOW,
                            ..Stat::default()
                        },
                    )
                })
                .collect();
            let output = drive(4, &events, true, |_| 0, always);
            let chosen = output[3].sel;
            assert_eq!(chosen.valid, 1);
            if delta < JITTER {
                assert_eq!((chosen.peer, chosen.offset), (outlier, delta / 4));
            } else {
                assert_ne!(chosen.peer, outlier);
                assert_eq!((chosen.offset, chosen.jitter), (0, JITTER));
            }
        }
    }
}

#[test]
fn rfc5905_s11_2_3_combination_uses_inverse_root_distance_with_both_offset_signs() {
    const NOW: u64 = 50 << 32;
    const UNIT: i64 = 100_000;
    // Make the three root distances exact powers of two. Removing the
    // 256-tick precision term from half the delay gives weights 4:2:1.
    for sign in [-1, 1] {
        for order in [[0usize, 1, 2], [1, 2, 0], [2, 0, 1]] {
            let events: Vec<_> = order
                .into_iter()
                .map(|p| {
                    (
                        NOW,
                        Stat {
                            peer: p as u64,
                            valid: 1,
                            reach: 1,
                            stratum: if p == 0 { 1 } else { 2 },
                            delay: 2 * ((1u64 << (26 + p)) - 256),
                            offset: ([0, 7, -7][p] * UNIT * sign) as u64,
                            t4: NOW,
                            ..Stat::default()
                        },
                    )
                })
                .collect();
            let output = drive(3, &events, true, |_| 0, always);
            let chosen = output[2].sel;
            assert_eq!(
                (chosen.valid, chosen.peer, chosen.root_dist),
                (1, 0, 1 << 26)
            );
            // (4*0 + 2*7 - 7)/7 = 1. Mean squared distance from peer 0
            // is (2*49 + 49)/7 = 21 square units.
            assert_eq!(chosen.offset as i64, UNIT * sign);
            assert_eq!(chosen.jitter, (21 * UNIT as u64 * UNIT as u64).isqrt());
        }
    }
}

// RFC 5905 A.5.5.3. A secondary synchronized to the current system
// peer must not count as another independent estimate of the offset.
const PEER_IDS: [u32; 4] = [0xc000_0263, 0xb70a_6091, 0xc633_6404, 0xcb00_7107];

fn peer_ids() -> txhdl::comp::In<U<128>, DefaultClock> {
    let ids = PEER_IDS
        .into_iter()
        .rev()
        .fold(0u128, |v, id| (v << 32) | u128::from(id));
    tie(U::new(ids))
}

#[test]
fn refid_cycles_and_their_followers_cannot_vote_even_without_an_incumbent() {
    for size in 2..=4 {
        for first in 0..4 {
            let rows = [0, 1, 2, 3].map(|i| {
                let parent = if i < size { (i + 1) % size } else { i - 1 };
                Stat {
                    peer: i as u64,
                    valid: 1,
                    reach: 255,
                    stratum: 2,
                    jitter: 1,
                    ref_id: u64::from(PEER_IDS[parent]),
                    ..Stat::default()
                }
            });
            let mut events: Vec<_> = (0..4).map(|k| (0, rows[(first + k) % 4])).collect();
            // Identical bytes have a different meaning in a primary. The
            // old dependents must not vote until they report again, in
            // parent-first order. The longest safe path has three edges.
            events.push((0, Stat { stratum: 1, ..rows[0] }));
            for i in (1..size).rev().chain(size..4) {
                events.push((0, rows[i]));
            }
            // Re-close the loop with an incumbent, then after a failed vote.
            events.push((0, rows[0]));
            events.push((0, rows[0]));
            let out = drive(4, &events, true, |_| 0, |tick| tick % 5 == 0);
            for (event, got) in out.iter().enumerate() {
                assert_eq!(
                    got.sel.valid,
                    u64::from(matches!(event, 6 | 7)),
                    "cycle={size}, first={first}, event={event}"
                );
            }
        }
    }
}

#[test]
fn rfc5905_s11_2_1_secondary_of_the_current_peer_cannot_bias_the_combination() {
    const NOW: u64 = 10 << 32;
    for (i, id) in PEER_IDS.into_iter().enumerate() {
        let primary = Stat {
            peer: i as u64,
            valid: 1,
            reach: 1,
            stratum: 1,
            delay: 1 << 29,
            t4: NOW,
            ..Stat::default()
        };
        let dependent = Stat {
            peer: (primary.peer + 1) % 4,
            stratum: 2,
            ref_id: u64::from(id),
            offset: 2_000_000,
            ..primary
        };
        let independent = Stat {
            ref_id: u64::from(id ^ 1),
            ..dependent
        };
        let events = [primary, dependent, independent, dependent].map(|s| (NOW, s));
        let out = drive(1, &events, true, |_| 0, |tick| tick % 5 == 0);
        for g in &out {
            assert_eq!((g.sel.valid, g.sel.peer), (1, primary.peer));
        }
        assert_eq!(out[1].sel.offset, 0, "source {i} was counted twice");
        assert_eq!(out[2].sel.offset, 1_000_000);
        assert_eq!(out[3].sel.offset, 0);
    }
}

#[test]
fn rfc5905_s11_2_1_refid_of_a_primary_is_a_clock_code() {
    let p = Stat {
        valid: 1,
        reach: 1,
        stratum: 1,
        delay: 1 << 29,
        ..Stat::default()
    };
    let q = Stat {
        peer: 1,
        ref_id: PEER_IDS[0] as u64,
        offset: 2_000_000,
        ..p
    };
    let out = drive(1, &[(0, p), (0, q)], true, |_| 0, always);
    assert_eq!(out[1].sel.offset, 1_000_000);
}

#[test]
fn rfc5905_s11_2_1_dependency_is_rechecked_when_the_system_peer_changes() {
    let a = Stat {
        valid: 1,
        reach: 1,
        stratum: 1,
        delay: 1 << 29,
        ..Stat::default()
    };
    let b = Stat {
        peer: 1,
        stratum: 2,
        ref_id: PEER_IDS[0] as u64,
        offset: 2_000_000,
        ..a
    };
    let c = Stat { peer: 2, delay: 1 << 26, ..a };
    let ev = [a, b, c, c, Stat { epoch: 1, ..b }].map(|s| (0, s));
    let out = drive(1, &ev, true, |_| 0, always);
    assert_eq!(out[1].sel.offset, 0);
    assert_eq!((out[2].sel.peer, out[2].sel.offset), (2, 0));
    // No new B sample. B is independent of C and now contributes again.
    assert_eq!(out[3].sel.peer, 2);
    assert!(out[3].sel.offset > 0 && out[3].sel.offset < b.offset);
    assert_eq!((out[4].sel.peer, out[4].sel.offset), (1, b.offset));
}

#[test]
fn peer_switches_one_unit_past_hysteresis_threshold() {
    const NOW: u64 = 10 << 32;
    const DELAY: u64 = 1 << 29;
    const DISTANCE: u64 = DELAY / 2 + 256;
    let incumbent = Stat {
        peer: 0,
        valid: 1,
        reach: 1,
        stratum: 2,
        delay: DELAY,
        t4: NOW,
        ..Stat::default()
    };
    let challenger = Stat {
        peer: 1,
        ..incumbent
    };
    let at_threshold = Stat {
        disp: 2 * DISTANCE,
        ..incumbent
    };
    let beyond = Stat {
        disp: 2 * DISTANCE + 1,
        ..incumbent
    };
    let events = [incumbent, challenger, at_threshold, beyond, incumbent].map(|s| (NOW, s));
    let got = drive(2, &events, true, |_| 0, |cycle| cycle > 2400);
    let selected: Vec<_> = got
        .iter()
        .map(|g| (g.sel.valid, g.sel.peer, g.sel.root_dist))
        .collect();
    assert_eq!(selected[0].0, 0, "startup needs both sources");
    assert_eq!(
        selected[1..],
        [
            (1, 0, DISTANCE),
            (1, 0, 3 * DISTANCE),
            (1, 1, DISTANCE),
            (1, 1, DISTANCE)
        ]
    );
}

#[test]
fn selected_metadata_stays_with_the_winning_peer_under_backpressure() {
    const NOW: u64 = 20 << 32;
    let rows = [0, 1, 2, 3].map(|peer| Stat {
        peer,
        valid: 1,
        reach: 1,
        stratum: 2 + peer,
        delay: (1 << 29) + peer,
        disp: 100 + peer,
        jitter: 1000,
        ref_id: 0x5445_5300 + peer,
        root_delay: 1000 + peer,
        root_disp: 2000 + peer,
        t4: NOW - (peer << 32),
        ..Stat::default()
    });
    // Load in reverse order, then lose the best peer one by one.
    // The third output must wait with a full result channel.
    let lost = |s: Stat| Stat { reach: 0, ..s };
    let events = [
        rows[3], rows[2], rows[1], rows[0], lost(rows[0]), lost(rows[1]),
        lost(rows[2]), lost(rows[3]),
    ].map(|s| (NOW, s));
    let got = drive(4, &events, true, |_| 0, |t| t > 3000 && t % 401 == 0);
    for (g, expected) in got.iter().zip([None, None, Some(1), Some(0), Some(1), Some(2), Some(3), None]) {
        let s = g.sel;
        if let Some(i) = expected {
            let r = rows[i];
            assert_eq!((s.valid, s.peer), (1, r.peer));
            assert_eq!((s.ref_id, s.root_delay, s.root_disp), (r.ref_id, r.root_delay, r.root_disp));
            assert_eq!((s.delay, s.disp, s.t4), (r.delay, r.disp, r.t4));
        } else {
            assert_eq!(s, Sel::default());
        }
    }
}

#[test]
fn selection_fails_over_then_recovers_with_one_source() {
    const NOW: u64 = 20 << 32;
    let primary = Stat {
        peer: 0,
        valid: 1,
        reach: 1,
        stratum: 2,
        delay: 1 << 29,
        ref_id: 0x5052_494d,
        t4: NOW,
        ..Stat::default()
    };
    let backup = Stat {
        peer: 1,
        stratum: 3,
        ref_id: 0x4241_434b,
        ..primary
    };
    let lost = |stat: Stat| Stat { reach: 0, ..stat };
    let events = [
        primary,
        backup,
        lost(primary),
        lost(backup),
        backup,
        primary,
    ]
    .map(|s| (NOW, s));
    let got = drive(2, &events, true, |_| 0, |cycle| cycle % 79 > 57);
    for (result, expected) in got.iter().zip([
        None,
        Some(primary),
        Some(backup),
        None,
        Some(backup),
        Some(primary),
    ]) {
        if let Some(peer) = expected {
            assert_eq!(result.sel.valid, 1);
            assert_eq!(result.sel.peer, peer.peer);
            assert_eq!(result.sel.stratum, peer.stratum);
            assert_eq!(result.sel.ref_id, peer.ref_id);
        } else {
            assert_eq!(result.sel.valid, 0);
        }
    }
}

#[test]
fn d1_all_survivors_must_corroborate_across_era() {
    let second = 1u64 << 32;
    let now = 3 * second;
    let stat = |peer, age: u64, leap| {
        (now, Stat {
            peer,
            valid: 1,
            reach: 1,
            stratum: 1,
            ref_id: 0x4750_5300 + peer,
            delay: second / 100,
            // Zero jitter makes equal offsets tie at the cluster cutoff
            // and removes one of the four peers before the veto scan.
            jitter: 1 << 20,
            t4: now.wrapping_sub(age * second),
            offset: second,
            leap,
            ..Stat::default()
        })
    };
    let input = [
        stat(0, 64, 0), stat(1, 3, 0), stat(2, 2, 0), stat(3, 1, 0),
        stat(0, 65, 0), stat(0, 64, 1), stat(0, 64, 0),
    ];
    let got = drive(4, &input, true, |_| 0, |t| t % 613 == 0);
    assert_eq!(got[2].step, (true, true, false));
    assert_eq!(got[3].step, (true, true, true));
    assert_eq!(got[4].step, (true, false, false));
    assert_eq!(got[5].step, (true, false, false));
    assert_eq!(got[6].step, (true, true, true));
}
