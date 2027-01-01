// SPDX-License-Identifier: Apache-2.0
//! Filter -> selection -> servo and advertised NTP state, with the board's
//! actual peer configuration. No network traffic or wall-clock waits.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::client_sync::ClientSync;
use ntp_fpga::config::{BoardFrance, ConfigSet, Test};
use ntp_fpga::ntp_types::{PollMiss, Sample};
use txhdl::comp::{chan, signal, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

const SECOND: u64 = 1 << 32;
const POLL: u64 = 16 * SECOND;

#[path = "support/ntp_refid_vectors.rs"]
mod ntp_refid_vectors;

#[test]
fn rfc5905_s7_3_ipv6_refid_uses_all_address_bytes_in_network_order() {
    // Independent hashlib references on the 16 network-order octets.
    let vectors = [
        ("::", 0x4ae7_1336),
        ("::1", 0xcf40_4dc8),
        ("::ffff:192.0.2.99", 0x3d9e_06f8),
        ("fe80::1", 0x89e5_301f),
        ("2001:db8:102:304:506:708:90a:b0c", 0xdb43_2b2f),
        ("ff02::101", 0x8175_3523),
        ("ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff", 0x8d79_cbc9),
    ];
    for (address, expected) in vectors {
        let address: std::net::Ipv6Addr = address.parse().unwrap();
        let bits = u128::from_be_bytes(address.octets());
        assert_eq!(ntp_fpga::refid::refid_ipv6(bits), expected, "{address}");
    }
}

#[test]
fn rfc1321_a5_single_block_md5_reference_vectors() {
    // These are the official vectors in the single-block implementation's domain.
    for (message, expected) in [
        ("", 0xd41d8cd9_8f00b204_e9800998_ecf8427eu128),
        ("a", 0x0cc175b9_c0f1b6a8_31c399e2_69772661),
        ("abc", 0x90015098_3cd24fb0_d6963f7d_28e17f72),
        ("message digest", 0xf96b697d_7cb7938d_525a2f31_aaf161d0),
        (
            "abcdefghijklmnopqrstuvwxyz",
            0xc3fcd3d7_6192e400_7dfb496c_ca67e13b,
        ),
    ] {
        assert_eq!(
            ntp_fpga::refid::md5(message.as_bytes()),
            expected.to_be_bytes()
        );
    }
}

// Lock, advertised stratum, RefID, reference timestamp, root dispersion.
type Snapshot = (bool, u128, u32, u64, u128);

fn simulate<C: ConfigSet>(plan: impl IntoIterator<Item = (u8, u8)>) -> Vec<Snapshot> {
    simulate_refs::<C>(plan, |_, _| u32::from_be_bytes(*b"GPS\0"))
}

fn simulate_refs<C: ConfigSet>(
    plan: impl IntoIterator<Item = (u8, u8)>,
    ref_id: impl Fn(u64, u8) -> u32,
) -> Vec<Snapshot> {
    simulate_metrics::<C>(plan, |round, peer| (ref_id(round, peer), 0, 0, 0))
}

fn simulate_metrics<C: ConfigSet>(
    plan: impl IntoIterator<Item = (u8, u8)>,
    metrics: impl Fn(u64, u8) -> (u32, i64, u32, u32),
) -> Vec<Snapshot> {
    simulate_metrics_at::<C>(plan, metrics, 0)
}

fn simulate_metrics_at<C: ConfigSet>(
    plan: impl IntoIterator<Item = (u8, u8)>,
    metrics: impl Fn(u64, u8) -> (u32, i64, u32, u32),
    after_round: u64,
) -> Vec<Snapshot> {
    simulate_generations::<C>(plan, metrics, after_round, |_| (1, 1), |_| SECOND / 100, |_, _| false)
}

fn simulate_generations<C: ConfigSet>(
    plan: impl IntoIterator<Item = (u8, u8)>,
    metrics: impl Fn(u64, u8) -> (u32, i64, u32, u32),
    after_round: u64,
    generations: impl Fn(u64) -> (u16, u16),
    delay_at: impl Fn(u64) -> u64,
    withdraw: impl Fn(u64, u8) -> bool,
) -> Vec<Snapshot> {
    const SETTLE: u64 = ntp_fpga::clock_filter::MAX_EVENT_CYCLES
        + ntp_fpga::selection::MAX_EVENT_CYCLES as u64
        + 100;
    let (time, now) = signal::<U<96>, DefaultClock>();
    let (sample, samples) = chan::<Sample, DefaultClock>();
    let (miss, misses) = chan::<PollMiss, DefaultClock>();
    let (ok, synced) = signal();
    let (st, stratum) = signal();
    let (id4, reference4) = signal();
    let (id6, reference6) = signal();
    let (ts, reference_time) = signal();
    let (delay, _delay) = signal();
    let (disp, dispersion) = signal();
    let (trim, _trim) = signal();
    let (step, _step) = signal();
    let (en, step_en) = signal();
    let mut dut = ClientSync::<C, true>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (
            now,
            tie(U::from(0xe8u8)),
            tie(U::from(4u8)),
            samples,
            misses,
        ),
        (ok, st, id4, id6, ts, delay, disp, trim, step, en),
    ));
    // The sample may still carry an earlier generation than the clock.
    let mut snapshots = Vec::new();
    for (round, (responding, source_stratum)) in plan.into_iter().enumerate() {
        let round = round as u64;
        let (current, source) = generations(round);
        let t4 = (round * POLL).wrapping_sub(9 * POLL) + SECOND / 4;
        time.set(U::new(((t4 as u128) << 32) | u128::from(current)));
        for peer in 0..4u8 {
            if !C::UPSTREAM[peer as usize].2 {
                continue;
            }
            if responding & (1 << peer) != 0 {
                assert!(sample.ready().to_bool());
                let (ref_id, offset, root_delay, root_disp) = metrics(round, peer);
                sample.send(Sample {
                    epoch: U::from(source),
                    peer: U::from(peer),
                    t4: U::from(t4),
                    delay: U::from(delay_at(round)),
                    disp: U::from(256u64),
                    stratum: U::from(source_stratum),
                    ref_id: U::from(ref_id),
                    offset: U::from(offset as u64),
                    root_delay: U::from(root_delay),
                    root_disp: U::from(root_disp),
                    ..Sample::default()
                });
            } else {
                assert!(miss.ready().to_bool());
                miss.send(PollMiss {
                    demobilize: Bit::from_bool(withdraw(round, peer)),
                    epoch: U::from(source),
                    peer: U::from(peer),
                });
            }
            for _ in 0..SETTLE {
                sim.cycle();
                assert!(!step_en.get().to_bool(), "unexpected step in round {round}");
            }
            assert_eq!(
                reference4.get(),
                reference6.get(),
                "round {round}, peer {peer}"
            );
        }
        // The simulator holds the NTP time constant during each peer's
        // processing. Explicitly advance it when checking a persistent loss
        // of majority beyond the bounded selection grace.
        if after_round != 0 {
            time.set(U::new(((t4.wrapping_add(after_round) as u128) << 32) | u128::from(current)));
            for _ in 0..SETTLE {
                sim.cycle();
            }
        }
        snapshots.push((
            synced.get().to_bool(),
            stratum.get().raw(),
            reference4.get().raw() as u32,
            reference_time.get().raw() as u64,
            dispersion.get().raw(),
        ));
    }
    snapshots
}

