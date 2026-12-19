// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::csum::CsumOut;
use ntp_fpga::csum32::Csum32;
use ntp_fpga::stream32::FrameWord32;
use txhdl::comp::{chan, DefaultClock, Unit};
use txhdl::types::{Bit, U};

use txhdl::comp::Clock;
crate::cosim::replay_combination!(csum16_add, ntp_fpga::csum::csum16_add, (acc: U<16>, word: U<16>) -> U<16>);
crate::cosim::replay_combination!(csum16_ok_after_add, ntp_fpga::csum::csum16_ok_after_add, (acc: U<16>, word: U<16>) -> Bit);

fn reference(bytes: &[u8], seed: u16) -> (u16, bool) {
    let mut s = seed as u32;
    for w in bytes.chunks(2) {
        s += ((w[0] as u32) << 8) | w.get(1).copied().unwrap_or(0) as u32;
    }
    while s >> 16 != 0 {
        s = (s & 65535) + (s >> 16);
    }
    (!(s as u16), s == 65535)
}
fn beats(bytes: &[u8]) -> Vec<FrameWord32> {
    bytes
        .chunks(4)
        .enumerate()
        .map(|(i, w)| {
            let mut d = 0xdeadbeefu32;
            for (j, b) in w.iter().enumerate() {
                let sh = 24 - 8 * j;
                d = (d & !(255u32 << sh)) | ((*b as u32) << sh);
            }
            FrameWord32 {
                data: U::from(d),
                keep: U::from(((0xf0u8 >> w.len()) & 15) as u8),
                last: Bit::from_bool(i * 4 + w.len() == bytes.len()),
                err: Bit::Zero,
            }
        })
        .collect()
}
fn exercise(frames: Vec<(Vec<u8>, u16)>, stall: bool, continuous: bool) {
    let input: Vec<_> = frames.iter().flat_map(|(v, _)| beats(v)).collect();
    let want: Vec<_> = frames.iter().map(|(v, s)| reference(v, *s)).collect();
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (stx, srx) = chan::<U<16>, DefaultClock>();
    let (otx, orx) = chan::<CsumOut, DefaultClock>();
    let mut dut = Csum32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (rx, srx), otx));
    let (mut wi, mut si) = (0, 0);
    let mut got = Vec::new();
    let mut accepted = Vec::new();
    for t in 0..input.len() * 6 + 1000 {
        if wi < input.len() && tx.ready().to_bool() && (!stall || t % 11 != 3) {
            tx.send(input[wi]);
            wi += 1;
            accepted.push(t);
        }
        if si < frames.len() && stx.ready().to_bool() && (!stall || t % 7 > 1) {
            stx.send(U::from(frames[si].1));
            si += 1;
        }
        if !stall || t % 29 > 8 {
            if let Some(v) = orx.recv() {
                got.push((v.sum.raw() as u16, v.ok.to_bool()));
            }
        }
        sim.cycle();
        if got.len() == want.len() {
            break;
        }
    }
    assert_eq!(wi, input.len());
    assert_eq!(si, frames.len());
    assert_eq!(got, want);
    if continuous {
        for (i, t) in accepted.iter().enumerate() {
            assert_eq!(*t, accepted[0] + i, "input bubble at beat {i}");
        }
    }
}

#[test]
fn all_lengths_and_tail_masks_match_reference_under_stalls() {
    exercise(
        (1..=1518)
            .map(|n| {
                (
                    (0..n).map(|i| (i * 71 + n * 13) as u8).collect(),
                    (n * 1777) as u16,
                )
            })
            .collect(),
        true,
        false,
    );
}
#[test]
fn native_word_rate_and_back_to_back_single_beat_packets() {
    exercise(
        (0..32)
            .map(|k| ((0..1500).map(|i| (i + k * 19) as u8).collect(), k * 173))
            .collect(),
        false,
        true,
    );
    exercise(
        (0..128).map(|k| (vec![k as u8], k * 111)).collect(),
        false,
        true,
    );
}
#[test]
fn zero_and_negative_zero_remain_distinct() {
    exercise(
        vec![
            (vec![0; 4], 0),
            (vec![255; 4], 0),
            (vec![0; 3], 65535),
            (vec![0], 0),
            (vec![255], 255),
            (vec![255; 1518], 65535),
            (vec![0; 1518], 0),
        ],
        true,
        false,
    );
}

#[test]
fn compact_folded_add_matches_reference_at_carry_boundaries() {
    for a in [0u16, 1, 32767, 32768, 65534, 65535] {
        for w in 0..=65535u32 {
            let bytes = (w as u16).to_be_bytes();
            let (sum, ok) = reference(&bytes, a);
            assert_eq!(csum16_add(U::from(a), U::from(w as u16)).raw() as u16, !sum);
            assert_eq!(
                csum16_ok_after_add(U::from(a), U::from(w as u16)).to_bool(),
                ok
            );
        }
    }
}
#[test]
fn lowers_to_word_ports() {
    let v = crate::cosim::generated("csum32", Csum32::verilog("csum32"));
    assert!(v.contains("[37:0]"));
    assert!(v.contains("[15:0]"));
}
