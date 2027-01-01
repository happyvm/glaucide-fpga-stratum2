// SPDX-License-Identifier: Apache-2.0
//! PHY-byte / native-system-word boundaries; timestamp events stay independent.
use crate::rx_word_fifo::RxWordFifoOf;
use crate::rx_path::{
    CreditCdc, EventCdc, RxIngress, EV_COMMIT, EV_SFD, RX_STAMP_BIAS, STAMP_DEPTH,
};
use crate::stream::{FrameByte, RxStamp};
use crate::stream32::{word_bytes, word_keep_valid, FrameWord32, Pack32, Unpack32};
use crate::tx_words32::{TxCompletion, TxWords32G};
use txhdl::comp::{chan, join2, mux, Clock, In, Mem, Out, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};
#[derive(Trace)]
pub struct RxEgress32<S: Clock> {
    /// Stamp of the last SFD event, waiting for its commit.
    pub latest: Reg<RxStamp, S>,
    pub lvalid: Reg<Bit, S>,
    /// Stamps of committed frames, oldest at `qh`.
    pub q: Mem<RxStamp, STAMP_DEPTH, S>,
    pub qh: Reg<U<5>, S>,
    pub qt: Reg<U<5>, S>,
    /// The stamp of the frame at the head has been sent: bytes may pass.
    pub infr: Reg<Bit, S>,
    /// Credit tokens still to send back.
    pub owed: Reg<U<5>, S>,
    // Monitors.
    /// Stamps sent and frames started, modulo 16.
    pub m_st: Reg<U<4>, S>,
    pub m_fs: Reg<U<4>, S>,
    /// Bytes sent in the current output frame.
    pub m_n: Reg<U<11>, S>,
    /// `time >> 32` at the last SFD event.
    pub m_raw: Reg<U<64>, S>,
}

impl<S: Clock> Default for RxEgress32<S> {
    fn default() -> Self {
        RxEgress32 {
            latest: Reg::default(),
            lvalid: Reg::default(),
            q: Mem::default(),
            qh: Reg::default(),
            qt: Reg::default(),
            infr: Reg::default(),
            owed: Reg::default(),
            m_st: Reg::default(),
            m_fs: Reg::default(),
            m_n: Reg::default(),
            m_raw: Reg::default(),
        }
    }
}