#[test]
fn cold_start_holds_stratum_16_until_the_image_date_then_recovers() {
    use ntp_fpga::config::{BoardFranceOf, ImageDate, ServerCmac};
    struct Rollover;
    impl ImageDate for Rollover {
        fn ntp_seconds() -> u32 {
            0 // 2036-02-07 06:28:16 UTC
        }
    }

    // Four agreeing sources span the rollover at round 9. Before that,
    // even a zero offset must not allow publication of a pre-image date.
    let trace = simulate::<ServerCmac<BoardFranceOf<Rollover>>>([(15, 1); 18]);
    for &(locked, level, _, reference, _) in &trace[..9] {
        assert_eq!((locked, level, reference), (false, 16, 0));
    }
    assert!(trace[9..].iter().all(|s| s.0 && s.1 == 2));
}

// All four clocks report the same offset. With a full window and
// equal delays the newest sample ranks first. The remaining seven are
// successively 16 s older. All offsets are equal, so RMS jitter is zero.
#[test]
fn rfc5905_s11_2_3_four_sources_publish_one_local_increment_after_combining() {
    const BASE: u32 = 0x321;
    let drift_per_second = (15u128 << 32).div_ceil(1_000_000);
    let filtered: u128 = (0u128..8)
        .map(|rank| (256 + rank * 16 * drift_per_second) >> (rank + 1))
        .sum();
    for theta in [0i64, 1 << 26, -(1 << 26)] {
        let snapshots = simulate_metrics::<BoardFrance>([(0xf, 1); 12], |_, _| {
            (u32::from_be_bytes(*b"GPS\0"), theta, 0, BASE)
        });
        let local = filtered + 256 + u128::from(theta.unsigned_abs());
        let extra = local.max((1u128 << 32).div_ceil(200)).div_ceil(1 << 16);
        for &(locked, level, _, _, dispersion) in &snapshots[7..] {
            assert!(locked && level == 2);
            assert_eq!(dispersion, u128::from(BASE) + extra, "theta={theta}");
        }
    }
}

