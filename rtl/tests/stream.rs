// SPDX-License-Identifier: Apache-2.0
//! Reference producer/consumer of the frame-stream contract (T0.1).
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/word_io.rs"]
mod word_io;
use ntp_fpga::stream32::FrameWord32;
use crate::cosim::Running;
use ntp_fpga::stream::{FrameByte, FrameCounter, MAX_FRAME};
use txhdl::comp::{chan, DefaultClock, Unit};
use txhdl::types::U;

fn run(frames: &[usize]) -> Vec<u128> {
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (lens_tx, lens) = chan::<U<16>, DefaultClock>();
    let mut c = FrameCounter::default();
    let mut sim = Running::new(crate::cosim::replay_run!(c, rx, lens_tx));
    let mut bytes: Vec<FrameWord32> = Vec::new();
    for &n in frames {
        let data: Vec<u8> = (0..n).map(|i| i as u8).collect();
        let mut offset = 0;
        while offset < n {
            let (word, next) = word_io::beat(&data, offset, false);
            bytes.push(word);
            offset = next;
        }
    }
    let mut next = 0;
    let mut got = Vec::new();
    for _ in 0..bytes.len() + 10 {
        if next < bytes.len() && tx.ready().to_bool() {
            tx.send(bytes[next]);
            next += 1;
        }
        if let Some(l) = lens.recv() {
            got.push(l.raw());
        }
        sim.cycle();
    }
    got
}

#[test]
fn frame_lengths_are_reported() {
    assert_eq!(run(&[60, 1, MAX_FRAME, 64]), vec![60, 1, MAX_FRAME as u128, 64]);
}

#[test]
fn frame_byte_roundtrip() {
    let b = FrameByte::new(0xAB, true, true);
    assert_eq!(b.data.raw(), 0xAB);
    assert!(b.last.to_bool() && b.err.to_bool());
}