#[lower]
impl<S: Clock>
    Unit<
        (Rx<FrameWord32, S>, Rx<U<1>, S>, In<U<96>, S>),
        (Tx<FrameWord32, S>, Tx<RxStamp, S>, Tx<U<1>, S>),
    > for RxEgress32<S>
{
    async fn run(
        &mut self,
        (words, events, time): (Rx<FrameWord32, S>, Rx<U<1>, S>, In<U<96>, S>),
        (frames, stamps, tokens): (Tx<FrameWord32, S>, Tx<RxStamp, S>, Tx<U<1>, S>),
    ) {
        loop {
            S::rising().await;
            let qh = self.qh.get();
            let qt = self.qt.get();
            let owed = self.owed.get();
            let infr = self.infr.get();
            let lvalid = self.lvalid.get();
            let m_st = self.m_st.get();
            let m_fs = self.m_fs.get();
            let m_n = self.m_n.get();
            let count = qt - qh;
            let empty = Bit::from(count == 0);
            let held = count.zext::<6>() + owed.zext::<6>();
            let fresh = infr & Bit::from(m_n == 0);

            check!(
                count <= STAMP_DEPTH as u8,
                "the stamp queue holds at most its depth"
            );
            check!(
                held <= STAMP_DEPTH as u8,
                "queued stamps plus owed credits never exceed the depth"
            );
            check!(
                m_st - m_fs == fresh.zext::<4>(),
                "pairing: the n-th stamp sent belongs to the n-th frame started"
            );
            check!(infr | (m_n == 0), "no byte passes before its frame's stamp");
            check!(m_n <= 1517, "an open output frame has at most 1517 bytes");
            check!(
                !lvalid | (self.latest.get().slice::<0, 64>() + RX_STAMP_BIAS == self.m_raw.get()),
                "the stamp is time >> 32 minus the documented bias"
            );

            // Events: always taken, so the capture instant is fixed.
            let (ge, ev) = events.take();
            let is_sfd = Bit::from(ge) & (ev == EV_SFD);
            let is_commit = Bit::from(ge) & (ev == EV_COMMIT);
            assume!(!is_commit | lvalid, "a commit follows its own SFD event");
            assume!(
                !is_commit | (held < STAMP_DEPTH as u8),
                "credit flow: a commit always has a free stamp slot"
            );
            let raw = time.get().slice::<32, 64>();
            let stamp = time.get().slice::<0, 16>().concat::<64, 80>(raw - RX_STAMP_BIAS);

            // Pairing: a frame at the head first takes the oldest stamp.
            let has = Bit::from(words.peek().is_some());
            let give = has & !infr & !empty & stamps.ready();
            let pass = infr & frames.ready();
            let w = words.recv_if(pass);
            let got = Bit::from(w.is_some());
            let b = w.unwrap_or_default();
            assume!(
                !got | !b.err | b.last,
                "err only together with last (stream contract 2)"
            );
            let next_bytes = m_n.zext::<12>() + word_bytes(b.keep).zext::<12>();
            assume!(!got | word_keep_valid(b.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!got | b.last | Bit::from(b.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!got | (Bit::from(next_bytes <= 1518u16) & (b.last | Bit::from(next_bytes < 1518u16))),
                "a frame has at most 1518 bytes (IEEE 802.3 4.4.2.3)");
            if give.to_bool() {
                stamps.send(self.q.read(qh.slice::<0, 4>()));
            }
            if got.to_bool() {
                check!(
                    !b.err | b.last,
                    "err only together with last (stream contract 2)"
                );
                // Same text as the assumption of `fcs_check`, the consumer.
                check!(
                    m_n + word_bytes(b.keep).zext::<11>() <= 1518,
                    "a frame has at most 1518 bytes (stream contract 3)"
                );
                frames.send(b);
            }
            let tsend = Bit::from(owed != 0) & tokens.ready();
            if tsend.to_bool() {
                check!(
                    owed != 0,
                    "a credit token returns a stamp slot taken by a commit"
                );
                tokens.send(U::<1>::from(1u8));
            }
            cover!(give, "a stamp is delivered");
            cover!(got & b.last & !b.err, "a frame is delivered");
            cover!(has & !infr & empty, "a frame waits for its stamp");
            cover!(is_sfd & lvalid, "an orphan stamp is overwritten");
            cover!(is_commit & (count == 15), "the stamp queue fills");
            cover!(tsend, "a credit is returned");

            let push = is_commit;
            let owed_n = mux(give, owed + 1, owed);
            with!(self <= {
                is_sfd ? { latest: stamp, m_raw: raw, lvalid: Bit::One },
                is_commit ? lvalid: Bit::Zero,
                push ? q.at(qt.slice::<0, 4>()): self.latest.get(),
                push ? qt: qt + 1,
                give ? { qh: qh + 1, infr: Bit::One, m_st: m_st + 1 },
                got & (m_n == 0) ? m_fs: m_fs + 1,
                got ? m_n: m_n + word_bytes(b.keep).zext::<11>(),
                got & b.last ? { infr: Bit::Zero, m_n: U::<11>::from(0u8) },
                Bit::One ? owed: mux(tsend, owed_n - 1, owed_n),
            });
        }
    }
}

#[derive(Trace)]
pub struct RxNative32<R: Clock, S: Clock, const ADDR: usize = 9, const DEPTH: usize = 512, const PTR: usize = 10> {
    pub ingress: RxIngress<R>,
    pub pack: Pack32<R>,
    pub data: RxWordFifoOf<R, S, ADDR, DEPTH, PTR>,
    pub ev: EventCdc<R, S>,
    pub cred: CreditCdc<S, R>,
    pub egress: RxEgress32<S>,
}
impl<R: Clock, S: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize>
    Default for RxNative32<R, S, ADDR, DEPTH, PTR>
{
    fn default() -> Self {
        Self {
            ingress: Default::default(),
            pack: Default::default(),
            data: Default::default(),
            ev: Default::default(),
            cred: Default::default(),
            egress: Default::default(),
        }
    }
}
#[lower]
impl<R: Clock, S: Clock, const ADDR: usize, const DEPTH: usize, const PTR: usize>
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>), (Tx<FrameWord32, S>, Tx<RxStamp, S>)>
    for RxNative32<R, S, ADDR, DEPTH, PTR>
{
    async fn run(
        &mut self,
        (raw, sfd, time): (Rx<FrameByte, R>, In<Bit, R>, In<U<96>, S>),
        (frames, stamps): (Tx<FrameWord32, S>, Tx<RxStamp, S>),
    ) {
        let (bt, br) = chan::<FrameByte, R>();
        let (wt, wr) = chan::<FrameWord32, R>();
        let (dt, dr) = chan::<FrameWord32, S>();
        let (et, er) = chan::<U<1>, R>();
        let (ft, fr) = chan::<U<1>, S>();
        let (kt, kr) = chan::<U<1>, S>();
        let (ct, cr) = chan::<U<1>, R>();
        join2(
            join2(
                self.ingress.run((raw, sfd, cr), (bt, et)),
                join2(self.pack.run(br, wt), self.data.run(wr, dt)),
            ),
            join2(
                join2(self.ev.run(er, ft), self.cred.run(kr, ct)),
                self.egress.run((dr, fr, time), (frames, stamps, kt)),
            ),
        )
        .await;
    }
}
#[derive(Trace)]
pub struct TxNative32<
    S: Clock, T: Clock, const TAGGED: bool = false, const LAUNCH_SFD: bool = false,
> {
    pub store: TxWords32G<10, 1024, 11, S, T, TAGGED, LAUNCH_SFD>,
    pub unpack: Unpack32<T>,
}
impl<S: Clock, T: Clock, const TAGGED: bool, const LAUNCH_SFD: bool> Default for TxNative32<S, T, TAGGED, LAUNCH_SFD> {
    fn default() -> Self {
        Self {
            store: Default::default(),
            unpack: Default::default(),
        }
    }
}
#[lower]
impl<S: Clock, T: Clock, const TAGGED: bool, const LAUNCH_SFD: bool>
    Unit<(Rx<FrameWord32, S>, In<U<96>, S>, In<Bit, T>, In<Bit, T>), (Tx<TxCompletion, S>, Tx<FrameByte, T>, Out<Bit, T>, Out<Bit, S>)>
    for TxNative32<S, T, TAGGED, LAUNCH_SFD>
{
    async fn run(
        &mut self,
        (frames, time, sfd, underrun): (Rx<FrameWord32, S>, In<U<96>, S>, In<Bit, T>, In<Bit, T>),
        (stamps, out, mute, nd_sfd): (Tx<TxCompletion, S>, Tx<FrameByte, T>, Out<Bit, T>, Out<Bit, S>),
    ) {
        let (wt, wr) = chan::<FrameWord32, T>();
        join2(
            self.store.run((frames, time, sfd, underrun), (stamps, wt, mute, nd_sfd)),
            self.unpack.run(wr, out),
        )
        .await;
    }
}