#[test]
fn rfc1305_s3_2_1_selection_accepts_small_negative_root_delay_samples() {
    let snapshots = simulate_metrics::<BoardFrance>([(0xf, 1); 24], |round, _| {
        // Signed 16.16: +/- 1/65536 s, much smaller than the 10 ms path delay.
        let root_delay = if (8..16).contains(&round) { u32::MAX } else { 1 };
        (u32::from_be_bytes(*b"GPS\0"), 0, root_delay, 0)
    });
    for (round, expected) in [(7, (true, 2)), (15, (true, 2)), (23, (true, 2))] {
        assert_eq!(
            (snapshots[round].0, snapshots[round].1),
            expected,
            "round {round}"
        );
    }
}

// RFC 8633 §§3.2 and 3.7.1 discuss the case of two mutually consistent
// pairs using different time scales. Model a fixed gap over one window.
#[test]
fn rfc8633_s3_2_two_time_scales_without_a_majority_raise_the_alarm() {
    for group in [0b0011u8, 0b0101, 0b1001] {
        let snapshots = simulate_metrics_at::<BoardFrance>([(0xf, 1); 12], |_, peer| {
            let theta = if group & (1 << peer) == 0 { 0 } else { 1 << 28 };
            (u32::from_be_bytes(*b"GPS\0"), theta, 0, 0)
        }, ntp_fpga::sync_state::SELECTION_GRACE_Q32);
        for &(locked, level, _, _, _) in &snapshots[7..] {
            assert_eq!((locked, level), (false, 16), "group={group:04b}");
        }
    }
}

#[test]
fn rfc8633_s3_2_one_unavailable_source_still_leaves_three_agreeing_clocks() {
    let ids = BoardFrance::UPSTREAM.map(|(_, ip, _)| ip as u32);
    for missing in 0..4 {
        let mask = 0xf ^ (1 << missing);
        let snapshots = simulate::<BoardFrance>([(mask, 1); 12]);
        for &(locked, level, id, _, dispersion) in &snapshots[7..] {
            assert!(locked && level == 2);
            assert!(ids.contains(&id) && id != ids[missing]);
            assert_eq!(dispersion, 328);
        }
    }
}

