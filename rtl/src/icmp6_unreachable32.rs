// SPDX-License-Identifier: Apache-2.0
//! IPv6 UDP port classification and rate-limited ICMPv6 destination unreachable.
//! The NTP path retains its existing UDP validator. Closed ports are checked
//! independently, including the mandatory UDP checksum, before sending an error.
//! The pending error doubles as one input of the ICMPv6 packet arbiter.
use super::comp::{mux, Clock, DefaultClock, Mem, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, csum_ok, sum8};
use super::csum32::word_sum;
use super::ip_rx32::IpDesc32;
use super::ipv6_tx::Ip6TxReq;
use super::stream::Meta;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace};

const IDLE: u8 = 0;
const PORTS: u8 = 1;
const PASS: u8 = 2;
const CLOSED: u8 = 3;
const DRAIN: u8 = 4;
const TX_IDLE: u8 = 0;
const TX_META: u8 = 1;
const TX_PAY: u8 = 2;
// A one-token bucket: at most one error per 100 ms across all sources.
const RATE_CYCLES: u32 = (100_000_000_000u64 / super::CLOCK_PERIOD_PS) as u32;

#[lower]
fn sum64(data: U<64>) -> U<32> {
    word_sum(data.slice::<32, 32>(), U::<4>::from(15u8))
        + word_sum(data.slice::<0, 32>(), U::<4>::from(15u8))
}

#[lower]
fn address_word(addr: U<128>, lane: U<2>) -> U<32> {
    mux(
        lane.bit(1),
        mux(lane.bit(0), addr.slice::<0, 32>(), addr.slice::<32, 32>()),
        mux(lane.bit(0), addr.slice::<64, 32>(), addr.slice::<96, 32>()),
    )
}

#[derive(Trace, Default)]
pub struct Icmp6Unreachable32<const EPHEMERAL: bool> {
    pub st: Reg<U<3>>,
    pub len: Reg<U<16>>,
    pub addr_sum: Reg<U<32>>,
    pub raw_sum: Reg<U<32>>,
    pub quote_len: Reg<U<11>>,
    pub reply_len: Reg<U<11>>,
    pub pos: Reg<U<11>>,
    pub udp_sum: Reg<U<32>>,
    pub quote_sum: Reg<U<32>>,
    pub bad: Reg<Bit>,
    pub cooldown: Reg<U<24>>,
    // Only the quoted UDP prefix occupies RAM. NTP packets never write it.
    #[ram_style("block")]
    pub quote: Mem<U<32>, 512, DefaultClock>,
    pub quote_q: Reg<U<32>>,
    // The error transmitter owns a separate snapshot. RX continues accepting
    // normal NTP packets while an error waits for an IP arbiter grant.
    pub tx_st: Reg<U<2>>,
    pub tx_src: Reg<U<128>>,
    pub tx_dst: Reg<U<128>>,
    pub tx_mac: Reg<U<48>>,
    pub tx_first: Reg<U<64>>,
    pub tx_fragment: Reg<U<64>>,
    pub tx_atomic: Reg<Bit>,
    pub tx_len: Reg<U<11>>,
    pub tx_left: Reg<U<11>>,
    pub tx_index: Reg<U<9>>,
    pub tx_checksum: Reg<U<16>>,
    pub control_active: Reg<Bit>,
    pub last_error: Reg<Bit>,
}

