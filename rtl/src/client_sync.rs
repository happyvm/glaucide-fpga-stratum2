// SPDX-License-Identifier: Apache-2.0
//! NTP discipline; its containing domain selects its clock.
use super::clock_filter::ClockFilter;
use super::comp::{chan, join2, mux, signal, tie, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::selection::Selection;
use super::servo::ServoOf;
use super::sync_state::SyncStateOf;
use crate::config::{eui64_link_local, ConfigSet};
use crate::ntp_types::{PeerStat, PollMiss, Sample, Selected};
use crate::refid::refid_ipv6;
use crate::top::{n_enabled, peer_ref};
use std::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace};
/// Apply a qualified leap once at its UTC boundary. LI occupies the upper
/// two bits of the internal stratum/status byte. The server sees the vote
/// aligned with its stratum (`li`). Clock control uses the latest vote
/// (`clock_li`), even during those three cycles of publication latency.
#[derive(Trace, Default)]
pub struct LeapApply<const ENABLE: bool> {
    pub armed: Reg<U<2>>,
    pub armed_boundary: Reg<U<32>>,
    pub consumed: Reg<Bit>,
    pub consumed_boundary: Reg<U<32>>,
}

#[lower]
impl<const ENABLE: bool> Unit<(In<U<96>>, In<U<8>>, In<U<2>>, In<U<2>>, In<U<32>>, In<U<96>>, In<Bit>),
    (Out<U<8>>, Out<U<96>>, Out<Bit>, Tx<U<16>>)> for LeapApply<ENABLE> {
    async fn run(&mut self, (time, stratum, li, clock_li, boundary, servo_step, servo_pulse):
        (In<U<96>>, In<U<8>>, In<U<2>>, In<U<2>>, In<U<32>>, In<U<96>>, In<Bit>),
        (status, step, pulse, leaps): (Out<U<8>>, Out<U<96>>, Out<Bit>, Tx<U<16>>)) {
        loop {
            DefaultClock::rising().await;
            let seconds = time.get().slice::<64, 32>();
            let armed = self.armed.get();
            let at = self.armed_boundary.get();
            let warning = clock_li.get();
            let enabled = Bit::from_bool(ENABLE)
                & (!self.consumed.get() | Bit::from(boundary.get() != self.consumed_boundary.get()));
            // Only a previously armed vote can fire on entry to the target
            // second. A late vote, withdrawal, alarm or competing servo step
            // must not start a leap part way through that second.
            let midnight = Bit::from(seconds == boundary.get());
            let deletion = Bit::from(seconds == boundary.get() - 1u8);
            let available = enabled & !midnight
                & (Bit::from(warning == 1u8) | (Bit::from(warning == 2u8) & !deletion));
            let target = at - Bit::from(armed == 2u8).zext::<32>();
            let due = Bit::from(armed != 0u8) & Bit::from(seconds == target)
                & Bit::from(boundary.get() == at) & !servo_pulse.get() & Bit::from(warning == armed);
            with!(self <= {
                available ? { armed: warning, armed_boundary: boundary.get() },
                !available ? armed: U::<2>::from(0u8),
                due ? { armed: U::<2>::from(0u8), consumed: Bit::One, consumed_boundary: at },
            });
            let delta = mux(armed == 1u8, U::<96>::from(0xffff_ffff_0000_0000_0000_0000u128),
                U::<96>::from(1u128 << 64));
            step.set(mux(due, delta, servo_step.get()));
            pulse.set(due | servo_pulse.get());
            // The servo drains this registered channel on every edge.
            // Report the issuing epoch without a combinational loop back
            // from clock control through the servo and status publisher.
            check!(!due | leaps.ready(), "a leap command must reach the servo");
            if due.to_bool() {
                leaps.send(time.get().slice::<0, 16>());
            }
            let published = li.get();
            let announce = enabled & !due & !midnight
                & (Bit::from(published == 1u8) | (Bit::from(published == 2u8) & !deletion));
            status.set(stratum.get() | (mux(announce, published, U::<2>::from(0u8)).zext::<8>() << 6u32));
        }
    }
}

/// Selected fan-out: one `Selected` in, the same to two consumers. Takes
/// an element only when both outputs have room and sends it to both in
/// that cycle (no element is duplicated or lost; a stalled consumer stalls
/// the producer).
#[derive(Trace, Default)]
pub struct ForkSelected {}