// A 65536-second linear leap smear runs at roughly 15 ppm. Over this
// shorter episode we model its departure from UTC and subsequent
// recovery with all four sources back on the same timescale.
#[test]
fn rfc8633_s3_7_1_two_sources_with_gradual_smear_lose_consensus_then_recover() {
    const START: u64 = 16;
    const END: u64 = 160;
    const GPS: u32 = u32::from_be_bytes(*b"GPS\0");
    for smear in [0b0011u8, 0b0101, 0b1001] {
        for sign in [-1, 1] {
            let snapshots =
                simulate_metrics::<BoardFrance>([(0xf, 1); END as usize + 32], |round, peer| {
                    let ticks = if (START..END).contains(&round) && smear & (1 << peer) != 0 {
                        sign * (round - START) as i64 * (POLL / 65_536) as i64
                    } else {
                        0
                    };
                    (GPS, ticks, 0, 0)
                });
            assert_eq!((snapshots[15].0, snapshots[15].1), (true, 2));
            for snapshot in &snapshots[END as usize - 12..END as usize] {
                assert_eq!(
                    (snapshot.0, snapshot.1),
                    (false, 16),
                    "mask={smear:04b} sign={sign}"
                );
            }
            for snapshot in &snapshots[END as usize + 20..] {
                assert_eq!(
                    (snapshot.0, snapshot.1),
                    (true, 2),
                    "mask={smear:04b} sign={sign}"
                );
            }
        }
    }
}

// RFC 5905 §§7.3, 11.2.1 and Appendix A.5.5.3. Independently computed
// MD5 prefixes of the network-order addresses fe80::ff:fe00:1 and
// 2001:db8::1. A peer can use another family to talk to its own source.
const LOCAL_REFS: [u32; 3] = [0xc000_0201, 0x46a7_b639, 0x39ab_9b37];
const EXTERNAL: u32 = 0xc633_6407;

struct LinkLocalOnly<const IPV4: u32 = { Test::LOCAL_IP4 }>;

impl<const IPV4: u32> ConfigSet for LinkLocalOnly<IPV4> {
    const LOCAL_MAC: u64 = Test::LOCAL_MAC;
    const LOCAL_IP4: u32 = IPV4;
    const GATEWAY_IP4: u32 = Test::GATEWAY_IP4;
    const NETMASK4: u32 = Test::NETMASK4;
    const GATEWAY_IP6: u128 = Test::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Test::LOCAL_GUA;
    const GUA_ENABLED: bool = false;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        Test::UPSTREAM[0],
        (true, 0xfe80_0000_0000_0000_0000_0000_0000_0099, true),
        Test::UPSTREAM[2],
        Test::UPSTREAM[3],
    ];
    const POLL_LOG2: u8 = Test::POLL_LOG2;
    const PRECISION_LOG2: i8 = Test::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = Test::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = Test::KOD_ENABLE;
    const RATE_SECRET: u64 = Test::RATE_SECRET;
    const ENTROPY_SEED: u64 = Test::ENTROPY_SEED;
}

#[test]
fn rfc9748_s4_1_private_primary_refid_and_secondary_address_can_share_bytes() {
    const PRIVATE_REFID: u32 = u32::from_be_bytes(*b"X1Z9");
    let plan = [(3, 1); 8]
        .into_iter()
        .chain([(3, 2); 8])
        .chain([(3, 1); 8]);
    // Both upstreams report bytes equal to the local IPv4 address. Their
    // meaning changes with stratum, independently of the transport family.
    let trace = simulate_refs::<LinkLocalOnly<PRIVATE_REFID>>(plan, |_, _| PRIVATE_REFID);
    for (round, expected) in [(7, (true, 2)), (15, (false, 16)), (23, (true, 2))] {
        assert_eq!((trace[round].0, trace[round].1), expected, "round {round}");
    }
    let ipv4_upstream = Test::UPSTREAM[0].1 as u32;
    assert_eq!(trace[7].2, ipv4_upstream);
    assert_eq!(trace[23].2, ipv4_upstream);
    assert_eq!(trace[23].3, 14 * POLL);
}

