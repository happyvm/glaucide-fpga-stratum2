// SPDX-License-Identifier: Apache-2.0
//! Word-wide version; packet grants and control policy are unchanged.
use super::comp::{mux, Clock, DefaultClock, Reg, Rx, Tx, Unit};
use super::stream::Meta;
use super::stream32::FrameWord32;
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};

/// NTP mode of a server reply (RFC 5905 section 7.3).
pub const MODE_SERVER: u8 = 4;

#[derive(Trace, Default)]
pub struct NtpDemux32 {
    /// A datagram is being forwarded (its `Meta` already sent).
    pub fwd: Reg<Bit>,
    /// Destination of the datagram in progress: 1 = `cli`, 0 = `srv`.
    pub to_cli: Reg<Bit>,
    // Monitors (check!/cover! only): the first payload byte of the datagram is still to be
    // taken, and the previous cycle's offered byte (for the channel-stability assumption).
    pub m_first: Reg<Bit>,
    pub m_pv: Reg<Bit>,
    pub m_pt: Reg<Bit>,
    pub m_pd: Reg<U<32>>,
    pub m_ephemeral: Reg<Bit>,
}

#[lower]
impl Unit<(Rx<Meta>, Rx<FrameWord32>), (Tx<Meta>, Tx<FrameWord32>, Tx<Meta>, Tx<FrameWord32>)>
    for NtpDemux32
{
    async fn run(
        &mut self,
        (meta, payload): (Rx<Meta>, Rx<FrameWord32>),
        (srv_meta, srv, cli_meta, cli): (Tx<Meta>, Tx<FrameWord32>, Tx<Meta>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let fwd = self.fwd.get();
            let sel = self.to_cli.get();
            let have = Bit::from(payload.peek().is_some());
            let b = payload.head();
            let mv = Bit::from(meta.peek().is_some());
            let m = meta.head();

            // Decision on the first byte: mode 4 goes to the client pair.
            let is4 =
                Bit::from(((b.data >> 24u32) & U::<32>::from(7u8)) == U::<32>::from(MODE_SERVER));
            let ephemeral = Bit::from(m.dport.slice::<14, 2>() == 3u8);
            let client = is4 | ephemeral;

            // Idle: take the meta and decide on byte 0 (not taken yet).
            let room_m = mux(client, cli_meta.ready(), srv_meta.ready());
            let go = !fwd & have & mv & room_m;
            let _ = meta.recv_if(go);
            if (go & client).to_bool() {
                cli_meta.send(m);
            }
            if (go & !client).to_bool() {
                srv_meta.send(m);
            }

            // Forwarding: one payload byte per cycle to the selected pair.
            let room_b = mux(sel, cli.ready(), srv.ready());
            let take = fwd & have & room_b;
            let _ = payload.recv_if(take);
            let out = FrameWord32 {
                data: b.data,
                keep: b.keep,
                last: b.last,
                err: b.err,
            };
            if (take & sel).to_bool() {
                cli.send(out);
            }
            if (take & !sel).to_bool() {
                srv.send(out);
            }

            // ---- formal properties (orchestrator; docs/formal.md, rows "NTP serveur" and "Client NTP") ----
            assume!(
                !(self.m_pv.get() & !self.m_pt.get())
                    | (have & Bit::from(b.data == self.m_pd.get())),
                "a channel holds its head until it is taken"
            );
            let first = self.m_first.get();
            check!(!go | !fwd, "a datagram is decided only between datagrams");
            check!(
                !take | fwd,
                "payload bytes are forwarded only inside a datagram, after its meta"
            );
            check!(
                !first | (self.m_pv.get() & !self.m_pt.get()),
                "the first byte has been offered and not taken"
            );
            check!(
                !first | ((Bit::from(((self.m_pd.get() >> 24u32) & 7u8) == MODE_SERVER) | self.m_ephemeral.get()) == sel),
                "the datagram's pair matches the mode of its first byte"
            );
            check!(
                !first | fwd,
                "the first byte is pending only inside a datagram"
            );
            check!(
                !(take & first) | ((is4 | self.m_ephemeral.get()) == sel),
                "mode 4 and ephemeral destinations go to the client pair"
            );
            check!(
                !(go & client & !cli_meta.ready()),
                "the meta of a reply waits for room on the client pair"
            );
            check!(
                !(go & !client & !srv_meta.ready()),
                "the meta of a request waits for room on the server pair"
            );
            check!(!(take & first & !have), "the first byte is a real byte");
            cover!(go & is4, "a server reply is routed to the client");
            cover!(go & !is4, "a request is routed to the server");
            cover!(take & b.last & sel, "a reply datagram is completed");
            cover!(take & b.last & !sel, "a request datagram is completed");
            cover!(!room_b & fwd & have, "back-pressure during a datagram");

            with!(self <= {
                go ? { fwd: Bit::One, to_cli: client, m_ephemeral: ephemeral },
                take & b.last ? fwd: Bit::Zero,
                go ? m_first: Bit::One,
                take ? m_first: Bit::Zero,
                m_pv: have,
                m_pt: take,
                m_pd: b.data,
            });
        }
    }
}