#[lower]
impl Unit<Rx<Selected>, (Tx<Selected>, Tx<Selected>)> for ForkSelected {
    async fn run(&mut self, inp: Rx<Selected>, (a, b): (Tx<Selected>, Tx<Selected>)) {
        loop {
            DefaultClock::rising().await;
            let go = Bit::from(inp.peek().is_some()) & a.ready() & b.ready();
            let v = inp.head();
            let _ = inp.recv_if(go);
            if go.to_bool() {
                a.send(v);
                b.send(v);
            }
        }
    }
}

/// Glue of [`ClientSync`]: the 32.32 time (`time >> 32`, registered: one
/// cycle late, irrelevant for the ageing it is used for) for the
/// selection's `now`, and the one Reference ID of the sync state on both
/// of the server's `ref_id` / `ref_id6` (RFC 5905: the reference id names
/// the system peer, whatever the family of the request).
#[derive(Trace, Default)]
pub struct ClientGlue {
    pub now_r: Reg<U<64>>,
}

#[lower]
impl Unit<(In<U<96>>, In<U<32>>), (Out<U<64>>, Out<U<32>>, Out<U<32>>)> for ClientGlue {
    async fn run(
        &mut self,
        (time, ref_in): (In<U<96>>, In<U<32>>),
        (now, ref_id, ref_id6): (Out<U<64>>, Out<U<32>>, Out<U<32>>),
    ) {
        loop {
            DefaultClock::rising().await;
            now.set(self.now_r.get());
            ref_id.set(ref_in.get());
            ref_id6.set(ref_in.get());
            self.now_r.set(time.get().slice::<32, 64>());
        }
    }
}

/// Phase B sync source (`WithClient`): `samples`/`miss` (from the NTP
/// client, T4.2) -> `ClockFilter` -> `Selection` -> fork -> { `Servo` ->
/// `trim`, `step`, `step_en` of the clock; `SyncState` -> `synced`,
/// `stratum`, `ref_id` (= `ref_id6`), `ref_ts`, `root_delay`,
/// `root_disp` of the server }. The servo's `synced` is the sync state's
/// `servo_synced`. `peer_ref0..3` are the reference ids of the
/// configuration's upstream slots, computed at synthesis
/// (`refid_ipv4`/`refid_ipv6` of `ConfigSet::UPSTREAM[i]`). Every link is a
/// registered channel or a register-driven wire (filter, selection, servo
/// and sync state have registered outputs, their headers).
///
/// In `ArtyCoreClient` (`top_client.rs`) `samples`/`miss` come from the
/// NTP client. In [`ArtyCore`] they are fed by [`Idle`] units: the filter
/// never gets a sample, the selection never runs, the servo keeps trim 0
/// and the state stays unsynchronised (stratum 16), i.e. the same
/// behaviour as [`Standalone`].
#[derive(Trace)]
pub struct ClientSync<C: ConfigSet, const TAGGED: bool = false> {
    pub filter: ClockFilter,
    pub selection: Selection,
    pub fork: ForkSelected,
    pub servo: ServoOf<TAGGED, true, PhantomData<C>>,
    pub state: SyncStateOf<TAGGED>,
    pub leap_apply: LeapApply<TAGGED>,
    pub glue: ClientGlue,
    _c: PhantomData<C>,
}

impl<C: ConfigSet, const TAGGED: bool> Default for ClientSync<C, TAGGED> {
    fn default() -> Self {
        ClientSync {
            filter: Default::default(),
            selection: Default::default(),
            fork: Default::default(),
            servo: Default::default(),
            state: Default::default(),
            leap_apply: Default::default(),
            glue: Default::default(),
            _c: PhantomData,
        }
    }
}

// Static identities for loop detection (RFC 5905 §7.3, A.5.5.3).
// All IPv6 hashes are computed at build time. For a disabled GUA,
// duplicate the link-local ID instead of reserving a sentinel value.
// Likewise, hide unused upstream slots from dependency matching. A
// disabled address, including zero, is not a potential missing source.
const fn dependency_ids<C: ConfigSet>() -> u128 {
    let mut first = 0;
    while first < 4 && !C::UPSTREAM[first].2 {
        first += 1;
    }
    if first == 4 {
        return 0;
    }
    let mut ids = 0u128;
    let mut i = 0;
    while i < 4 {
        let slot = if C::UPSTREAM[i].2 { i } else { first };
        ids |= (peer_ref::<C>(slot) as u128) << (32 * i);
        i += 1;
    }
    ids
}

