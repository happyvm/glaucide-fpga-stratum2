// SPDX-License-Identifier: Apache-2.0
//! Native receive FIFO with a synchronous prefetch port for block RAM.
use crate::stream32::FrameWord32;
use txhdl::comp::{join2, Clock, Mem, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{lower, with, Trace};

pub type RxWordFifo<W, R> = RxWordFifoOf<W, R, 9, 512, 10>;

/// ADDR is log2(DEPTH), and PTR includes the wrap bit.
#[derive(Trace)]
pub struct RxWordFifoOf<W: Clock, R: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize>
{
    #[ram_style("block")]
    pub mem: Mem<FrameWord32, DEPTH, W>,
    pub wbin: Reg<U<PTR>, W>,
    pub wgray: Reg<U<PTR>, W>,
    #[async_reg]
    pub rgray_w1: Reg<U<PTR>, W>,
    #[async_reg]
    pub rgray_w2: Reg<U<PTR>, W>,
    pub rbin: Reg<U<PTR>, R>,
    pub rgray: Reg<U<PTR>, R>,
    #[async_reg]
    pub wgray_r1: Reg<U<PTR>, R>,
    #[async_reg]
    pub wgray_r2: Reg<U<PTR>, R>,
    pub word: Reg<FrameWord32, R>,
    pub valid: Reg<Bit, R>,
}

impl<W: Clock, R: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize> Default
    for RxWordFifoOf<W, R, ADDR, DEPTH, PTR>
{
    fn default() -> Self {
        assert!(ADDR >= 1 && DEPTH == 1 << ADDR && PTR == ADDR + 1);
        Self {
            mem: Mem::default(),
            wbin: Reg::default(),
            wgray: Reg::default(),
            rgray_w1: Reg::default(),
            rgray_w2: Reg::default(),
            rbin: Reg::default(),
            rgray: Reg::default(),
            wgray_r1: Reg::default(),
            wgray_r2: Reg::default(),
            word: Reg::default(),
            valid: Reg::default(),
        }
    }
}

#[lower]
impl<W: Clock, R: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize>
    Unit<Rx<FrameWord32, W>, Tx<FrameWord32, R>> for RxWordFifoOf<W, R, ADDR, DEPTH, PTR>
{
    async fn run(&mut self, inp: Rx<FrameWord32, W>, out: Tx<FrameWord32, R>) {
        join2(
            async {
                loop {
                    W::rising().await;
                    let wbin = self.wbin.get();
                    let wrap_gray = U::<PTR>::from((DEPTH | (DEPTH >> 1)) as u64);
                    let full = Bit::from(self.wgray.get() == (self.rgray_w2.get() ^ wrap_gray));
                    let push = inp.peek().is_some() & !full;
                    let word = inp.recv_if(!full).unwrap_or_default();
                    let next = wbin + 1u8;
                    with!(self <= {
                        push ? mem.at(wbin.slice::<0, ADDR>()): word,
                        push ? {wbin:next,wgray:next ^ (next >> 1u32)},
                        rgray_w1: self.rgray.get(),
                        rgray_w2: self.rgray_w1.get(),
                    });
                }
            },
            async {
                loop {
                    R::rising().await;
                    let rbin = self.rbin.get();
                    let valid = self.valid.get();
                    let send = valid & out.ready();
                    if send.to_bool() {
                        out.send(self.word.get());
                    }
                    // Release the memory slot only when its word is captured.
                    // While blocked, the prefetched word and pointer hold.
                    let fetch = (!valid | send) & Bit::from(self.rgray.get() != self.wgray_r2.get());
                    let next = rbin + 1u8;
                    with!(self <= {
                        fetch ? {word:self.mem.read(rbin.slice::<0, ADDR>()),rbin:next,rgray:next ^ (next >> 1u32)},
                        valid: fetch | (valid & !send),
                        wgray_r1: self.wgray.get(),
                        wgray_r2: self.wgray_r1.get(),
                    });
                }
            },
        )
        .await;
    }
}
