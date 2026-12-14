// SPDX-License-Identifier: Apache-2.0
use ntp_fpga::{rx_word_fifo::RxWordFifo, stream32::FrameWord32};
use txhdl::comp::{chan, join2, Clock, Running, Unit};
use txhdl::types::{Bit, U};

struct WriteClock;
impl Clock for WriteClock {
    const NAME: &'static str = "write";
    const PERIOD: u64 = 3;
}

struct ReadClock;
impl Clock for ReadClock {
    const NAME: &'static str = "read";
    const PERIOD: u64 = 5;
    const PHASE: u64 = 1;
}

fn word(i: u32) -> FrameWord32 {
    let last = i % 7 == 6;
    FrameWord32 {
        data: U::from(i.wrapping_mul(0x9e3779b9)),
        keep: U::from(if last { [8u8, 12, 14, 15][i as usize % 4] } else { 15 }),
        last: Bit::from_bool(last),
        err: Bit::from_bool(last && i % 3 == 0),
    }
}

#[test]
fn fills_stalls_and_wraps_with_unrelated_clocks() {
    const WORDS: u32 = 4095;
    let (inp, read_inp) = chan::<FrameWord32, WriteClock>();
    let (write_out, out) = chan::<FrameWord32, ReadClock>();
    let mut fifo = RxWordFifo::default();
    let (mut sent, mut received) = (0, 0);
    let mut backpressure = false;
    {
        let mut sim = Running::new(join2(
            join2(
                async {
                    loop {
                        WriteClock::rising().await;
                        if sent < WORDS {
                            if inp.ready().to_bool() {
                                inp.send(word(sent));
                                sent += 1;
                            } else {
                                backpressure = true;
                            }
                        }
                    }
                },
                fifo.run(read_inp, write_out),
            ),
            async {
                let mut cycles = 0u32;
                loop {
                    ReadClock::rising().await;
                    cycles += 1;
                    if cycles > 500 && cycles % 23 < 17 {
                        if let Some(actual) = out.recv() {
                            assert!(received < WORDS);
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
        for _ in 0..40_000 {
            sim.step();
        }
    }
    assert!(backpressure);
    assert_eq!((sent, received), (WORDS, WORDS));
}