#[test]
fn rfc5905_s7_3_disabled_global_address_is_not_a_local_reference() {
    let trace = simulate_refs::<LinkLocalOnly>([(3, 2); 8], |_, _| LOCAL_REFS[2]);
    assert_eq!((trace[7].0, trace[7].1), (true, 3));
    let trace = simulate_refs::<LinkLocalOnly>([(3, 2); 8], |_, _| LOCAL_REFS[1]);
    assert!(trace.iter().all(|s| !s.0));
}

#[test]
fn mutual_reference_and_follower_cannot_trigger_a_startup_step() {
    let ids = BoardFrance::UPSTREAM.map(|(_, ip, _)| ip as u32);
    for bias in [SECOND as i64, -(SECOND as i64)] {
        let trace = simulate_metrics::<BoardFrance>([(15, 2); 8], |_, peer| match peer {
            0 => (ids[1], bias, 0, 0),
            1 | 2 => (ids[0], bias, 0, 0),
            _ => (EXTERNAL, 0, 0, 0),
        });
        assert!(trace.iter().all(|s| !s.0 && s.1 == 16));
    }
}

#[test]
fn disabled_upstream_ids_do_not_shadow_a_shared_external_refid() {
    // Both disabled slots in Test contain zero addresses.
    let trace = simulate_refs::<Test>([(3, 2); 8], |_, _| 0);
    assert_eq!((trace[7].0, trace[7].1), (true, 3));
}

#[test]
fn rfc5905_s11_2_1_self_referencing_secondary_never_becomes_system_peer() {
    let trace = simulate_refs::<Test>([(3, 2); 8], |_, peer| {
        [0xc000_0263, 0xb70a_6091][peer as usize]
    });
    assert!(trace.iter().all(|s| !s.0 && s.1 == 16));
}

#[test]
fn rfc5905_s11_2_1_local_reference_cannot_supply_a_startup_majority() {
    for local in LOCAL_REFS {
        for loop_peer in 0..2 {
            let trace = simulate_refs::<Test>([(3, 2); 8], |_, peer| {
                if peer == loop_peer {
                    local
                } else {
                    EXTERNAL
                }
            });
            assert!(
                trace.iter().all(|s| !s.0 && s.1 == 16),
                "loop on slot {loop_peer}, refid={local:08x}, trace={trace:?}"
            );
        }
    }
}

#[test]
fn rfc5905_s11_2_1_loop_on_the_system_peer_fails_over_and_recovers() {
    let trace = simulate_metrics_at::<Test>([(3, 2); 24], |round, peer| (match (round, peer) {
        (8..=15, 0) => LOCAL_REFS[1],
        (12..=15, 1) => LOCAL_REFS[0],
        _ => EXTERNAL,
    }, 0, 0, 0), ntp_fpga::sync_state::SELECTION_GRACE_Q32);
    assert_eq!((trace[7].0, trace[7].2), (true, 0xc000_0263));
    for s in &trace[8..12] {
        assert_eq!((s.0, s.1, s.2), (true, 3, 0xb70a_6091));
    }
    for s in &trace[12..16] {
        assert_eq!((s.0, s.1), (false, 16));
        assert_eq!(s.3, trace[11].3);
    }
    assert_eq!((trace[23].0, trace[23].1), (true, 3));
    assert!(trace[23].3 > trace[11].3);
}

#[test]
fn rfc5905_s7_3_loop_detection_uses_the_deployed_board_addresses() {
    // BoardFrance has a different MAC, GUA and IPv4 address from Test.
    for local in [0xc0a8_00fa, 0x7647_4715, 0x9e6f_8000] {
        let trace =
            simulate_refs::<BoardFrance>(
                [(15, 2); 8],
                |_, peer| {
                    if peer < 2 {
                        local
                    } else {
                        EXTERNAL
                    }
                },
            );
        assert!(trace.iter().all(|s| !s.0), "false majority for {local:08x}");
    }
    let other = simulate_refs::<BoardFrance>([(15, 2); 8], |_, _| LOCAL_REFS[0]);
    assert_eq!((other[7].0, other[7].1), (true, 3));
}

