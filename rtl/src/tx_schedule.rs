// SPDX-License-Identifier: Apache-2.0
//! Next 100 Mb/s MII slot expressed in 50 MHz network cycles. This is a
//! prediction, independent of the SFD confirmations used by interleaved mode.
use super::comp::{join2, mux, Clock, DefaultClock, In, Out, Reg, Unit};
use super::ntp_reply_route32::{ps_to_ntp, TX_LATENCY_V6};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

const CYCLE: u64 = ps_to_ntp(super::CLOCK_PERIOD_PS);
const SCALE: u32 = ps_to_ntp(128 * super::CLOCK_PERIOD_PS) as u32;

#[derive(Trace)]
pub struct TxSchedule<T: Clock> {
    // MII TX runs at half the destination frequency. Count actual nibble
    // clocks to avoid accumulating phase error over a long busy period.
    pub phase: Reg<Bit, T>,
    #[async_reg]
    pub sample: Reg<Bit>,
    #[async_reg]
    pub stable: Reg<Bit>,
    pub prior: Reg<Bit>,
    /// Time to the earliest final FCS word that would see an idle wire.
    pub remaining: Reg<U<16>>,
}

impl<T: Clock> Default for TxSchedule<T> {
    fn default() -> Self {
        Self {
            phase: Reg::default(),
            sample: Reg::default(),
            stable: Reg::default(),
            prior: Reg::default(),
            remaining: Reg::default(),
        }
    }
}

#[lower]
impl<T: Clock> Unit<(In<U<64>>, In<Bit>, In<U<16>>), Out<U<64>>> for TxSchedule<T> {
    async fn run(
        &mut self,
        (route, signed, body): (In<U<64>>, In<Bit>, In<U<16>>),
        latency: Out<U<64>>,
    ) {
        join2(
            async {
                loop {
                    T::rising().await;
                    with!(self <= { phase: !self.phase.get() });
                }
            },
            async {
                loop {
                    DefaultClock::rising().await;
                    let tick = self.stable.get() ^ self.prior.get();
                    let left = self.remaining.get();
                    let size = body.get();
                    // Four cycles per byte. Add FCS, preamble/SFD and IFG.
                    // A frame ending on this very edge also precedes T3.
                    let wire = (size.zext::<19>() + 24u8) << 2u32;
                    let total = left.zext::<19>() + mux(
                        Bit::from(size != 0u8), wire, U::<19>::from(0u8));
                    let queued = mux(
                        Bit::from(total > 65535u32),
                        U::<16>::from(65535u16),
                        total.slice::<0, 16>(),
                    );
                    // Even wire durations and two-cycle decrements. Saturation
                    // at 65535 must not wrap on the final tick.
                    let next = mux(Bit::from(queued < 2u8), U::<16>::from(0u8), queued - 2u8);

                    // Cycles from the T3 prediction to the final FCS word at
                    // idle. The server already includes the CMAC delay.
                    let v6 = Bit::from(route.get() == TX_LATENCY_V6);
                    let work = mux(signed.get(), U::<16>::from(170u8), U::<16>::from(40u8))
                        + mux(v6, U::<16>::from(5u8), U::<16>::from(0u8));
                    let busy = Bit::from(queued > work);
                    let wait = mux(busy, queued - work, U::<16>::from(0u8));
                    let fixed = wait.zext::<32>() * U::<32>::from(SCALE);
                    let extra = (fixed + 64u8) >> 7u32;
                    latency.set(route.get() + U::<64>::from(CYCLE) + extra.zext::<64>());
                    check!(!busy | Bit::from(wait < queued),
                        "only residual queueing extends the idle prediction");
                    cover!(busy & signed.get(), "a signed reply sees a busy MII");
                    with!(self <= {
                        sample: self.phase.get(),
                        stable: self.sample.get(),
                        prior: self.stable.get(),
                        remaining: mux(tick, next, queued),
                    });
                }
            },
        )
        .await;
    }
}
