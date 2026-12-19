// SPDX-License-Identifier: Apache-2.0
//! MII-side frame admission and SFD/credit crossing for native word reception.
use crate::stream::FrameByte;
use txhdl::comp::{mux, Clock, In, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};
use txhdl_parts::cdc::ChanCdc;

/// Stamps that can wait in `clk_sys` for their frame (credits).
pub const STAMP_DEPTH: usize = 16;
/// Nominal `clk_rx` period (100 Mb/s MII), picoseconds.
pub const CLK_RX_PS: u64 = 40_000;
/// `clk_sys` period, picoseconds.
pub const CLK_SYS_PS: u64 = 10_000;
/// Nominal latency from the edge of `clk_rx` that samples the SFD nibble
/// to the edge of `clk_sys` that captures `time`: 2 `clk_rx` cycles, then
/// 3.5 `clk_sys` cycles on average (see the module documentation).
pub const RX_STAMP_LATENCY_PS: u64 = 2 * CLK_RX_PS + 7 * CLK_SYS_PS / 2;
/// [`RX_STAMP_LATENCY_PS`] in units of 2^-32 s, rounded: 494 (115 ns).
pub const RX_STAMP_BIAS: u64 =
    ((RX_STAMP_LATENCY_PS as u128 * (1u128 << 32) + 500_000_000_000) / 1_000_000_000_000) as u64;

/// Event on the `ClkRx` -> `clk_sys` event channel: an SFD was seen.
pub const EV_SFD: u8 = 0;
/// Event: the frame of the last SFD has its first byte in the data FIFO.
pub const EV_COMMIT: u8 = 1;

// ---------------------------------------------------------------------
// ClkRx side
// ---------------------------------------------------------------------

/// `ClkRx` half: overflow handling, SFD and commit events, credits.
#[derive(Trace)]
pub struct RxIngress<R: Clock> {
    /// SFD event sent, waiting for the frame's first byte.
    pub armed: Reg<Bit, R>,
    /// Frame committed, bytes forwarded to the data FIFO.
    pub run: Reg<Bit, R>,
    /// Frame dropped, bytes discarded until `last` or the next SFD.
    pub skip: Reg<Bit, R>,
    /// A cut frame still owes its `last & err` terminator word.
    pub pend: Reg<Bit, R>,
    /// Free stamp slots in `clk_sys`.
    pub cred: Reg<U<5>, R>,
    // Monitors (only read by check!/cover!; pruned in synthesis).
    /// Input bytes of the current frame (since its SFD or the last `last`).
    pub m_in: Reg<U<11>, R>,
    /// Words written to the data FIFO for the open output frame.
    pub m_n: Reg<U<11>, R>,
    /// The current frame (that of the last `sfd` pulse) has had its SFD
    /// event sent and not yet its commit.
    pub m_sfd: Reg<Bit, R>,
}

impl<R: Clock> Default for RxIngress<R> {
    fn default() -> Self {
        RxIngress {
            armed: Reg::default(),
            run: Reg::default(),
            skip: Reg::default(),
            pend: Reg::default(),
            cred: Reg::new(U::<5>::from(STAMP_DEPTH as u8)),
            m_in: Reg::default(),
            m_n: Reg::default(),
            m_sfd: Reg::default(),
        }
    }
}

