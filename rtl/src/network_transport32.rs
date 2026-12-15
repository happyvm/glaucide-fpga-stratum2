// SPDX-License-Identifier: Apache-2.0
//! Wide frame transport between PHY and protocol engines.
//!
//! Pack before the receive CDC and unpack after it; transmit commit memory
//! stores four bytes per entry. SFD events use their own unchanged CDC, so a
//! short final beat or payload back-pressure cannot move the RX timestamp.
//! The protocol-facing ports are currently bytes: this module alone does not
//! make IPv4/IPv6/UDP/NTP engines capable of gigabit at a 50 MHz system clock.
use crate::rx_path::{CreditCdc, EventCdc, RxEgress, RxIngress};
use crate::stream::{FrameByte, Ts};
use crate::stream32::{FrameWord32, Pack32, Unpack32};
use crate::tx_words32::{TxCompletion, TxWords32G};
use txhdl::comp::trace::Traceable;
use txhdl::comp::{chan, join2, Clock, In, Rx, Tx, Unit};
use txhdl::netlist::{Lower, Port};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};
use txhdl_parts::cdc::ChanCdc;

/// Compile-time transport selection, shared by simulation and synthesis.
pub trait NetworkMode<R: Clock, T: Clock> {
    type Udp4: Unit<(Rx<crate::ipv4_rx::IpMeta>, Rx<FrameByte>), (Tx<crate::stream::Meta>, Tx<FrameByte>)>
        + Default
        + Traceable
        + Lower
        + Port;
    type Udp6: Unit<(Rx<crate::ipv6_rx::Ip6Meta>, Rx<FrameByte>), (Tx<crate::stream::Meta>, Tx<FrameByte>)>
        + Default
        + Traceable
        + Lower
        + Port;
    type Receive: Unit<(Rx<FrameByte, R>, In<Bit, R>, In<U<96>>), (Tx<FrameByte>, Tx<Ts>)>
        + Default
        + Traceable
        + Lower
        + Port;
    type Transmit: Unit<(Rx<FrameByte>, In<U<96>>, In<Bit, T>, In<Bit, T>), (Tx<Ts>, Tx<FrameByte, T>)>
        + Default
        + Traceable
        + Lower
        + Port;
    /// Extra calibrated idle transmit latency, in NTP 32.32 units.
    const TX_ADJ: u64;
}
pub struct ByteNetwork;
pub struct WordNetwork32;
pub struct WordUdpNetwork32;
impl<R: Clock, T: Clock> NetworkMode<R, T> for ByteNetwork {
    type Udp4 = crate::udp4_rx::Udp4Rx;
    type Udp6 = crate::udp6_rx::Udp6Rx;
    type Receive = crate::rx_path::RxPath<R, txhdl::comp::DefaultClock>;
    type Transmit = crate::top::TxPathOf<T>;
    const TX_ADJ: u64 = 0;
}
impl<R: Clock, T: Clock> NetworkMode<R, T> for WordNetwork32 {
    type Udp4 = crate::udp4_rx::Udp4Rx;
    type Udp6 = crate::udp6_rx::Udp6Rx;
    type Receive = RxTransport32<R, txhdl::comp::DefaultClock>;
    type Transmit = TxTransport32<txhdl::comp::DefaultClock, T>;
    // At nominal SYS=100 MHz and MII=25 MHz, the pack/unpack stages add
    // 100 ns. Independently swept client T1 and server T3 integration tests
    // calibrate this; RX SFD capture and TX SFD stamp bias do not change.
    const TX_ADJ: u64 = crate::ntp_reply_route::ps_to_ntp(100_000);
}

impl<R: Clock, T: Clock> NetworkMode<R, T> for WordUdpNetwork32 {
    type Receive = RxTransport32<R, txhdl::comp::DefaultClock>;
    type Transmit = TxTransport32<txhdl::comp::DefaultClock, T>;
    type Udp4 = crate::udp32_compat::Udp4Compat32;
    type Udp6 = crate::udp32_compat::Udp6Compat32;
    const TX_ADJ: u64 = crate::ntp_reply_route::ps_to_ntp(100_000);
}

pub type DataCdc32<R, S> = ChanCdc![
    Data = FrameWord32,
    ADDR = 9,
    DEPTH = 512,
    PTRS = 10,
    WriteClock = R,
    ReadClock = S
];

#[derive(Trace)]
pub struct RxTransport32<R: Clock, S: Clock> {
    pub ingress: RxIngress<R>,
    pub pack: Pack32<R>,
    pub data: DataCdc32<R, S>,
    pub unpack: Unpack32<S>,
    pub ev: EventCdc<R, S>,
    pub cred: CreditCdc<S, R>,
    pub egress: RxEgress<S>,
}
impl<R: Clock, S: Clock> Default for RxTransport32<R, S> {
    fn default() -> Self {
        Self {
            ingress: Default::default(),
            pack: Default::default(),
            data: Default::default(),
            unpack: Default::default(),
            ev: Default::default(),
            cred: Default::default(),
            egress: Default::default(),
        }
    }
}
#[lower]
impl<R: Clock, S: Clock>
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>), (Tx<FrameByte, S>, Tx<Ts, S>)>
    for RxTransport32<R, S>
{
    async fn run(
        &mut self,
        (raw, sfd, time): (Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>),
        (frames, stamps): (Tx<FrameByte, S>, Tx<Ts, S>),
    ) {
        let (btx, brx) = chan::<FrameByte, R>();
        let (wtx, wrx) = chan::<FrameWord32, R>();
        let (dtx, drx) = chan::<FrameWord32, S>();
        let (utx, urx) = chan::<FrameByte, S>();
        let (etx, erx) = chan::<U<1>, R>();
        let (ftx, frx) = chan::<U<1>, S>();
        let (ktx, krx) = chan::<U<1>, S>();
        let (ctx, crx) = chan::<U<1>, R>();
        join2(
            join2(
                self.ingress.run((raw, sfd, crx), (btx, etx)),
                join2(self.pack.run(brx, wtx), self.data.run(wrx, dtx)),
            ),
            join2(
                join2(self.ev.run(erx, ftx), self.cred.run(krx, ctx)),
                join2(
                    self.unpack.run(drx, utx),
                    self.egress.run((urx, frx, time), (frames, stamps, ktx)),
                ),
            ),
        )
        .await;
    }
}

/// Preserve the timestamp-only interface of the byte transport.
#[derive(Trace)]
pub struct StampOnly<S: Clock> {
    clock: std::marker::PhantomData<S>,
}

impl<S: Clock> Default for StampOnly<S> {
    fn default() -> Self {
        Self { clock: std::marker::PhantomData }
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
    pub pack: Pack32<S>,
    pub stamp_only: StampOnly<S>,
    pub store: TxWords32G<10, 1024, 11, S, C>,
    pub unpack: Unpack32<C>,
}
impl<S: Clock, C: Clock> Default for TxTransport32<S, C> {
    fn default() -> Self {
        Self {
            pack: Default::default(),
            stamp_only: Default::default(),
            store: Default::default(),
            unpack: Default::default(),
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
        let (wtx, wrx) = chan::<FrameWord32, S>();
        let (rtx, rrx) = chan::<FrameWord32, C>();
        let (ct, cr) = chan::<TxCompletion, S>();
        join2(
            self.pack.run(frames, wtx),
            join2(
                self.store.run((wrx, time, sfd, underrun), (ct, rtx)),
                join2(self.unpack.run(rrx, out), self.stamp_only.run(cr, stamps)),
            ),
        )
        .await;
    }
}