fn four_peer_outage(round: usize) -> (u8, u8) {
    match round {
        0..=7 => (0b1111, 1),
        8..=15 => (0b1000, 1),
        16..=23 => (0, 1),
        _ => (0b0010, 2),
    }
}

#[test]
fn four_peers_fail_over_across_era_then_recover_from_total_loss() {
    let ids = BoardFrance::UPSTREAM.map(|(_, ip, _)| ip as u32);
    let snapshots = simulate_metrics_at::<BoardFrance>(
        (0..32).map(four_peer_outage),
        |_, _| (u32::from_be_bytes(*b"GPS\0"), 0, 0, 0),
        ntp_fpga::sync_state::SELECTION_GRACE_Q32,
    );
    let (locked, level, id, _, _) = snapshots[7];
    assert!(locked && level == 2 && ids.contains(&id));

    for round in 8..16 {
        let (locked, level, id, stamp, _) = snapshots[round];
        assert!(locked && level == 2, "lost sync in round {round}");
        if round == 15 {
            assert_eq!((id, stamp), (ids[3], 6 * POLL));
        }
    }
    let mut previous_dispersion = 0;
    for round in 16..24 {
        let (locked, level, id, stamp, disp) = snapshots[round];
        // The fifth missing sample takes the filter dispersion beyond
        // MAXDIST (1.5 s), before the 8-bit reach register is empty.
        assert_eq!(
            (locked, level),
            if round >= 20 { (false, 16) } else { (true, 2) }
        );
        assert_eq!(id, ids[3]);
        if round < 20 {
            assert!(
                disp > previous_dispersion,
                "dispersion stalled in round {round}"
            );
            previous_dispersion = disp;
        }
        assert_eq!(stamp % SECOND, 0);
        if !locked {
            assert_eq!(
                stamp, snapshots[20].3,
                "timestamp changed after loss of sync"
            );
        }
    }
    // A different source now advertises stratum 2. Neither family may
    // continue advertising the old reference or stratum on recovery.
    for round in 24..32 {
        let (locked, level, id, stamp, _) = snapshots[round];
        if round < 27 {
            assert_eq!(
                (locked, level, id, stamp),
                (false, 16, ids[3], snapshots[20].3)
            );
        } else {
            assert_eq!(
                (locked, level, id, stamp),
                (true, 3, ids[1], (round as u64 - 9) * POLL)
            );
        }
    }
}

#[test]
fn rfc5905_a5_5_3_root_distance_excludes_high_dispersion_and_recovers() {
    // All four peers keep replying coherently. Only the advertised
    // dispersion changes, so an outage or a falseticker cannot explain
    // the loss of synchronisation.
    let below = 14 * 65_536 / 10;
    let above = 16 * 65_536 / 10;
    let snapshots = simulate_metrics::<BoardFrance>([(0b1111, 1); 32], |round, _| {
        let dispersion = match round {
            0..=7 | 24..=31 => below,
            8..=15 => above,
            _ => u32::MAX,
        };
        (u32::from_be_bytes(*b"GPS\0"), 0, 0, dispersion)
    });
    let stable = snapshots[7];
    assert!(stable.0);
    assert_eq!(stable.1, 2);
    assert!(stable.4 >= u128::from(below) && stable.4 < 3 * 65_536 / 2);
    let held = snapshots[15];
    for &(locked, level, refid, reference, _) in &snapshots[15..24] {
        assert_eq!((locked, level), (false, 16));
        assert_eq!((refid, reference), (held.2, held.3));
    }
    let recovered = snapshots[31];
    assert!(recovered.0);
    assert_eq!(recovered.1, 2);
    assert!(recovered.3.wrapping_sub(held.3) as i64 > 0);
    assert!(recovered.4 >= u128::from(below) && recovered.4 < 3 * 65_536 / 2);
}

