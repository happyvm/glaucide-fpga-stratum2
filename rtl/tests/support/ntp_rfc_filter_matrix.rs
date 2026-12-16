// SPDX-License-Identifier: Apache-2.0
use super::{run, Ev, Smp, Stat, MAXDISP, MS, SEC, T0};

#[derive(Default)]
struct Window {
    polls: Vec<Option<Smp>>,
    metadata: Option<Smp>,
    kept: Option<(Smp, u64, u64)>,
}

impl Window {
    fn push(&mut self, event: &Ev) -> Stat {
        let (peer, newest) = match event {
            Ev::S(s) => {
                self.metadata = Some(s.clone());
                (s.peer, Some(s.clone()))
            }
            Ev::M(peer) => (*peer, None),
        };
        self.polls.insert(0, newest);
        self.polls.truncate(8);
        let mut dispersion = 0;
        if let Some(last) = &self.metadata {
            let mut candidates: Vec<(&Smp, u64)> = self
                .polls
                .iter()
                .flatten()
                .filter_map(|s| {
                    let elapsed = (last.t4.wrapping_sub(s.t4) as i64).max(0) as u128;
                    let aged = u128::from(s.disp) + (elapsed * 64_425 >> 32);
                    (aged < u128::from(MAXDISP)).then_some((s, aged as u64))
                })
                .collect();
            // The input is newest first. Stable sorting preserves recency on ties.
            candidates.sort_by_key(|(s, _)| s.delay);
            if let Some((best, _)) = candidates.first() {
                let ranked_disp = (0..8)
                    .map(|rank| candidates.get(rank).map_or(MAXDISP, |(_, d)| *d) >> (rank + 1))
                    .sum::<u64>();
                let newer = self
                    .kept
                    .as_ref()
                    .is_none_or(|(old, _, _)| (best.t4.wrapping_sub(old.t4) as i64) > 0);
                if newer {
                    let squares = candidates
                        .iter()
                        .skip(1)
                        .map(|(s, _)| {
                            let diff = (i128::from(s.offset as i64)
                                - i128::from(best.offset as i64))
                            .unsigned_abs();
                            diff.min(u128::from(MAXDISP)).pow(2)
                        })
                        .sum::<u128>();
                    let jitter =
                        (squares / candidates.len().saturating_sub(1).max(1) as u128).isqrt();
                    self.kept = Some(((*best).clone(), ranked_disp, jitter as u64));
                }
                if self.kept.as_ref().is_some_and(|(s, _, _)| s.t4 == best.t4) {
                    dispersion = ranked_disp;
                } else if let Some((_, d, _)) = self.kept.as_ref() {
                    dispersion = *d;
                }
            } else if let Some((_, d, _)) = self.kept.as_ref() {
                dispersion = *d;
            }
        }
        let reach = self
            .polls
            .iter()
            .enumerate()
            .fold(0, |mask, (i, s)| mask | (u8::from(s.is_some()) << i));
        let meta = self.metadata.as_ref();
        let best = self.kept.as_ref().map(|(p, _, _)| p);
        Stat {
            peer,
            valid: best.is_some()
                && reach != 0
                && meta.is_some_and(|m| (1..=15).contains(&m.stratum) && m.leap != 3),
            offset: best.map_or(0, |p| p.offset),
            delay: best.map_or(0, |p| p.delay),
            t4: best.map_or(0, |p| p.t4),
            disp: dispersion,
            jitter: self.kept.as_ref().map_or(0, |(_, _, j)| *j),
            stratum: meta.map_or(0, |p| p.stratum),
            leap: meta.map_or(0, |p| p.leap),
            ref_id: meta.map_or(0, |p| p.ref_id),
            rd: meta.map_or(0, |p| p.rd),
            rdisp: meta.map_or(0, |p| p.rdisp),
            reach,
        }
    }
}

fn compare(events: &[Ev], take: impl Fn(usize) -> bool) {
    let mut model: [Window; 4] = std::array::from_fn(|_| Window::default());
    let result = run(events, false, take);
    for (i, (event, result)) in events.iter().zip(result).enumerate() {
        let peer = match event {
            Ev::S(s) => s.peer,
            Ev::M(p) => *p,
        };
        assert_eq!(
            result.stat,
            model[peer as usize].push(event),
            "event {i}: {event:?}"
        );
    }
}

