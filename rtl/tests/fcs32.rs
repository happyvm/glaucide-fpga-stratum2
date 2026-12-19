#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::fcs32::{FcsAppend32, FcsCheck32};
use ntp_fpga::stream::Ts;
use ntp_fpga::stream32::FrameWord32;
use txhdl::comp::{chan, DefaultClock, Unit};
use txhdl::types::{Bit, U};
fn checksum(b: &[u8]) -> u32 {
    let mut c = !0u32;
    for &x in b {
        c ^= x as u32;
        for _ in 0..8 {
            c = (c >> 1) ^ if c & 1 != 0 { 0xedb88320 } else { 0 };
        }
    }
    !c
}
fn words(b: &[u8], err: bool) -> Vec<FrameWord32> {
    b.chunks(4)
        .enumerate()
        .map(|(i, c)| {
            let mut d = 0xaabbccddu32;
            for (j, &x) in c.iter().enumerate() {
                d = (d & !(255u32 << (24 - j * 8))) | ((x as u32) << (24 - j * 8));
            }
            FrameWord32 {
                data: U::from(d),
                keep: U::from((0xf0u8 >> c.len()) & 15),
                last: Bit::from_bool(i * 4 + c.len() == b.len()),
                err: Bit::from_bool(err && i * 4 + c.len() == b.len()),
            }
        })
        .collect()
}
fn receive(w: FrameWord32, open: &mut Vec<u8>, got: &mut Vec<(Vec<u8>, bool)>) {
    let n = (w.keep.raw() as u8).count_ones();
    assert!(w.last.to_bool() || n == 4);
    for j in 0..n {
        open.push((w.data.raw() >> (24 - j * 8)) as u8);
    }
    if w.last.to_bool() {
        got.push((std::mem::take(open), w.err.to_bool()));
    }
}
#[test]
fn append_all_lengths_padding_tail_masks_and_independent_crc() {
    let (it, ir) = chan::<FrameWord32, DefaultClock>();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let mut dut = FcsAppend32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, ir, ot));
    let mut input = Vec::new();
    let mut want = Vec::new();
    for n in 1..=1514 {
        let mut b: Vec<u8> = (0..n).map(|p| (n * 13 + p * 71) as u8).collect();
        let err = n % 11 == 0;
        input.extend(words(&b, err));
        if err {
            b[n - 1] = 0;
        } else {
            b.resize(n.max(60), 0);
            let c = checksum(&b);
            b.extend(c.to_le_bytes());
        }
        want.push((b, err));
    }
    let (mut sent, mut got, mut open) = (0, Vec::new(), Vec::new());
    for t in 0..2_000_000 {
        if sent < input.len() && t % 11 != 3 && it.ready().to_bool() {
            it.send(input[sent]);
            sent += 1;
        }
        if t % 13 > 3 {
            if let Some(w) = or.recv() {
                receive(w, &mut open, &mut got);
            }
        }
        sim.cycle();
        if got.len() == want.len() {
            break;
        }
    }
    assert_eq!(sent, input.len());
    assert_eq!(got, want);
}
#[test]
fn check_every_tail_bad_fcs_input_error_runts_and_timestamp_pairing() {
    let (it, ir) = chan::<FrameWord32, DefaultClock>();
    let (st, sr) = chan::<Ts, DefaultClock>();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let (tt, tr) = chan::<Ts, DefaultClock>();
    let mut dut = FcsCheck32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (ir, sr), (ot, tt)));
    let mut input = Vec::new();
    let mut want = Vec::new();
    let mut stamps = Vec::new();
    let mut expected_stamps = Vec::new();
    for id in 0..1600usize {
        // RX delivers at most 1518 bytes including FCS; MII tests cover oversized inputs.
        let n = if id < 4 { id + 1 } else { 5 + (id * 73) % 1510 };
        let mut b: Vec<u8> = (0..n).map(|p| (p * 71 + id * 13) as u8).collect();
        let err = id % 13 == 0;
        stamps.push(U::<64>::from(id as u64 + 1));
        if id >= 4 {
            let c = checksum(&b);
            let payload = b.clone();
            b.extend(c.to_le_bytes());
            let corrupt = id % 7 == 0;
            if corrupt {
                let last = b.len() - 1;
                b[last] ^= 1;
            }
            want.push((payload, err || corrupt));
            expected_stamps.push(id as u128 + 1);
        }
        input.extend(words(&b, err));
    }
    let (mut sent, mut stamp_i, mut got, mut open, mut actual_stamps) =
        (0, 0, Vec::new(), Vec::new(), Vec::new());
    for t in 0..2_000_000 {
        if sent < input.len() && t % 11 != 3 && it.ready().to_bool() {
            it.send(input[sent]);
            sent += 1;
        }
        if stamp_i < stamps.len() && st.ready().to_bool() {
            st.send(stamps[stamp_i]);
            stamp_i += 1;
        }
        if t % 13 > 3 {
            if let Some(w) = or.recv() {
                receive(w, &mut open, &mut got);
            }
        }
        if t % 17 > 6 {
            if let Some(s) = tr.recv() {
                actual_stamps.push(s.raw());
            }
        }
        sim.cycle();
        if got.len() == want.len() && actual_stamps.len() == expected_stamps.len() {
            break;
        }
    }
    assert_eq!(got, want);
    assert_eq!(actual_stamps, expected_stamps);
}
#[test]
fn lowers_native_crc_and_tail_logic() {
    assert!(crate::cosim::generated("append32", FcsAppend32::verilog("append32")).contains("module append32("));
    assert!(crate::cosim::generated("check32", FcsCheck32::verilog("check32")).contains("module check32("));
}
