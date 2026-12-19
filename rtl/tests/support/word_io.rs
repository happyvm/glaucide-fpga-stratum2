// SPDX-License-Identifier: Apache-2.0
//! Convert packet bytes to and from the native testbench word interface.
use ntp_fpga::stream::FrameByte;
use ntp_fpga::stream32::FrameWord32;
use txhdl::types::{Bit, U};

pub fn beat(bytes: &[u8], offset: usize, err: bool) -> (FrameWord32, usize) {
    let n = (bytes.len() - offset).min(4);
    assert!(n != 0);
    let mut data = [0; 4];
    data[..n].copy_from_slice(&bytes[offset..offset + n]);
    let next = offset + n;
    let last = next == bytes.len();
    (FrameWord32 {
        data: U::from(u32::from_be_bytes(data)),
        keep: U::from(0x0fu8 & (0x0fu8 << (4 - n))),
        last: Bit::from_bool(last),
        err: Bit::from_bool(last && err),
    }, next)
}

pub fn bytes(word: FrameWord32) -> Vec<FrameByte> {
    let keep = word.keep.raw() as u8;
    assert!(matches!(keep, 8 | 12 | 14 | 15));
    assert!(word.last.to_bool() || keep == 15);
    assert!(!word.err.to_bool() || word.last.to_bool());
    let n = keep.count_ones() as usize;
    let data = (word.data.raw() as u32).to_be_bytes();
    data[..n].iter().enumerate().map(|(i, &byte)| {
        let last = word.last.to_bool() && i + 1 == n;
        FrameByte::new(byte, last, last && word.err.to_bool())
    }).collect()
}