fn permutations(items: &mut [u64], i: usize, emit: &mut impl FnMut(&[u64])) {
    if i == items.len() {
        emit(items);
        return;
    }
    for j in i..items.len() {
        items.swap(i, j);
        permutations(items, i + 1, emit);
        items.swap(i, j);
    }
}

#[test]
fn rfc5905_s10_all_5040_delay_orderings_before_a_new_best() {
    let mut events = Vec::new();
    let mut now = 0u64.wrapping_sub(16 * SEC);
    permutations(&mut [2, 3, 4, 5, 6, 7, 8], 0, &mut |order| {
        for delay in order.iter().copied().chain([1]) {
            now = now.wrapping_add(2 * SEC + 7);
            let delay = delay + 8;
            events.push(Ev::S(Smp::new(
                0,
                delay as i64 * 29,
                delay * MS,
                delay * 313,
                now,
            )));
        }
    });
    compare(&events, |cycle| cycle % 71 >= 25);
}

#[test]
fn rfc5905_s10_seeded_multi_peer_stream_matches_independent_windows() {
    let mut rng = 0x5905_0010_48ff_u64;
    let mut times = [u64::MAX - 300 * SEC; 4];
    let mut events = Vec::new();
    for i in 0..4096 {
        rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
        let peer = (rng >> 61) as u8 & 3;
        let t = &mut times[peer as usize];
        *t = t.wrapping_add((1 + (rng >> 50) % 90) * SEC + (rng & 0xffff));
        if rng >> 56 & 7 < 2 {
            events.push(Ev::M(peer));
        } else {
            let offset = [
                i64::MIN + 25,
                -(16 * SEC as i64),
                -123,
                0,
                45,
                16 * SEC as i64,
                i64::MAX,
            ][i % 7];
            let delay = 1 + (rng >> 27) % 9;
            let dispersion =
                [0, 1, 1 << 25, MAXDISP - 1, MAXDISP, u64::MAX][(rng >> 41) as usize % 6];
            let mut s = Smp::new(peer, offset, delay * MS, dispersion, *t);
            s.stratum = (rng >> 32) as u8 % 17;
            s.leap = (rng >> 47) as u8 & 3;
            s.rd = rng as u32;
            s.rdisp = (rng >> 32) as u32;
            events.push(Ev::S(s));
        }
    }
    compare(&events, |cycle| cycle % 83 >= 31);
}

#[test]
fn rfc5905_s10_subsecond_age_at_the_dispersion_boundary() {
    for tick in [
        1,
        (1 << 32) / 64_425,
        (1 << 32) / 64_425 + 1,
        SEC / 2,
        SEC - 1,
        SEC,
        4 * SEC + 3,
    ] {
        let growth = (u128::from(tick) * 64_425 >> 32) as u64;
        for delta in [-1, 0, 1] {
            for start in [T0, 0u64.wrapping_sub(tick / 2)] {
                let first = Smp::new(
                    1,
                    -100,
                    MS,
                    (MAXDISP - growth).wrapping_add_signed(delta),
                    start,
                );
                let next = Smp::new(1, 100, 2 * MS, 1, start.wrapping_add(tick));
                compare(&[Ev::S(first), Ev::S(next)], |cycle| cycle % 19 >= 11);
            }
        }
    }
}

#[test]
fn rfc5905_a5_2_eviction_never_restores_a_shorter_but_older_sample() {
    for peer in 0..4 {
        for start in [T0, 0u64.wrapping_sub(8 * SEC)] {
            let mut events: Vec<_> = (0..24u64)
                .map(|i| {
                    // Older short-delay samples and tied current measurements
                    // alternate while the write pointer crosses its wrap.
                    let t = start.wrapping_add(i * SEC).wrapping_sub(if i % 4 == 3 {
                        3 * SEC
                    } else {
                        0
                    });
                    Ev::S(Smp::new(peer, i as i64 * 397, (1 + i % 3) * MS, 11 * i, t))
                })
                .collect();
            events.extend((0..8).map(|_| Ev::M(peer)));
            events.push(Ev::S(Smp::new(
                peer,
                57,
                3 * MS,
                0,
                start.wrapping_add(32 * SEC),
            )));
            compare(&events, |cycle| cycle % 91 >= 47);
        }
    }
}
