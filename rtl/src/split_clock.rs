// SPDX-License-Identifier: Apache-2.0
//! Explicit FIFO boundaries between the 100MHz time, 50MHz network and
//! 25MHz discipline domains. A step is an event, never a stretched level.
use crate::clocks::{ClkNet50 as N, ClkSync25 as S};
use crate::config::ConfigSet;
use crate::ntp_types::{PollMiss, Sample};
use txhdl::comp::{
    chan, join2, mux, signal, tie, Clock, DefaultClock as F, In, Out, Reg, Rx, Tx, Unit,
};
use txhdl::types::{Bit, Transaction, Value, U};
use txhdl::{check, lower, with, Trace, Transaction, Value};
use txhdl_parts::cdc::ChanCdc;

pub type Cross<T, W, R> = ChanCdc![
    Data = T,
    ADDR = 4,
    DEPTH = 16,
    PTRS = 5,
    WriteClock = W,
    ReadClock = R
];

/// Periodic control channels with a continuously draining destination. Eight
/// entries cover the pointer synchronization latency at the MMCM clock ratios.
pub type ControlCross<T, W, R> = ChanCdc![
    Data = T,
    ADDR = 3,
    DEPTH = 8,
    PTRS = 4,
    WriteClock = W,
    ReadClock = R
];

/// Single outstanding event between related MMCM domains. The input channel
/// owns the payload until the destination has accepted it and acknowledged
/// the request. Keeping its head in place avoids copying a wide event into
/// a separate FIFO memory. Use only for infrequent, backpressurable events;
/// streaming words and periodic time/clock commands retain `Cross`.
/// Published status snapshots are also suitable because their producer
/// observes backpressure and sends the current status when ready.
#[derive(Trace)]
pub struct EventCross<T: Transaction + Value, W: Clock, R: Clock> {
    pub request: Reg<Bit, W>,
    pub pending: Reg<Bit, W>,
    #[async_reg]
    pub ack1: Reg<Bit, W>,
    #[async_reg]
    pub ack2: Reg<Bit, W>,
    #[async_reg]
    pub req1: Reg<Bit, R>,
    #[async_reg]
    pub req2: Reg<Bit, R>,
    pub ack: Reg<Bit, R>,
    _data: core::marker::PhantomData<T>,
}

impl<T: Transaction + Value, W: Clock, R: Clock> Default for EventCross<T, W, R> {
    fn default() -> Self {
        Self {
            request: Default::default(),
            pending: Default::default(),
            ack1: Default::default(),
            ack2: Default::default(),
            req1: Default::default(),
            req2: Default::default(),
            ack: Default::default(),
            _data: Default::default(),
        }
    }
}

#[lower]
impl<T: Transaction + Value, W: Clock, R: Clock>
    Unit<Rx<T, W>, Tx<T, R>> for EventCross<T, W, R>
{
    async fn run(&mut self, inp: Rx<T, W>, out: Tx<T, R>) {
        join2(
            async {
                loop {
                    W::rising().await;
                    let pending = self.pending.get();
                    let launch = !pending & Bit::from(inp.peek().is_some());
                    let complete = pending & Bit::from(self.request.get() == self.ack2.get());
                    check!(
                        !pending | Bit::from(inp.peek().is_some()),
                        "event head remains valid until acknowledgement"
                    );
                    let _ = inp.recv_if(complete);
                    with!(self <= {
                        launch ? {request: !self.request.get(), pending: Bit::One},
                        complete ? pending: Bit::Zero,
                        ack1: self.ack.get(), ack2: self.ack1.get(),
                    });
                }
            },
            async {
                loop {
                    R::rising().await;
                    let req = self.req2.get();
                    let accept = Bit::from(req != self.ack.get()) & out.ready();
                    if accept.to_bool() {
                        out.send(inp.head());
                    }
                    with!(self <= {
                        accept ? ack: req,
                        req1: self.request.get(), req2: self.req1.get(),
                    });
                }
            },
        )
        .await;
    }
}

