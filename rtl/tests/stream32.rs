// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::stream::FrameByte;
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use txhdl::comp::{chan, join2, DefaultClock, Unit};
use txhdl::types::{Bit, U};

fn b(i: usize, last: bool, err: bool) -> FrameByte {
    FrameByte {
        data: U::from((i.wrapping_mul(71) ^ 0xa5) as u8),
        last: Bit::from_bool(last),
        err: Bit::from_bool(err),
    }
}

#[test]
fn pack_all_remainders_with_independent_stalls() {
    let (tx, rx) = chan::<FrameByte, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let mut dut = Pack32::<DefaultClock>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, rx, otx));
    let lengths = [
        1, 2, 3, 4, 5, 7, 8, 9, 47, 48, 49, 60, 61, 62, 63, 64, 65, 1517, 1518,
    ];
    let mut want = Vec::new();
    let mut input = Vec::new();
    for (f, n) in lengths.into_iter().enumerate() {
        let err = f % 3 == 0;
        for i in 0..n {
            input.push(b(i, i + 1 == n, err && i + 1 == n));
        }
        for k in (0..n).step_by(4) {
            let count = (n - k).min(4);
            let mut data = 0u32;
            for j in 0..count {
                data |= (b(k + j, false, false).data.raw() as u32) << (24 - 8 * j);
            }
            want.push((
                data,
                ((0xf0u8 >> count) & 15),
                k + count == n,
                err && k + count == n,
            ));
        }
    }
    let (mut sent, mut got) = (0, Vec::new());
    for t in 0..100_000 {
        if t % 11 != 3 && sent < input.len() && tx.ready().to_bool() {
            tx.send(input[sent]);
            sent += 1;
        }
        if t % 17 > 5 {
            if let Some(w) = orx.recv() {
                got.push((
                    w.data.raw() as u32,
                    w.keep.raw() as u8,
                    w.last.to_bool(),
                    w.err.to_bool(),
                ));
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
fn round_trip_preserves_back_to_back_frames_and_err() {
    let (tx, rx) = chan::<FrameByte, DefaultClock>();
    let (wtx, wrx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameByte, DefaultClock>();
    let mut pack = Pack32::<DefaultClock>::default();
    let mut unpack = Unpack32::<DefaultClock>::default();
    let mut sim = Running::new(join2(crate::cosim::replay_run!(pack, rx, wtx), crate::cosim::replay_run!(unpack, wrx, otx)));
    let mut input = Vec::new();
    for n in 1..=79 {
        for i in 0..n {
            input.push(b(i, i + 1 == n, n % 5 == 0 && i + 1 == n));
        }
    }
    let (mut sent, mut got) = (0, Vec::new());
    for t in 0..100_000 {
        if t % 13 != 0 && sent < input.len() && tx.ready().to_bool() {
            tx.send(input[sent]);
            sent += 1;
        }
        if t % 19 > 8 {
            if let Some(v) = orx.recv() {
                got.push(v);
            }
        }
        sim.cycle();
        if got.len() == input.len() {
            break;
        }
    }
    assert_eq!(got.len(), input.len());
    for (x, y) in got.iter().zip(input.iter()) {
        assert_eq!((x.data, x.last, x.err), (y.data, y.last, y.err));
    }
}

#[test]
fn unpack_sustains_one_byte_per_cycle_across_word_boundaries() {
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameByte, DefaultClock>();
    let mut dut = Unpack32::<DefaultClock>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, rx, otx));
    let (mut sent, mut got) = (0, Vec::new());
    for t in 0..2000 {
        if sent < 128 && tx.ready().to_bool() {
            tx.send(FrameWord32 {
                data: U::from(0x01234567u32),
                keep: U::from(15u8),
                last: Bit::from_bool(sent == 127),
                err: Bit::Zero,
            });
            sent += 1;
        }
        if let Some(v) = orx.recv() {
            got.push((t, v));
        }
        sim.cycle();
        if got.len() == 512 {
            break;
        }
    }
    assert_eq!(got.len(), 512);
    for (i, (t, v)) in got.iter().enumerate() {
        assert_eq!(*t, got[0].0 + i);
        assert_eq!(v.data.raw(), [1, 0x23, 0x45, 0x67][i % 4]);
        assert_eq!(v.last.to_bool(), i == 511);
        assert!(!v.err.to_bool());
    }
}