#[lower]
impl<R: Clock> Unit<(Rx<FrameByte, R>, In<Bit, R>, Rx<U<1>, R>), (Tx<FrameByte, R>, Tx<U<1>, R>)>
    for RxIngress<R>
{
    async fn run(
        &mut self,
        (raw, sfd, tokens): (Rx<FrameByte, R>, In<Bit, R>, Rx<U<1>, R>),
        (words, events): (Tx<FrameByte, R>, Tx<U<1>, R>),
    ) {
        loop {
            R::rising().await;
            let armed = self.armed.get();
            let run = self.run.get();
            let skip = self.skip.get();
            let pend = self.pend.get();
            let cred = self.cred.get();
            let m_in = self.m_in.get();
            let m_n = self.m_n.get();
            let m_sfd = self.m_sfd.get();
            let wroom = words.ready();
            let eroom = events.ready();

            check!(!(armed & run), "armed and run are exclusive");
            check!(!(armed & skip), "armed and skip are exclusive");
            check!(!(run & skip), "run and skip are exclusive");
            check!(
                !pend | !(run | armed),
                "a pending terminator blocks the next frame"
            );
            check!(
                (run | pend) == Bit::from(m_n != 0),
                "an output frame is open exactly while running or owing its terminator"
            );
            check!(
                !run | (m_n == m_in),
                "a running frame forwards every input byte"
            );
            check!(m_n <= 1517, "an open output frame has at most 1517 words");
            check!(!armed | (m_in == 0), "an armed frame has no byte yet");
            check!(!armed | m_sfd, "an armed frame has its own SFD event sent");
            check!(
                cred <= STAMP_DEPTH as u8,
                "credits never exceed the stamp queue depth"
            );

            // Input: always taken, the wire cannot wait.
            let r = raw.recv_if(Bit::One);
            let got = Bit::from(r.is_some());
            let b = r.unwrap_or_default();
            assume!(
                !got | (m_in < 1517) | b.last,
                "a frame has at most 1518 bytes (IEEE 802.3 4.4.2.3)"
            );
            assume!(
                !got | !b.err | b.last,
                "err only together with last (stream contract 2)"
            );
            let s = sfd.get();
            let (tok_b, _tok) = tokens.take();
            let tok = Bit::from(tok_b);
            assume!(
                !tok | (cred != STAMP_DEPTH as u8),
                "a credit token returns a stamp slot taken by a commit"
            );

            // The byte, for the frame in progress.
            let first = got & armed;
            let commit = first & wroom & eroom & (cred != 0);
            let mid = got & run;
            let mid_ok = mid & wroom;
            let cut = mid & !wroom;
            let term = pend & wroom;
            let write = commit | mid_ok | term;
            let wlast = mux(term, Bit::One, b.last);
            let werr = mux(term, Bit::One, b.err);
            let open_after = (run & !(mid_ok & b.last) & !cut) | (commit & !b.last);
            // An SFD while an output frame is open (never from `mii_rx`):
            // the open frame is closed by a terminator.
            let abort = s & open_after;
            let pend_n = (pend & !term) | cut | abort;
            // The SFD of a new frame: its event goes out now, or the frame
            // is dropped whole.
            let sfd_ev = s & eroom & !commit & !pend_n;

            if write.to_bool() {
                check!(
                    !werr | wlast,
                    "err only together with last (stream contract 2)"
                );
                check!(
                    m_n + 1 <= 1518,
                    "a frame has at most 1518 bytes (IEEE 802.3 4.4.2.3)"
                );
                check!(
                    (m_n != 0) | commit,
                    "an output frame starts only with a commit event"
                );
                words.send(FrameByte {
                    data: mux(term, U::<8>::from(0u8), b.data),
                    last: wlast,
                    err: werr,
                });
            }
            if commit.to_bool() {
                check!(m_n == 0, "a commit starts a new output frame");
                check!(m_sfd, "a commit follows its own SFD event");
                check!(
                    cred != 0,
                    "credit flow: a commit always has a free stamp slot"
                );
            }
            if (commit | sfd_ev).to_bool() {
                events.send(mux(commit, U::<1>::from(EV_COMMIT), U::<1>::from(EV_SFD)));
            }
            cover!(commit & !b.last, "a frame is committed");
            cover!(commit & b.last, "a one-byte frame is committed");
            cover!(mid_ok & b.last & !b.err, "a frame is forwarded whole");
            cover!(cut, "an overflow cuts a frame");
            cover!(term, "a cut frame is closed by its terminator");
            cover!(s & armed, "an SFD without bytes leaves an orphan stamp");
            cover!(first & !commit, "a frame is dropped at its first byte");
            cover!(s & !sfd_ev, "a frame is dropped at its SFD");
            cover!(abort, "an SFD inside an open frame closes it");
            cover!(tok, "a credit comes back");

            let armed_n = mux(s, sfd_ev, armed & !got);
            let run_n = !s & ((run & !(got & (b.last | !wroom))) | (commit & !b.last));
            let skip_n = mux(
                s,
                !sfd_ev,
                (skip & !(got & b.last)) | (first & !commit & !b.last) | (cut & !b.last),
            );
            let cred_c = mux(commit, cred - 1, cred);
            let cred_n = mux(tok, cred_c + 1, cred_c);
            let m_in_n = mux(
                s | (got & b.last),
                U::<11>::from(0u8),
                mux(got, m_in + 1, m_in),
            );
            let m_n_n = mux(write & wlast, U::<11>::from(0u8), mux(write, m_n + 1, m_n));
            let m_sfd_n = mux(sfd_ev, Bit::One, mux(s | commit, Bit::Zero, m_sfd));
            with!(self <= {
                armed: armed_n,
                run: run_n,
                skip: skip_n,
                pend: pend_n,
                cred: cred_n,
                m_in: m_in_n,
                m_n: m_n_n,
                m_sfd: m_sfd_n,
            });
        }
    }
}

/// SFD / commit events, `ClkRx` to `clk_sys`.
pub type EventCdc<R, S> = ChanCdc![
    Data = U<1>,
    ADDR = 2,
    DEPTH = 4,
    PTRS = 3,
    WriteClock = R,
    ReadClock = S,
];
/// Credit tokens, `clk_sys` back to `ClkRx`.
pub type CreditCdc<S, R> = ChanCdc![
    Data = U<1>,
    ADDR = 2,
    DEPTH = 4,
    PTRS = 3,
    WriteClock = S,
    ReadClock = R,
];