#[test]
fn rfc5905_a5_5_3_root_distance_failover_follows_the_only_usable_source() {
    // All four peers remain reachable and agree on time. Rotate the only
    // acceptable dispersion through all four slots, then return to slot zero.
    const ROUNDS_PER_SOURCE: usize = 12;
    const LOW_DISPERSION: u32 = 65_536 / 8;
    let active_slots = [0u8, 1, 2, 3, 0];
    let rounds = ROUNDS_PER_SOURCE * (1 + active_slots.len());
    let snapshots = simulate_metrics::<BoardFrance>((0..rounds).map(|_| (0b1111, 1)), |round, peer| {
        let phase = round as usize / ROUNDS_PER_SOURCE;
        let dispersion = if phase == 0 || peer == active_slots[phase - 1] {
            LOW_DISPERSION
        } else {
            u32::MAX
        };
        (u32::from_be_bytes(*b"GPS\0"), 0, 0, dispersion)
    });
    let upstreams = BoardFrance::UPSTREAM.map(|(_, ip, _)| ip as u32);
    assert!(snapshots[ROUNDS_PER_SOURCE - 1].0);
    let mut previous_reference = None;
    for (phase, slot) in active_slots.into_iter().enumerate() {
        let round = (phase + 2) * ROUNDS_PER_SOURCE - 1;
        let (locked, level, refid, reference, dispersion) = snapshots[round];
        assert_eq!((locked, level, refid), (true, 2, upstreams[usize::from(slot)]), "phase {phase}, slot {slot}");
        assert!((u128::from(LOW_DISPERSION)..3 * 65_536 / 2).contains(&dispersion));
        if let Some(previous) = previous_reference {
            assert!(reference.wrapping_sub(previous) as i64 > 0);
        }
        previous_reference = Some(reference);
    }
}

#[test]
fn rfc5905_s11_2_3_stratum_ceiling_releases_sync_until_a_usable_update() {
    let plan = [(0b1111, 14); 8]
        .into_iter()
        .chain([(0b1111, 15); 8])
        .chain([(0b1111, 14); 8]);
    let snapshots = simulate::<BoardFrance>(plan);
    let upstreams = BoardFrance::UPSTREAM.map(|(_, ip, _)| ip as u32);
    let (locked, level, id, _, _) = snapshots[7];
    assert_eq!((locked, level), (true, 15));
    assert!(upstreams.contains(&id));

    let (locked, level, held_id, held_stamp, _) = snapshots[8];
    assert_eq!((locked, level), (false, 16));
    assert!(upstreams.contains(&held_id));
    for &(locked, level, id, stamp, _) in &snapshots[9..16] {
        assert_eq!((locked, level, id, stamp), (false, 16, held_id, held_stamp));
    }
    let (locked, level, id, recovered_stamp, _) = snapshots[23];
    assert_eq!((locked, level), (true, 15));
    assert!(upstreams.contains(&id));
    assert_eq!(recovered_stamp, 14 * POLL);
}

// RFC 5905 §7.3. The Reference Timestamp identifies the last correction.
// Refreshes of dispersion alone must not count as clock corrections.
#[test]
fn rfc5905_s7_3_reference_time_must_not_advance_without_a_new_correction() {
    let snapshots = simulate::<BoardFrance>((0..24).map(four_peer_outage));
    let (locked, _, _, last_correction, _) = snapshots[15];
    assert!(locked);
    assert_eq!(last_correction, 6 * POLL);
    let observed: Vec<_> = snapshots[16..].iter().map(|s| s.3 / SECOND).collect();
    assert_eq!(
        observed,
        [last_correction / SECOND; 8],
        "reference times during the outage, seconds"
    );
}

