// SPDX-License-Identifier: Apache-2.0
// Independent small-N reference. Use signed 128-bit endpoints and
// enumerate subsets instead of ranking the hardware's 12 endpoints.
use super::{drive, Sel, Stat};

const NOW: u64 = 123 << 32;
const R: i64 = 1 << 26;

fn source(p: usize, offset: i64, radius: u64, jitter: u64) -> Stat {
    Stat {
        peer: p as u64,
        valid: 1,
        reach: 1,
        offset: offset as u64,
        delay: 2 * (radius - jitter - 256),
        jitter,
        stratum: p as u64 + 1,
        t4: NOW,
        ..Stat::default()
    }
}

fn center(p: Stat) -> i128 {
    i128::from(p.offset as i64)
}

// All fixtures have zero root delay/dispersion and age, and a delay
// above MINDISP. Keep this calculation independent of root_distance.
fn radius(p: Stat) -> i128 {
    i128::from(p.delay / 2 + p.jitter + 256)
}

fn intersection(peers: &[Stat]) -> Vec<Stat> {
    let n = peers.len();
    for faults in 0..=(n - 1) / 2 {
        let mut low = i128::MAX;
        let mut high = i128::MIN;
        for mask in 1usize..(1 << n) {
            if mask.count_ones() as usize != n - faults {
                continue;
            }
            let mut left = i128::MIN;
            let mut right = i128::MAX;
            for (i, &p) in peers.iter().enumerate() {
                if mask & (1 << i) != 0 {
                    left = left.max(center(p) - radius(p));
                    right = right.min(center(p) + radius(p));
                }
            }
            if left <= right {
                low = low.min(left);
                high = high.max(right);
            }
        }
        let inside: Vec<_> = peers
            .iter()
            .copied()
            .filter(|&p| (low..=high).contains(&center(p)))
            .collect();
        if low < high && inside.len() >= n - faults {
            return inside;
        }
    }
    Vec::new()
}

fn cluster(peers: &mut Vec<Stat>) {
    if peers.len() != 4 {
        return;
    }
    let score = |p: Stat| {
        peers
            .iter()
            .map(|&q| (center(p) - center(q)).pow(2))
            .sum::<i128>()
    };
    // The local tie-break is the slot number, independent of arrival.
    let worst = (0..4)
        .max_by_key(|&i| (score(peers[i]), std::cmp::Reverse(peers[i].peer)))
        .unwrap();
    let min_jitter = peers.iter().map(|p| p.jitter).min().unwrap();
    if score(peers[worst]) >= 3 * i128::from(min_jitter).pow(2) {
        peers.remove(worst);
    }
}

fn check(peers: &[Stat]) {
    // Distinct strata remove incumbent preference from this comparison.
    let events: Vec<_> = peers.iter().map(|&p| (NOW, p)).collect();
    let results = drive(peers.len() as u64, &events, true, |_| 0, |t| t % 41 >= 17);
    let got = results.last().unwrap().sel;
    let mut group = intersection(peers);
    if group.is_empty() {
        assert_eq!(got, Sel::default(), "no majority: {peers:?}");
        return;
    }
    cluster(&mut group);
    let best = *group.iter().min_by_key(|p| p.stratum).unwrap();
    let mut weights = 0;
    let mut mean = 0;
    let mut variance = 0;
    for &p in &group {
        let w = (1i128 << 48) / radius(p);
        let d = center(p) - center(best);
        weights += w;
        mean += w * d;
        variance += w * d * d;
    }
    let offset = center(best) + mean / weights;
    let jitter = (variance / weights + i128::from(best.jitter).pow(2)).isqrt();
    assert_eq!(
        (
            got.valid,
            got.peer,
            got.root_dist,
            got.offset as i64,
            got.jitter
        ),
        (
            1,
            best.peer,
            radius(best) as u64,
            offset as i64,
            jitter as u64
        ),
        "sources {peers:?}, survivors {group:?}"
    );
}

#[test]
fn rfc5905_s11_2_1_two_peers_need_both_midpoints_inside_the_overlap() {
    for base in [i64::MIN, -R, i64::MAX - 2 * R] {
        for gap in [R - 1, R, R + 1, 2 * R] {
            for order in [[0, 1], [1, 0]] {
                check(&order.map(|p| source(p, base + p as i64 * gap, R as u64, 1)));
            }
        }
    }
}

#[test]
fn rfc5905_s11_2_1_far_apart_signed_extremes_never_look_adjacent() {
    let radius = (3 << 31) - 1;
    for pair in [3, 5, 6, 9, 10, 12] {
        let peers = [0usize, 1, 2, 3].map(|i| {
            let x = if pair & (1 << i) == 0 {
                i64::MAX
            } else {
                i64::MIN
            };
            source(i, x, radius, 257)
        });
        check(&peers);
        for i in 0..4 {
            let mut quorum = peers;
            quorum[i].offset = !quorum[i].offset;
            check(&quorum);
        }
    }
}

#[test]
fn rfc5905_s11_2_1_asymmetric_intervals_match_subset_enumeration() {
    // Reproducible, with a bias toward shared endpoints. The offset
    // grid spans more than two seconds and some radii exceed one second.
    let mut state = 0x5905_1102_0001_u64;
    let mut next = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        state >> 32
    };
    for _ in 0..512 {
        let peers = [0usize, 1, 2, 3].map(|p| {
            let offset = (next() as i64 % 17 - 8) * (1 << 30);
            let radius = (1 + next() % 5) << 30;
            source(p, offset, radius, 1 + next() % 10000)
        });
        check(&peers);
    }
}

