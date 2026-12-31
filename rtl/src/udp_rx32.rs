// SPDX-License-Identifier: Apache-2.0
//! Native IPv4/IPv6 UDP receiver. Input Meta.len is the IP payload length;
//! sport/dport on input are unused. IP admission and Ethernet FCS validation
//! belong upstream. One output Meta precedes the UDP payload, also in words.
//!
//! A separate checksum branch runs beside payload forwarding. The final beat
//! waits for its registered verdict: no unverified last beat can be accepted
//! as a good NTP request. Invalid length/checksum/IP err becomes last.err.
//! IPv4 permits a zero UDP checksum; IPv6 rejects it. A listen-port wire is
//! sampled on the ports word. Invalid headers produce neither metadata nor data.
use super::comp::{chan, join2, mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, pseudo_v4, pseudo_v6, CsumOut};
use super::csum32::Csum32;
use super::stream::Meta;
use super::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, lower, with, Trace};

const IDLE: u8 = 0;
const PORTS: u8 = 1;
const LENGTH: u8 = 2;
const PREP: u8 = 3;
const META: u8 = 4;
const BODY: u8 = 5;
const VERDICT: u8 = 6;
const DROP: u8 = 7;

#[derive(Trace, Default)]
pub struct UdpRx32Core<const NTP_EPHEMERAL: bool = false> {
    pub st: Reg<U<3>>,
    pub family: Reg<Bit>,
    pub src: Reg<U<128>>,
    pub dst: Reg<U<128>>,
    pub len: Reg<U<16>>,
    pub esrc: Reg<U<48>>,
    pub ts: Reg<U<64>>,
    pub rx_epoch: Reg<U<16>>,
    pub sport: Reg<U<16>>,
    pub dport: Reg<U<16>>,
    pub pseudo: Reg<U<21>>,
    pub ports_sum: Reg<U<17>>,
    pub header_sum: Reg<U<18>>,
    pub seed: Reg<U<16>>,
    pub nock: Reg<Bit>,
    pub left: Reg<U<16>>,
    pub held_data: Reg<U<32>>,
    pub held_keep: Reg<U<4>>,
    pub held_err: Reg<Bit>,
    pub input_last: Reg<Bit>,
    pub m_sent: Reg<U<16>>,
}
#[lower]
impl<const NTP_EPHEMERAL: bool>
    Unit<
        (Rx<Meta>, Rx<FrameWord32>, In<U<16>>, Rx<CsumOut>),
        (Tx<Meta>, Tx<FrameWord32>, Tx<FrameWord32>, Tx<U<16>>),
    > for UdpRx32Core<NTP_EPHEMERAL>
{
    async fn run(
        &mut self,
        (meta, words, listen, rrx): (Rx<Meta>, Rx<FrameWord32>, In<U<16>>, Rx<CsumOut>),
        (out_meta, out, ctx, stx): (Tx<Meta>, Tx<FrameWord32>, Tx<FrameWord32>, Tx<U<16>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let state = self.st.get();
            let w = words.head();
            let incoming = meta.head();
            let last = w.last;
            let input_err = w.err;
            let family = self.family.get();
            let src = self.src.get();
            let dst = self.dst.get();
            let len = self.len.get();
            let have = Bit::from(words.peek().is_some());
            let take_m = Bit::from(state == IDLE) & Bit::from(meta.peek().is_some());
            let _ = meta.recv_if(take_m);
            let ports = Bit::from(state == PORTS);
            let length = Bit::from(state == LENGTH);
            let body = Bit::from(state == BODY);
            let drop = Bit::from(state == DROP);
            let count = word_bytes(w.keep).zext::<16>();
            let left = self.left.get();
            let end = last | Bit::from(count >= left);
            let take = have & (ports | length | drop | (body & ctx.ready() & (end | out.ready())));
            let _ = words.recv_if(take);
            assume!(
                !have
                    | Bit::from(w.keep == 8u8)
                    | Bit::from(w.keep == 12u8)
                    | Bit::from(w.keep == 14u8)
                    | Bit::from(w.keep == 15u8),
                "FrameWord32: keep is contiguous and nonempty"
            );
            assume!(
                !have | last | Bit::from(w.keep == 15u8),
                "FrameWord32: partial only with last"
            );
            assume!(!have | !input_err | last, "FrameWord32: err only with last");

            let ps = mux(
                family,
                pseudo_v6(src, dst, U::<8>::from(17u8), len.zext::<32>()),
                pseudo_v4(
                    src.slice::<0, 32>(),
                    dst.slice::<0, 32>(),
                    U::<8>::from(17u8),
                    len,
                ),
            );
            let ulen = w.data.slice::<16, 16>();
            let ck = w.data.slice::<0, 16>();
            let port_ok = Bit::from(w.data.slice::<0, 16>() == listen.get())
                | (Bit::from_bool(NTP_EPHEMERAL)
                    & Bit::from(w.data.slice::<14, 2>() == 3u8)
                    & Bit::from(w.data.slice::<16, 16>() == 123u16));
            let header_ok = Bit::from(w.keep == 15u8)
                & !last
                & Bit::from(ulen == len)
                & Bit::from(ulen > 8u8)
                & Bit::from(ulen <= 1518u16)
                & (!family | Bit::from(ck != 0u8));
            let header_sum =
                self.ports_sum.get().zext::<18>() + ulen.zext::<18>() + ck.zext::<18>();
            let total = self.pseudo.get().zext::<22>() + self.header_sum.get().zext::<22>();
            let emit_meta = Bit::from(state == META) & out_meta.ready() & stx.ready();
            if emit_meta.to_bool() {
                out_meta.send(Meta {
                    family,
                    src,
                    dst,
                    sport: self.sport.get(),
                    dport: self.dport.get(),
                    len: len - U::<16>::from(8u8),
                    eth_src: self.esrc.get(),
                    rx_ts: self.ts.get(),
                    rx_epoch: self.rx_epoch.get(),
                });
                stx.send(self.seed.get());
            }
            let keep = mux(
                Bit::from(count > left),
                word_keep(left.slice::<0, 3>()),
                w.keep,
            );
            let tail_error = input_err | !last | Bit::from(count != left);
            let feed_checksum = take & body;
            check!(
                !feed_checksum | word_keep_valid(keep),
                "checksum keep is contiguous and nonempty"
            );
            check!(
                !feed_checksum | end | Bit::from(keep == 15u8),
                "only a final checksum beat may be partial"
            );
            check!(
                !feed_checksum
                    | Bit::from(self.m_sent.get() + word_bytes(keep).zext::<16>() <= 1518u16),
                "checksum packet is at most 1518 bytes"
            );
            if (take & body).to_bool() {
                ctx.send(FrameWord32 {
                    data: w.data,
                    keep,
                    last: end,
                    err: input_err & end,
                });
            }
            let result_have = Bit::from(rrx.peek().is_some());
            let verdict = Bit::from(state == VERDICT) & result_have & out.ready();
            let _ = rrx.recv_if(verdict);
            let r = rrx.head();
            let sum_ok = r.ok;
            let nock = self.nock.get();
            let bad = self.held_err.get() | (!nock & !sum_ok);
            let pass = take & body & !end;
            if (pass | verdict).to_bool() {
                out.send(FrameWord32 {
                    data: mux(verdict, self.held_data.get(), w.data),
                    keep: mux(verdict, self.held_keep.get(), w.keep),
                    last: verdict,
                    err: verdict & bad,
                });
            }
            check!(
                !body | Bit::from(left > 0u8),
                "UDP32 payload has a positive remaining length"
            );
            check!(
                !(verdict & !bad)
                    | Bit::from(
                        self.m_sent.get() + word_bytes(self.held_keep.get()).zext::<16>()
                            == len - U::<16>::from(8u8)
                    ),
                "good UDP32 output has exactly the declared payload length"
            );
            with!(self <= {
                take_m ? {family:incoming.family,src:incoming.src,dst:incoming.dst,len:incoming.len,
                    esrc:incoming.eth_src,ts:incoming.rx_ts,rx_epoch:incoming.rx_epoch,st:U::<3>::from(PORTS)},
                take&ports ? {sport:w.data.slice::<16,16>(),dport:w.data.slice::<0,16>(),
                    ports_sum:w.data.slice::<16,16>().zext::<17>()+w.data.slice::<0,16>().zext::<17>(),
                    pseudo:ps.slice::<0,21>(),
                    st:mux(last,U::<3>::from(IDLE),mux(port_ok&Bit::from(w.keep==15u8),U::<3>::from(LENGTH),U::<3>::from(DROP)))},
                take&length ? {header_sum:header_sum,nock: !family&Bit::from(ck==0u8),left:ulen-U::<16>::from(8u8),
                    st:mux(last,U::<3>::from(IDLE),mux(header_ok,U::<3>::from(PREP),U::<3>::from(DROP)))},
                Bit::from(state==PREP) ? {seed:csum_fold(total.zext::<32>()),st:U::<3>::from(META)},
                emit_meta ? {st:U::<3>::from(BODY),m_sent:U::<16>::from(0u8)},
                take&body& !end ? {left:left-count,m_sent:self.m_sent.get()+count},
                take&body&end ? {held_data:w.data,held_keep:keep,held_err:tail_error,input_last:last,st:U::<3>::from(VERDICT)},
                verdict ? st:mux(self.input_last.get(),U::<3>::from(IDLE),U::<3>::from(DROP)),
                take&drop&last ? st:U::<3>::from(IDLE),
            });
        }
    }
}

/// Parser/forwarder and checksum engine communicate through word channels.
#[derive(Trace, Default)]
pub struct UdpRx32Of<const NTP_EPHEMERAL: bool> {
    pub core: UdpRx32Core<NTP_EPHEMERAL>,
    pub checksum: Csum32,
}
pub type UdpRx32 = UdpRx32Of<false>;
#[lower]
impl<const NTP_EPHEMERAL: bool> Unit<(Rx<Meta>, Rx<FrameWord32>, In<U<16>>), (Tx<Meta>, Tx<FrameWord32>)> for UdpRx32Of<NTP_EPHEMERAL> {
    async fn run(
        &mut self,
        (meta, words, listen): (Rx<Meta>, Rx<FrameWord32>, In<U<16>>),
        (out_meta, out): (Tx<Meta>, Tx<FrameWord32>),
    ) {
        let (ctx, crx) = chan::<FrameWord32, DefaultClock>();
        let (stx, srx) = chan::<U<16>, DefaultClock>();
        let (rtx, rrx) = chan::<CsumOut, DefaultClock>();
        join2(
            self.checksum.run((crx, srx), rtx),
            self.core
                .run((meta, words, listen, rrx), (out_meta, out, ctx, stx)),
        )
        .await;
    }
}
