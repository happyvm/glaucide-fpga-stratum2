// SPDX-License-Identifier: Apache-2.0
//! Byte-oriented test interfaces around the production word transport.
use ntp_fpga::native_transport32::{RxNative32, TxNative32};
use ntp_fpga::stream::{FrameByte, RxStamp, Ts};
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use ntp_fpga::tx_words32::TxCompletion;
use txhdl::comp::{chan, join2, signal, Clock, In, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace)]
pub struct RxTransport32<R: Clock, S: Clock> {
    path: RxNative32<R, S>,
    unpack: Unpack32<S>,
}

impl<R: Clock, S: Clock> Default for RxTransport32<R, S> {
    fn default() -> Self {
        Self {
            path: Default::default(),
            unpack: Default::default(),
        }
    }
}

#[lower]
impl<R: Clock, S: Clock>
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>), (Tx<FrameByte, S>, Tx<RxStamp, S>)>
    for RxTransport32<R, S>
{
    async fn run(
        &mut self,
        (raw, sfd, time): (Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>),
        (frames, stamps): (Tx<FrameByte, S>, Tx<RxStamp, S>),
    ) {
        let (words_tx, words_rx) = chan::<FrameWord32, S>();
        join2(
            self.path.run((raw, sfd, time), (words_tx, stamps)),
            self.unpack.run(words_rx, frames),
        )
        .await;
    }
}

#[derive(Trace)]
struct StampOnly<S: Clock> {
    clock: std::marker::PhantomData<S>,
}

impl<S: Clock> Default for StampOnly<S> {
    fn default() -> Self {
        Self {
            clock: std::marker::PhantomData,
        }
    }
}

#[lower]
impl<S: Clock> Unit<Rx<TxCompletion, S>, Tx<Ts, S>> for StampOnly<S> {
    async fn run(&mut self, input: Rx<TxCompletion, S>, stamps: Tx<Ts, S>) {
        loop {
            S::rising().await;
            let fire = stamps.ready() & Bit::from(input.peek().is_some());
            let event = input.head();
            if fire.to_bool() {
                stamps.send(event.stamp);
            }
            let _ = input.recv_if(fire);
        }
    }
}

#[derive(Trace)]
pub struct TxTransport32<S: Clock, C: Clock> {
    pack: Pack32<S>,
    path: TxNative32<S, C>,
    stamp_only: StampOnly<S>,
}

impl<S: Clock, C: Clock> Default for TxTransport32<S, C> {
    fn default() -> Self {
        Self {
            pack: Default::default(),
            path: Default::default(),
            stamp_only: Default::default(),
        }
    }
}

#[lower]
impl<S: Clock, C: Clock>
    Unit<(Rx<FrameByte, S>, In<U<96>, S>, In<Bit, C>, In<Bit, C>), (Tx<Ts, S>, Tx<FrameByte, C>)>
    for TxTransport32<S, C>
{
    async fn run(
        &mut self,
        (frames, time, sfd, underrun): (Rx<FrameByte, S>, In<U<96>, S>, In<Bit, C>, In<Bit, C>),
        (stamps, out): (Tx<Ts, S>, Tx<FrameByte, C>),
    ) {
        let (words_tx, words_rx) = chan::<FrameWord32, S>();
        let (completion_tx, completion_rx) = chan::<TxCompletion, S>();
        let (nd_sfd, _nd) = signal::<Bit, S>();
        let (mute, _unused) = signal::<Bit, C>();
        join2(
            self.pack.run(frames, words_tx),
            join2(
                self.path
                    .run((words_rx, time, sfd, underrun), (completion_tx, out, mute, nd_sfd)),
                self.stamp_only.run(completion_rx, stamps),
            ),
        )
        .await;
    }
}