#[test]
fn rfc5905_s11_2_3_variance_above_u64_keeps_all_high_bits() {
    // With equal distances the selected offset is one end of the
    // interval. Sweep two squared differences across the 2^64 boundary.
    let radius = (3u64 << 31) - 1;
    for sign in [-1, 1] {
        for d in [(1i64 << 32) - 1, 1 << 32, (1 << 32) + 1, radius as i64] {
            let peers =
                [0usize, 1, 2].map(|p| source(p, if p == 0 { 0 } else { sign * d }, radius, 257));
            check(&peers);
        }
    }
}

#[test]
fn rfc5905_a5_5_1_stratum_change_overrides_clock_hop_protection() {
    for stratum in 2..=15 {
        for first in 0..4 {
            let other = (first + 1) % 4;
            let incumbent = Stat {
                stratum,
                ..source(first, 0, R as u64 * 2, 1)
            };
            let challenger = Stat {
                stratum,
                ..source(other, 0, R as u64, 1)
            };
            // Before the initial quorum there is no incumbent. With a
            // stratum-15 tie the nearer challenger therefore wins directly.
            let events = [
                incumbent,
                Stat {
                    stratum: 15,
                    ..challenger
                },
                challenger,
                Stat {
                    stratum: stratum - 1,
                    ..challenger
                },
                challenger,
                Stat {
                    stratum: stratum - 1,
                    ..incumbent
                },
            ]
            .map(|p| (NOW, p));
            let got = drive(2, &events, true, |_| 0, |t| t % 83 > 36);
            let want = if stratum == 15 { other } else { first };
            for (event, expected) in [(1, want), (2, want), (3, other), (4, other), (5, first)] {
                assert_eq!(
                    (got[event].sel.valid, got[event].sel.peer),
                    (1, expected as u64)
                );
            }
        }
    }
}

#[test]
fn rfc5905_a5_5_1_loss_of_consensus_clears_the_previous_system_peer() {
    for first in 0..4 {
        let other = (first + 1) % 4;
        let incumbent = Stat {
            stratum: 1,
            ..source(first, 0, 2 * R as u64, 1)
        };
        let near = Stat {
            stratum: 2,
            ..source(other, 0, R as u64, 1)
        };
        let equal = Stat { stratum: 1, ..near };
        let events = [
            incumbent,
            near,
            equal,
            Stat {
                offset: (4 * R) as u64,
                ..equal
            },
            equal,
        ]
        .map(|p| (NOW, p));
        let got = drive(2, &events, true, |_| 0, |t| t % 53 > 40);
        assert_eq!(got[0].sel, Sel::default());
        for i in [1, 2] {
            assert_eq!((got[i].sel.valid, got[i].sel.peer), (1, first as u64));
        }
        assert_eq!(got[3].sel, Sel::default());
        assert_eq!((got[4].sel.valid, got[4].sel.peer), (1, other as u64));
    }
}

#[test]
fn rfc5905_s11_2_3_cancelling_offsets_preserve_jitter_and_truncate_toward_zero() {
    // With equal distances a residual of ±1 or ±2 ticks in the numerator
    // truncates to zero. At ±3 the result moves by one tick.
    for residual in -4i64..=4 {
        for base in [i64::MIN + R, 0, i64::MAX - R] {
            let peers = [0usize, 1, 2].map(|p| {
                let offset = base + [0, -R / 3, R / 3 + residual][p];
                source(p, offset, R as u64, 311)
            });
            check(&peers);
        }
    }
}

#[test]
fn rfc5905_s11_2_1_three_peer_intersections_match_subset_enumeration() {
    let grid = [-2 * R, -R - 1, -R, 0, R, R + 1, 2 * R];
    for x in grid {
        for y in grid {
            for shift in 0..3 {
                let peers =
                    [0usize, 1, 2].map(|i| source(i, [0, x, y][(i + shift) % 3], R as u64, 1));
                check(&peers);
            }
        }
    }
}

#[test]
fn rfc5905_s11_2_1_four_peer_majorities_match_subset_enumeration() {
    for case in 0usize..625 {
        let peers = [0usize, 1, 2, 3].map(|p| {
            let digit = (case / 5usize.pow(p as u32)) % 5;
            source(p, (digit as i64 - 2) * R, R as u64, 1)
        });
        check(&peers);
    }
}

#[test]
fn rfc5905_s11_2_2_equal_cluster_scores_drop_the_lowest_slot_even_when_it_arrives_last() {
    for pair in [3, 5, 6, 9, 10, 12] {
        for order in [[0, 1, 2, 3], [3, 2, 1, 0], [1, 3, 2, 0]] {
            let peers = order.map(|p| {
                source(
                    p,
                    if pair & (1 << p) == 0 { -R / 2 } else { R / 2 },
                    R as u64,
                    1,
                )
            });
            check(&peers);
        }
    }
}

#[test]
fn rfc5905_s11_2_3_unequal_distances_and_nonzero_jitter_at_signed_extremes() {
    for base in [i64::MIN, -R / 2, i64::MAX - R] {
        for sign in [-1, 1] {
            for unit in [1, 17, 200_003, R / 4] {
                for shift in 0..4 {
                    let peers = [0usize, 1, 2, 3].map(|p| {
                        let j = (p + shift) % 4;
                        let offset = base + R / 2 + sign * [-2, 0, 1, 2][j] * unit;
                        source(p, offset, (R as u64 + 19) << j, (j + 1) as u64 * 331)
                    });
                    check(&peers);
                }
            }
        }
    }
}