// RFC 5905 §7.3. A secondary server identifies the selected upstream,
// independently of the address family of the downstream queries.
#[test]
fn rfc5905_s7_3_both_transports_follow_the_selected_ipv4_or_ipv6_refid() {
    let snapshots = simulate::<Test>((0..24).map(|round| match round {
        0..=7 => (0b11, 1),
        8..=15 => (0b10, 1),
        _ => (0b01, 1),
    }));
    // Independently computed from the 16 network-order bytes of 2001:db8::99.
    let v6_prefix = 0xb70a_6091;
    let v4 = u32::from_be_bytes([192, 0, 2, 99]);
    for (round, expected) in [(7, v4), (15, v6_prefix), (23, v4)] {
        let (locked, stratum, id, _, _) = snapshots[round];
        assert_eq!((locked, stratum, id), (true, 2, expected), "round {round}");
    }
}

#[test]
fn withdrawing_the_system_peer_fails_over_then_loses_sync_on_the_last_withdrawal() {
    let plan = [(3, 2); 8].into_iter().chain([(2, 2), (0, 2)]).chain([(3, 2); 8]);
    let trace = simulate_generations::<Test>(
        plan,
        |_, _| (EXTERNAL, 0, 0, 0),
        ntp_fpga::sync_state::SELECTION_GRACE_Q32,
        |_| (1, 1),
        |_| SECOND / 100,
        |round, peer| matches!((round, peer), (8, 0) | (9, 1)),
    );
    // Both windows were full. Neither withdrawal should take eight misses.
    assert_eq!((trace[7].0, trace[7].2), (true, 0xc000_0263));
    assert_eq!((trace[8].0, trace[8].2), (true, 0xb70a_6091));
    assert_eq!((trace[9].0, trace[9].1), (false, 16));
    assert_eq!(trace[9].3, trace[8].3);
    assert_eq!((trace[17].0, trace[17].1), (true, 3));
    assert_ne!(trace[17].3, trace[8].3);
}

#[test]
fn upstream_generations_reject_delayed_majorities_and_recover_with_a_silent_peer() {
    // All four measurements can arrive late, with plausible timestamps. A
    // stale majority must not start the servo or refresh the reference time.
    for current in [3u16, 5, 0x4001, 0x7fff, 0x8001] {
        let snapshots = simulate_generations::<BoardFrance>(
            (0..24).map(|round| (if round < 12 { 0xf } else { 0x7 }, 1)),
            |round, _| (u32::from_be_bytes(*b"GPS\0"),
                        if round < 12 { SECOND as i64 } else { 0 }, 0, 0),
            0,
            |round| (current, if round < 12 { 1 } else { current }),
            |_| SECOND / 100,
            |_, _| false,
        );
        assert!(snapshots[..12].iter().all(|s| !s.0 && s.1 & 63 == 16));
        if current < 0x8000 {
            assert!(snapshots[21..].iter().all(|s| s.0 && s.1 == 2));
        } else {
            assert!(snapshots.iter().all(|s| !s.0 && s.1 & 63 == 16));
        }
    }
}

#[test]
fn retained_best_rejects_unstable_majorities_in_either_arrival_order() {
    // Four empty slots add 0.9375 s of dispersion. With the three other
    // offsets 1 s from the best, all four sources exceed MAXDIST.
    for winner in [0u64, 3] {
        let trace = simulate_generations::<BoardFrance>(
            [(15, 1); 4],
            |round, _| (u32::from_be_bytes(*b"GPS\0"),
                        if round == winner { 0 } else { SECOND as i64 }, 0, 0),
            0,
            |_| (1, 1),
            |round| (1 + (round + 4 - winner) % 4) * (SECOND / 1000),
            |_, _| false,
        );
        assert!(trace.iter().all(|s| !s.0 && s.1 & 63 == 16), "winner {winner}: {trace:?}");
    }
}
