// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::{rx_word_fifo::RxWordFifoOf, stream32::FrameWord32};
use txhdl::comp::{chan, join2, Clock, Unit};
use txhdl::types::{Bit, U};

struct Fast;
impl Clock for Fast {
    const NAME: &'static str = "fast";
    const PERIOD: u64 = 3;
}

struct Slow;
impl Clock for Slow {
    const NAME: &'static str = "slow";
    const PERIOD: u64 = 5;
    const PHASE: u64 = 1;
}

fn word(i: u32) -> FrameWord32 {
    let last = i % 7 == 6;
    FrameWord32 {
        data: U::from(i.wrapping_mul(0x9e3779b9)),
        keep: U::from(if last {
            [8u8, 12, 14, 15][i as usize % 4]
        } else {
            15
        }),
        last: Bit::from_bool(last),
        err: Bit::from_bool(last && i % 3 == 0),
    }
}

fn exercise<W: Clock, R: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize>(
    words: u32,
    ticks: usize,
    write: impl Fn(u32) -> bool,
    read: impl Fn(u32) -> bool,
) -> bool {
    let (inp, read_inp) = chan::<FrameWord32, W>();
    let (write_out, out) = chan::<FrameWord32, R>();
    let mut fifo = RxWordFifoOf::<W, R, ADDR, DEPTH, PTR>::default();
    let (mut sent, mut received) = (0, 0);
    let mut backpressure = false;
    {
        let mut sim = Running::new(join2(
            join2(
                async {
                    let mut cycles = 0u32;
                    loop {
                        W::rising().await;
                        cycles += 1;
                        if sent < words && write(cycles) {
                            if inp.ready().to_bool() {
                                inp.send(word(sent));
                                sent += 1;
                            } else {
                                backpressure = true;
                            }
                        }
                    }
                },
                crate::cosim::replay_run!(fifo, read_inp, write_out),
            ),
            async {
                let mut cycles = 0u32;
                loop {
                    R::rising().await;
                    cycles += 1;
                    if read(cycles) {
                        if let Some(actual) = out.recv() {
                            assert!(received < words, "extra word after drain");
                            let expected = word(received);
                            assert_eq!(actual.data.raw(), expected.data.raw());
                            assert_eq!(actual.keep.raw(), expected.keep.raw());
                            assert_eq!(actual.last.to_bool(), expected.last.to_bool());
                            assert_eq!(actual.err.to_bool(), expected.err.to_bool());
                            received += 1;
                        }
                    }
                }
            },
        ));
        for _ in 0..ticks {
            sim.step();
        }
    }
    assert_eq!((sent, received), (words, words));
    backpressure
}

#[test]
fn fills_stalls_and_wraps_with_unrelated_clocks() {
    assert!(exercise::<Fast, Slow, 9, 512, 10>(
        4095,
        40_000,
        |_| true,
        |cycle| cycle > 500 && cycle % 23 < 17,
    ));
}

#[test]
fn empty_prefetch_restarts_after_idle_across_pointer_wraps() {
    // Alternate isolated words and seven-word bursts. The fast reader drains
    // the prefetch register between them, including at the 10-bit rollover.
    assert!(!exercise::<Slow, Fast, 9, 512, 10>(
        2049,
        45_000,
        |cycle| matches!(cycle % 32, 1 | 17..=23),
        |_| true,
    ));
}

#[test]
fn split_depth_fills_stalls_and_wraps_with_unrelated_clocks() {
    assert!(exercise::<Fast, Slow, 11, 2048, 12>(
        8193,
        110_000,
        |_| true,
        |cycle| cycle > 2400 && cycle % 23 < 17,
    ));
}