#[lower]
impl<const EPHEMERAL: bool>
    Unit<
        (Rx<IpDesc32>, Rx<FrameWord32>, Rx<Ip6TxReq>, Rx<FrameWord32>),
        (Tx<Meta>, Tx<FrameWord32>, Tx<Ip6TxReq>, Tx<FrameWord32>),
    > for Icmp6Unreachable32<EPHEMERAL>
{
    async fn run(
        &mut self,
        (meta, data, control_meta, control_data): (
            Rx<IpDesc32>,
            Rx<FrameWord32>,
            Rx<Ip6TxReq>,
            Rx<FrameWord32>,
        ),
        (udp_meta, udp_data, icmp_meta, icmp_data): (
            Tx<Meta>,
            Tx<FrameWord32>,
            Tx<Ip6TxReq>,
            Tx<FrameWord32>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let tx_st = self.tx_st.get();
            let incoming = meta.head();
            let word = data.head();
            let have = Bit::from(data.peek().is_some());
            // The input queue already owns a stable descriptor. Peek to
            // pipeline the sums, then pop it together with the ports word.
            let have_meta = Bit::from(meta.peek().is_some());
            let prepare = Bit::from(st == IDLE) & have_meta;
            let dport = word.data.slice::<0, 16>();
            let sport = word.data.slice::<16, 16>();
            // Same listen policy as UdpRx32Of. The split client reserves
            // the ephemeral range for replies from upstream UDP port 123.
            let open = Bit::from(dport == 123u16)
                | (Bit::from_bool(EPHEMERAL)
                    & Bit::from(dport >= 49152u16)
                    & Bit::from(sport == 123u16));
            let ports = Bit::from(st == PORTS);
            let pass = Bit::from(st == PASS);
            let closed = Bit::from(st == CLOSED);
            let drain = Bit::from(st == DRAIN);
            let take = have
                & ((ports & (!open | (udp_meta.ready() & udp_data.ready())))
                    | (pass & udp_data.ready())
                    | closed
                    | drain);
            check!(
                !ports | have_meta,
                "IPv6 descriptor held until UDP ports are accepted"
            );
            let _ = meta.recv_if(take & ports);
            let _ = data.recv_if(take);
            let take_open = take & ports & open;
            if take_open.to_bool() {
                udp_meta.send(Meta {
                    family: Bit::One,
                    src: incoming.src,
                    dst: incoming.dst,
                    len: incoming.len,
                    eth_src: incoming.eth_src,
                    rx_ts: incoming.rx_ts,
                    rx_epoch: incoming.rx_epoch,
                    sport: U::<16>::from(0u8),
                    dport: U::<16>::from(0u8),
                });
            }
            if (take & (pass | (ports & open))).to_bool() {
                udp_data.send(word);
            }

            let atomic = incoming.ipv6_atomic;
            // Recreate the exact admitted IPv6 header for the ICMP quote,
            // including traffic class, flow label and fragment reserved bits.
            let outer_len = incoming.len + mux(atomic, U::<16>::from(8u8), U::<16>::from(0u8));
            let outer_next = mux(atomic, U::<8>::from(44u8), incoming.proto);
            let ipv6_first = U::<4>::from(6u8).concat::<28, 32>(incoming.ipv6_flow)
                .concat::<32, 64>(outer_len.concat::<16, 32>(outer_next.concat::<8, 16>(incoming.hop)));
            let fragment = incoming.ipv6_fragment;
            let fragment_word = U::<8>::from(17u8).concat::<8, 16>(fragment.slice::<34, 8>())
                .concat::<16, 32>(fragment.slice::<32, 2>().zext::<16>() << 1u32);
            let ipv6_fragment = mux(atomic, fragment_word.concat::<32, 64>(fragment.slice::<0, 32>()), U::<64>::from(0u8));
            let max_udp = mux(atomic, U::<16>::from(1184u16), U::<16>::from(1192u16));
            let limit = mux(incoming.len > max_udp, max_udp, incoming.len).slice::<0, 11>();
            let reply_len = limit + mux(atomic, U::<11>::from(56u8), U::<11>::from(48u8));
            let addr_sum = sum8(incoming.src) + sum8(incoming.dst);
            let raw_sum = sum64(ipv6_first) + sum64(ipv6_fragment);
            let cooldown = self.cooldown.get();
            let m_len = self.len.get();
            let capture = take
                & ports
                & !open
                & Bit::from(tx_st == TX_IDLE)
                & Bit::from(cooldown == 0u8)
                & Bit::from(m_len >= 8u8)
                & Bit::from(m_len <= 1518u16)
                & Bit::from(sport != 0u8)
                & Bit::from(word.keep == 15u8)
                & !word.last
                & !word.err;
            let pos = self.pos.get();
            let count = word_bytes(word.keep).zext::<11>();
            let next_pos = pos + count;
            let sum = word_sum(word.data, word.keep);
            let udp_sum = self.udp_sum.get() + sum;
            let quoting = Bit::from(pos < self.quote_len.get());
            let quote_sum = self.quote_sum.get() + mux(quoting, sum, U::<32>::from(0u8));
            let length_word = Bit::from(pos == 4u8);
            let bad_header = length_word
                & (Bit::from(word.keep != 15u8)
                    | Bit::from(word.data.slice::<16, 16>() != m_len)
                    | Bit::from(word.data.slice::<0, 16>() == 0u8));
            let bad =
                self.bad.get() | bad_header | word.err | Bit::from(next_pos.zext::<16>() > m_len);
            let checksum = !csum_fold(quote_sum);
            let finish = take & closed & word.last;
            let verified =
                finish & !bad & Bit::from(next_pos.zext::<16>() == m_len) & csum_ok(udp_sum);

            let index = self.tx_index.get();
            let header_words = mux(self.tx_atomic.get(), U::<9>::from(14u8), U::<9>::from(12u8));
            let in_quote = Bit::from(index >= header_words);
            // Round robin between echo/ND and the pending error. A grant
            // lasts through the last accepted beat, even on a stalled output.
            let control = self.control_active.get();
            let pending = Bit::from(tx_st == TX_META);
            let sending = Bit::from(tx_st == TX_PAY);
            let offered = Bit::from(control_meta.peek().is_some());
            let grant = !control & !sending & (offered | pending) & icmp_meta.ready();
            let send_m = grant & pending & (!offered | !self.last_error.get());
            let pass_m = grant & !send_m;
            let _ = control_meta.recv_if(pass_m);
            let h = control_meta.head();
            let b = control_data.head();
            let forward = control & Bit::from(control_data.peek().is_some()) & icmp_data.ready();
            let _ = control_data.recv_if(forward);
            let send = sending & icmp_data.ready();
            check!(!(control & sending), "one ICMPv6 payload owns the output");
            check!(
                !(grant & offered & pending) | (send_m != self.last_error.get()),
                "competing ICMPv6 transmitters alternate at packet boundaries"
            );
            let left = self.tx_left.get();
            let last = Bit::from(left <= 4u8);
            let read_index = mux(
                in_quote,
                index - header_words + send.zext::<9>(),
                U::<9>::from(0u8),
            );
            // The original source is the response destination. Reuse these
            // addresses for quote words 4..11 instead of shifting a second copy.
            let lane = index.slice::<0, 2>();
            let pair = mux(index.bit(3), self.tx_fragment.get(), self.tx_first.get());
            let prefix = mux(index.bit(0), pair.slice::<0, 32>(), pair.slice::<32, 32>());
            let header = mux(
                index < 4u8,
                mux(
                    index.bit(1),
                    prefix,
                    mux(
                        index.bit(0),
                        U::<32>::from(0u8),
                        U::<16>::from(0x0104u16).concat::<16, 32>(self.tx_checksum.get()),
                    ),
                ),
                mux(
                    index < 8u8,
                    address_word(self.tx_dst.get(), lane),
                    mux(index < 12u8, address_word(self.tx_src.get(), lane), prefix),
                ),
            );
            let output = mux(in_quote, self.quote_q.get(), header);
            if grant.to_bool() {
                icmp_meta.send(Ip6TxReq {
                    dst_mac: mux(send_m, self.tx_mac.get(), h.dst_mac),
                    dst_ip: mux(send_m, self.tx_dst.get(), h.dst_ip),
                    src_ip: mux(send_m, self.tx_src.get(), h.src_ip),
                    next: mux(send_m, U::<8>::from(58u8), h.next),
                    len: mux(send_m, self.tx_len.get().zext::<16>(), h.len),
                    hop: mux(send_m, U::<8>::from(64u8), h.hop),
                });
            }
            if (send | forward).to_bool() {
                let keep = mux(last, word_keep(left.slice::<0, 3>()), U::<4>::from(15u8));
                icmp_data.send(FrameWord32 {
                    data: mux(control, b.data, output),
                    keep: mux(control, b.keep, keep),
                    last: mux(control, b.last, last),
                    err: control & b.err,
                });
            }
            with!(self <= {
                prepare ? {st:U::<3>::from(PORTS),len:incoming.len,
                    addr_sum:addr_sum,raw_sum:raw_sum,
                    quote_len:limit,reply_len:reply_len},
                take & ports ? st:mux(word.last,U::<3>::from(IDLE),
                    mux(open,U::<3>::from(PASS),mux(capture,U::<3>::from(CLOSED),U::<3>::from(DRAIN)))),
                take & (pass | closed | drain) & word.last ? st:U::<3>::from(IDLE),
                capture ? {
                    pos:U::<11>::from(4u8),bad:Bit::Zero,
                    udp_sum:self.addr_sum.get()+m_len.zext::<32>()+U::<32>::from(17u8)+sum,
                    quote_sum:(self.addr_sum.get()<<1u32)+self.raw_sum.get()
                        +self.reply_len.get().zext::<32>()+U::<32>::from(58u8)+U::<32>::from(0x0104u16)+sum,
                    tx_src:incoming.dst,tx_dst:incoming.src,tx_mac:incoming.eth_src,
                    tx_first:ipv6_first,tx_fragment:ipv6_fragment,tx_atomic:atomic,
                    tx_len:self.reply_len.get(),
                },
                take & closed ? {pos:next_pos,udp_sum:udp_sum,quote_sum:quote_sum,bad:bad},
                (capture | (take & closed & quoting)) ?
                    quote.at(mux(capture,U::<9>::from(0u8),pos.slice::<2,9>())):word.data,
                quote_q:self.quote.read(read_index),
                Bit::from(cooldown != 0u8) ? cooldown:cooldown-1u8,
                verified ? {tx_st:U::<2>::from(TX_META),tx_checksum:checksum,
                    tx_left:self.tx_len.get(),tx_index:U::<9>::from(0u8)},
                grant ? {control_active:pass_m,last_error:send_m},
                forward & b.last ? control_active:Bit::Zero,
                send_m ? tx_st:U::<2>::from(TX_PAY),
                send ? {tx_index:index+1u8,tx_left:left-4u8},
                send & last ? {tx_st:U::<2>::from(TX_IDLE),cooldown:U::<24>::from(RATE_CYCLES)},
            });
        }
    }
}