impl<C: ConfigSet, const TAGGED: bool> ClientSync<C, TAGGED> {
    const LL_ID: u32 = refid_ipv6(eui64_link_local(C::LOCAL_MAC));
    const GUA_ID: u32 = if C::GUA_ENABLED {
        refid_ipv6(C::LOCAL_GUA)
    } else {
        Self::LL_ID
    };
    const LOCAL_IDS: u128 = C::LOCAL_IP4 as u128
        | ((Self::LL_ID as u128) << 32)
        | ((Self::GUA_ID as u128) << 64);
    const PEER_IDS: u128 = dependency_ids::<C>();
}

#[lower]
impl<C: ConfigSet, const TAGGED: bool>
    Unit<
        (In<U<96>>, In<U<8>>, In<U<8>>, Rx<Sample>, Rx<PollMiss>),
        (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    > for ClientSync<C, TAGGED>
{
    async fn run(
        &mut self,
        (time, precision, poll_log2, samples, miss): (
            In<U<96>>,
            In<U<8>>,
            In<U<8>>,
            Rx<Sample>,
            Rx<PollMiss>,
        ),
        (synced, stratum, ref_id, ref_id6, ref_ts, root_delay, root_disp, trim, step, step_en): (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    ) {
        let (leaps_tx, leaps_rx) = chan::<U<16>, DefaultClock>();
        let (st_tx, st_rx) = chan::<PeerStat, DefaultClock>();
        let (sel_tx, sel_rx) = chan::<Selected, DefaultClock>();
        let (sv_tx, sv_rx) = chan::<Selected, DefaultClock>();
        let (ss_tx, ss_rx) = chan::<Selected, DefaultClock>();
        let (now_o, now) = signal::<U<64>, DefaultClock>();
        let (ref_o, ref_i) = signal::<U<32>, DefaultClock>();
        let (state_o, _state) = signal::<U<3>, DefaultClock>();
        let (ssync_o, ssync) = signal::<Bit, DefaultClock>();
        let (corrected_o, corrected_at) = signal::<U<64>, DefaultClock>();
        let (leap_o, leap) = signal::<U<2>, DefaultClock>();
        let (clock_li_o, clock_li) = signal::<U<2>, DefaultClock>();
        let (boundary_o, boundary) = signal::<U<32>, DefaultClock>();
        let (raw_stratum_o, raw_stratum) = signal::<U<8>, DefaultClock>();
        let (servo_step_o, servo_step) = signal::<U<96>, DefaultClock>();
        let (servo_pulse_o, servo_pulse) = signal::<Bit, DefaultClock>();
        let time_leap = time.clone();
        let time_b = time.clone();
        let time_c = time.clone();
        // The channel links are registered. For the direct signal links,
        // evaluate each producer before its consumers: the Rust simulator
        // reads a wire's current value, while the lowered Verilog settles
        // combinational connections independent of instance order.
        join2(
            join2(
                self.servo.run(
                    (sv_rx, poll_log2, time_b, leaps_rx),
                    (trim, servo_step_o, servo_pulse_o, state_o, ssync_o, corrected_o),
                ),
                self.state.run(
                    (
                        ss_rx,
                        time_c,
                        ssync,
                        corrected_at,
                        precision,
                        tie(U::<32>::new(peer_ref::<C>(0) as u128)),
                        tie(U::<32>::new(peer_ref::<C>(1) as u128)),
                        tie(U::<32>::new(peer_ref::<C>(2) as u128)),
                        tie(U::<32>::new(peer_ref::<C>(3) as u128)),
                    ),
                    (
                        synced, raw_stratum_o, ref_o, ref_ts, root_delay, root_disp, leap_o, boundary_o, clock_li_o,
                    ),
                ),
            ),
            join2(
                join2(
                    self.glue.run((time, ref_i), (now_o, ref_id, ref_id6)),
                    self.leap_apply.run((time_leap, raw_stratum, leap, clock_li, boundary, servo_step, servo_pulse),
                        (stratum, step, step_en, leaps_tx)),
                ),
                join2(
                    join2(
                        self.filter.run(
                            (
                                samples,
                                miss,
                                tie(U::<96>::new(Self::LOCAL_IDS)),
                                tie(U::<128>::new(Self::PEER_IDS)),
                            ),
                            st_tx,
                        ),
                        self.selection.run(
                            (
                                st_rx,
                                now,
                                tie(U::<3>::new(n_enabled::<C>() as u128)),
                                tie(U::<128>::new(Self::PEER_IDS)),
                            ),
                            sel_tx,
                        ),
                    ),
                    self.fork.run(sel_rx, (sv_tx, ss_tx)),
                ),
            ),
        )
        .await;
    }
}
