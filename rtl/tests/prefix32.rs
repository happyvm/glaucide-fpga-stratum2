#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::prefix32::{PrefixHead32, PrefixStrip32};
use ntp_fpga::stream32::FrameWord32;
use txhdl::comp::{chan, DefaultClock, Unit};
use txhdl::types::{Bit, U};

fn exercise<const L: usize, const SUM_BITS: usize>() {
    let lengths: Vec<usize> = (1..=L + 17)
        .chain([47, 48, 49, 60, 61, 62, 63, 64, 1517, 1518, L])
        .collect();
    let mut input = Vec::new();
    let mut expected = Vec::new();
    let mut expected_heads = Vec::new();
    let mut expected_sums = Vec::new();
    for (id, &len) in lengths.iter().enumerate() {
        let bytes: Vec<u8> = if id + 1 == lengths.len() {
            vec![0xff; len]
        } else {
            (0..len).map(|p| (p * 71 + id * 13) as u8).collect()
        };
        let error = id % 3 == 0;
        for at in (0..len).step_by(4) {
            let n = (len - at).min(4);
            let mut data = 0xaabbccddu32;
            for j in 0..n {
                data =
                    (data & !(255u32 << (24 - j * 8))) | ((bytes[at + j] as u32) << (24 - j * 8));
            }
            input.push(FrameWord32 {
                data: U::from(data),
                keep: U::from(((0xf0u8 >> n) & 15) as u8),
                last: Bit::from_bool(at + n == len),
                err: Bit::from_bool(error && at + n == len),
            });
        }
        expected_heads.push((len >= L, len > L));
        if len >= L {
            expected_sums.push(
                bytes[..L]
                    .chunks(2)
                    .map(|p| ((p[0] as u32) << 8) | p.get(1).copied().unwrap_or(0) as u32)
                    .sum::<u32>(),
            );
        }
        if len > L {
            expected.push((bytes[L..].to_vec(), error));
        }
    }
    let (it, ir) = chan::<FrameWord32, DefaultClock>();
    let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let mut dut = PrefixStrip32::<L, SUM_BITS>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, ir, (ht, ot)));
    let mut sent = 0;
    let mut heads = Vec::new();
    let mut sums = Vec::new();
    let mut got = Vec::new();
    let mut open = Vec::new();
    for t in 0..100_000 {
        if sent < input.len() && t % 7 != 2 && it.ready().to_bool() {
            it.send(input[sent]);
            sent += 1;
        }
        if t % 11 > 3 {
            if let Some(h) = hr.recv() {
                heads.push((h.complete.to_bool(), h.payload.to_bool()));
                if h.complete.to_bool() {
                    sums.push(h.sum.raw() as u32);
                }
            }
        }
        if t % 13 > 4 {
            if let Some(w) = or.recv() {
                let n = (w.keep.raw() as u8).count_ones() as usize;
                assert!(w.last.to_bool() || n == 4);
                for j in 0..n {
                    open.push((w.data.raw() >> (24 - j * 8)) as u8);
                }
                if w.last.to_bool() {
                    got.push((std::mem::take(&mut open), w.err.to_bool()));
                }
            }
        }
        sim.cycle();
        if sent == input.len() && heads.len() == expected_heads.len() && got.len() == expected.len()
        {
            break;
        }
    }
    assert_eq!(sent, input.len());
    assert_eq!(heads, expected_heads);
    assert_eq!(sums, expected_sums);
    assert_eq!(got, expected);
}
#[test]
fn ethernet_unaligned_every_tail_and_stalls() {
    exercise::<14, 32>();
}
#[test]
fn ipv4_aligned_every_tail_and_stalls() {
    exercise::<20, 20>();
}
#[test]
fn ipv6_aligned_every_tail_and_stalls() {
    exercise::<40, 32>();
}
#[test]
fn udp_aligned_every_tail_and_stalls() {
    exercise::<8, 32>();
}
#[test]
fn lowers_native_word_alignment() {
    assert!(crate::cosim::generated("strip14", PrefixStrip32::<14>::verilog("strip14")).contains("module strip14("));
}