/// Never reuse a valid generation while an RX timestamp may still exist.
/// Bits 14..0 count applied steps. Bit 15 latches exhaustion until the
/// common reset also flushes the queues. Bit 0 keeps tracking parity for
/// the existing UART records even after exhaustion. Wire timestamps
/// use only the most significant 64 bits of the snapshot.
#[derive(Trace, Default)]
pub struct EpochTime {
    pub epoch: Reg<U<16>, F>,
}

#[lower]
impl Unit<(In<U<96>, F>, In<Bit, F>), Out<U<96>, F>> for EpochTime {
    async fn run(
        &mut self,
        (time, stepped): (In<U<96>, F>, In<Bit, F>),
        snapshot: Out<U<96>, F>,
    ) {
        loop {
            F::rising().await;
            let old = self.epoch.get();
            let epoch = (old + stepped.get().zext::<16>()) | (old & U::<16>::from(0x8000u16));
            self.epoch.set(epoch);
            snapshot.set(time.get().slice::<16, 80>().concat::<16, 96>(epoch));
        }
    }
}

#[derive(Transaction, Value, Clone, Copy, Default, Debug)]
pub struct ClockCommand {
    pub trim: U<32>,
    pub step: U<96>,
    pub pulse: Bit,
}
#[derive(Transaction, Value, Clone, Copy, Default, Debug)]
pub struct SyncStatus {
    /// Clock generation used to qualify this snapshot in SyncState.
    pub epoch: U<16>,
    pub synced: Bit,
    pub stratum: U<8>,
    pub rid: U<32>,
    pub rid6: U<32>,
    pub rts: U<64>,
    pub rdl: U<32>,
    pub rds: U<32>,
}

/// The destination requests one snapshot per cycle. Publication is phase
/// locked to that request, rather than to an arbitrary reset parity of F.
/// The 100MHz sampler sees every toggle (50/25MHz destination clocks).
#[derive(Trace)]
pub struct TimeSend<D: Clock, const DIV: u8> {
    pub request: Reg<Bit, D>,
    #[async_reg]
    pub req1: Reg<Bit, F>,
    #[async_reg]
    pub req2: Reg<Bit, F>,
    pub previous: Reg<Bit, F>,
    pub warm: Reg<U<7>, F>,
}
impl<D: Clock, const DIV: u8> Default for TimeSend<D, DIV> {
    fn default() -> Self {
        Self {
            request: Reg::default(),
            req1: Reg::default(),
            req2: Reg::default(),
            previous: Reg::default(),
            warm: Reg::default(),
        }
    }
}
#[lower]
impl<D: Clock, const DIV: u8> Unit<In<U<96>, F>, Tx<U<96>, F>> for TimeSend<D, DIV> {
    async fn run(&mut self, time: In<U<96>, F>, out: Tx<U<96>, F>) {
        join2(
  async {loop{D::rising().await;self.request.set(!self.request.get());}},
  async {loop{F::rising().await;let fresh=self.req2.get() ^ self.previous.get();
   check!(out.ready() | !fresh | Bit::from(self.warm.get()<64u8),"periodic time snapshot must not stall after warmup");
   if (fresh & out.ready()).to_bool(){out.send(time.get());}
   with!(self<={req1:self.request.get(),req2:self.req1.get(),previous:self.req2.get(),warm:if_warm(self.warm.get())});
  }}
 ).await;
    }
}
#[lower]
fn if_warm(w: U<7>) -> U<7> {
    mux(w < 64u8, w + 1u8, w)
}
#[derive(Trace)]
pub struct TimeReceive<D: Clock> {
    pub value: Reg<U<96>, D>,
}
impl<D: Clock> Default for TimeReceive<D> {
    fn default() -> Self {
        Self {
            value: Reg::default(),
        }
    }
}
#[lower]
impl<D: Clock> Unit<Rx<U<96>, D>, Out<U<96>, D>> for TimeReceive<D> {
    async fn run(&mut self, inp: Rx<U<96>, D>, out: Out<U<96>, D>) {
        loop {
            D::rising().await;
            let v = inp.head();
            let pop = Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(pop);
            with!(self<={pop ? value:v});
            out.set(self.value.get());
        }
    }
}
#[derive(Trace)]
pub struct TimeFeed<D: Clock, const DIV: u8> {
    pub send: TimeSend<D, DIV>,
    pub cdc: ControlCross<U<96>, F, D>,
    pub receive: TimeReceive<D>,
}
impl<D: Clock, const DIV: u8> Default for TimeFeed<D, DIV> {
    fn default() -> Self {
        Self {
            send: Default::default(),
            cdc: Default::default(),
            receive: Default::default(),
        }
    }
}
#[lower]
impl<D: Clock, const DIV: u8> Unit<In<U<96>, F>, Out<U<96>, D>> for TimeFeed<D, DIV> {
    async fn run(&mut self, time: In<U<96>, F>, out: Out<U<96>, D>) {
        let (a, b) = chan::<U<96>, F>();
        let (c, d) = chan::<U<96>, D>();
        join2(
            self.send.run(time, a),
            join2(self.cdc.run(b, c), self.receive.run(d, out)),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct StatusSend {
    /// Match SyncState's p1_ok, p2_ok and o_ok on every discipline edge,
    /// including cycles skipped by the backpressured event channel.
    pub epochs: Reg<U<48>, S>,
}
#[lower]
impl
    Unit<
        (
            In<Bit, S>,
            In<U<8>, S>,
            In<U<32>, S>,
            In<U<32>, S>,
            In<U<64>, S>,
            In<U<32>, S>,
            In<U<32>, S>,
            In<U<96>, S>,
        ),
        Tx<SyncStatus, S>,
    > for StatusSend
{
    async fn run(
        &mut self,
        (sy, st, id, id6, ts, dl, ds, time): (
            In<Bit, S>,
            In<U<8>, S>,
            In<U<32>, S>,
            In<U<32>, S>,
            In<U<64>, S>,
            In<U<32>, S>,
            In<U<32>, S>,
            In<U<96>, S>,
        ),
        out: Tx<SyncStatus, S>,
    ) {
        loop {
            S::rising().await;
            let epochs = self.epochs.get();
            self.epochs.set((epochs << 16u32) | time.get().slice::<0, 16>().zext::<48>());
            if out.ready().to_bool() {
                out.send(SyncStatus {
                    epoch: epochs.slice::<32, 16>(),
                    synced: sy.get(),
                    stratum: st.get(),
                    rid: id.get(),
                    rid6: id6.get(),
                    rts: ts.get(),
                    rdl: dl.get(),
                    rds: ds.get(),
                });
            }
        }
    }
}
#[derive(Trace, Default)]
pub struct StatusReceive {
    pub epoch: Reg<U<16>, N>,
    pub sy: Reg<Bit, N>,
    pub st: Reg<U<8>, N>,
    pub id: Reg<U<32>, N>,
    pub id6: Reg<U<32>, N>,
    pub ts: Reg<U<64>, N>,
    pub dl: Reg<U<32>, N>,
    pub ds: Reg<U<32>, N>,
}
#[lower]
impl
    Unit<
        (Rx<SyncStatus, N>, In<U<96>, N>),
        (
            Out<Bit, N>,
            Out<U<8>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Out<U<64>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
        ),
    > for StatusReceive
{
    async fn run(
        &mut self,
        (inp, time): (Rx<SyncStatus, N>, In<U<96>, N>),
        (out_sy, out_st, out_id, out_id6, out_ts, out_dl, out_ds): (
            Out<Bit, N>,
            Out<U<8>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Out<U<64>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
        ),
    ) {
        loop {
            N::rising().await;
            let v = inp.head();
            let pop = Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(pop);
            with!(self <= {
                pop ? {
                    epoch: v.epoch, sy: v.synced, st: v.stratum,
                    id: v.rid, id6: v.rid6, ts: v.rts, dl: v.rdl, ds: v.rds,
                },
            });
            // The time feed can report a step before the discipline sees it.
            // Gate the held status and any old snapshots still in flight.
            let epoch = time.get().slice::<0, 16>();
            let current = !epoch.bit(15) & Bit::from(self.epoch.get() == epoch);
            out_sy.set(current & self.sy.get());
            // Mask the old LI and stratum, but keep the drain request until
            // the slow domain publishes the end of the guard.
            let guard = self.st.get() & U::<8>::from(crate::ntp_types::TX_GUARD);
            out_st.set(mux(current, self.st.get(), U::<8>::from(16u8) | guard));
            out_id.set(self.id.get());
            out_id6.set(self.id6.get());
            out_ts.set(self.ts.get());
            out_dl.set(self.dl.get());
            out_ds.set(self.ds.get());
        }
    }
}
#[derive(Trace, Default)]
pub struct CommandSend {}
#[lower]
impl Unit<(In<U<32>, S>, In<U<96>, S>, In<Bit, S>), Tx<ClockCommand, S>> for CommandSend {
    async fn run(
        &mut self,
        (trim, step, pulse): (In<U<32>, S>, In<U<96>, S>, In<Bit, S>),
        out: Tx<ClockCommand, S>,
    ) {
        loop {
            S::rising().await;
            check!(
                out.ready() | !pulse.get(),
                "a clock step must never be dropped at the domain boundary"
            );
            if out.ready().to_bool() {
                out.send(ClockCommand {
                    trim: trim.get(),
                    step: step.get(),
                    pulse: pulse.get(),
                });
            }
        }
    }
}

/// Same-domain counterpart for the older cores. A registered channel
/// breaks the direct feedback from the clock to the command producer.
#[derive(Trace, Default)]
pub struct FastCommandSend {}

#[lower]
impl Unit<(In<U<32>, F>, In<U<96>, F>, In<Bit, F>), Tx<ClockCommand, F>> for FastCommandSend {
    async fn run(
        &mut self,
        (trim, step, pulse): (In<U<32>, F>, In<U<96>, F>, In<Bit, F>),
        out: Tx<ClockCommand, F>,
    ) {
        loop {
            F::rising().await;
            check!(out.ready() | !pulse.get(), "a clock step must never be dropped");
            if out.ready().to_bool() {
                out.send(ClockCommand {
                    trim: trim.get(),
                    step: step.get(),
                    pulse: pulse.get(),
                });
            }
        }
    }
}
pub type CommandReceive = CommandReceiver<false>;
/// Drive a registered zero step when no command requests a step.
pub type MaskedCommandReceive = CommandReceiver<true>;

#[derive(Trace, Default)]
pub struct CommandReceiver<const MASK_STEP: bool> {
    pub trim: Reg<U<32>, F>,
    pub step: Reg<U<96>, F>,
    pub pulse: Reg<Bit, F>,
    pub applied: Reg<U<32>, F>,
}
#[lower]
impl<const MASK_STEP: bool> Unit<Rx<ClockCommand, F>, (Out<U<32>, F>, Out<U<96>, F>, Out<Bit, F>)>
    for CommandReceiver<MASK_STEP>
{
    async fn run(
        &mut self,
        inp: Rx<ClockCommand, F>,
        (out_trim, out_step, out_pulse): (Out<U<32>, F>, Out<U<96>, F>, Out<Bit, F>),
    ) {
        loop {
            F::rising().await;
            let v = inp.head();
            let pop = Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(pop);
            let fire = pop & v.pulse;
            let clear = Bit::from_bool(MASK_STEP) & !fire;
            with!(self <= {
                pulse:fire,
                pop ? trim:v.trim,
                fire ? {step:v.step,applied:self.applied.get()+1u8},
                clear ? step:U::<96>::from(0u8),
            });
            // The prepared 100 MHz accumulator adds this registered word
            // every cycle, including idle cycles between FIFO commands.
            check!(
                mux(
                    Bit::from_bool(MASK_STEP),
                    self.pulse.get() | Bit::from(self.step.get() == 0u8),
                    Bit::One,
                ),
                "prepared steps are zero between pulses"
            );
            out_trim.set(self.trim.get());
            out_step.set(self.step.get());
            out_pulse.set(self.pulse.get());
        }
    }
}

#[derive(Trace)]
pub struct SlowDiscipline<C: ConfigSet> {
    pub engine: crate::sync25::client_sync::ClientSync<C, true>,
    pub samples: EventCross<Sample, N, S>,
    pub misses: EventCross<PollMiss, N, S>,
    pub status_send: StatusSend,
    pub status_cross: EventCross<SyncStatus, S, N>,
    pub status_receive: StatusReceive,
    pub command_send: CommandSend,
}
impl<C: ConfigSet> Default for SlowDiscipline<C> {
    fn default() -> Self {
        Self {
            engine: Default::default(),
            samples: Default::default(),
            misses: Default::default(),
            status_send: Default::default(),
            status_cross: Default::default(),
            status_receive: Default::default(),
            command_send: Default::default(),
        }
    }
}
#[lower]
impl<C: ConfigSet>
    Unit<
        (In<U<96>, S>, Rx<Sample, N>, Rx<PollMiss, N>, In<U<96>, N>),
        (
            Out<Bit, N>,
            Out<U<8>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Out<U<64>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Tx<ClockCommand, S>,
        ),
    > for SlowDiscipline<C>
{
    async fn run(
        &mut self,
        (time, samples, miss, net_time): (In<U<96>, S>, Rx<Sample, N>, Rx<PollMiss, N>, In<U<96>, N>),
        (sy, st, id, id6, ts, dl, ds, commands): (
            Out<Bit, N>,
            Out<U<8>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Out<U<64>, N>,
            Out<U<32>, N>,
            Out<U<32>, N>,
            Tx<ClockCommand, S>,
        ),
    ) {
        let (a, b) = chan::<Sample, S>();
        let (c, d) = chan::<PollMiss, S>();
        let (e, f) = chan::<SyncStatus, S>();
        let (g, h) = chan::<SyncStatus, N>();
        let (so, si) = signal::<Bit, S>();
        let (slow_st_o, slow_st_i) = signal::<U<8>, S>();
        let (io, ii) = signal::<U<32>, S>();
        let (i6o, i6i) = signal::<U<32>, S>();
        let (to, ti) = signal::<U<64>, S>();
        let (slow_dl_o, slow_dl_i) = signal::<U<32>, S>();
        let (slow_ds_o, slow_ds_i) = signal::<U<32>, S>();
        let (trmo, trmi) = signal::<U<32>, S>();
        let (steo, stei) = signal::<U<96>, S>();
        let (eno, eni) = signal::<Bit, S>();
        let status_time = time.clone();
        join2(
            join2(self.samples.run(samples, a), self.misses.run(miss, c)),
            join2(
                self.engine.run(
                    (
                        time,
                        tie(U::<8>::new(C::PRECISION_LOG2 as u8 as u128)),
                        tie(U::<8>::new(C::POLL_LOG2 as u128)),
                        b,
                        d,
                    ),
                    (
                        so, slow_st_o, io, i6o, to, slow_dl_o, slow_ds_o, trmo, steo, eno,
                    ),
                ),
                join2(
                    join2(
                        self.status_send
                            .run((si, slow_st_i, ii, i6i, ti, slow_dl_i, slow_ds_i, status_time), e),
                        self.status_cross.run(f, g),
                    ),
                    join2(
                        self.status_receive.run((h, net_time), (sy, st, id, id6, ts, dl, ds)),
                        self.command_send.run((trmi, stei, eni), commands),
                    ),
                ),
            ),
        )
        .await;
    }
}
