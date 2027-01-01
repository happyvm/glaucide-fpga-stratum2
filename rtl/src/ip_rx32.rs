// SPDX-License-Identifier: Apache-2.0
//! Native IPv4/IPv6 header admission, atomic IPv6 UDP fragments and payload trimming.
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::csum::csum_ok;
use super::eth_rx::EthMeta;
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::prefix32::PrefixHead32;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace, Transaction as TransactionDerive, Value as ValueDerive};

#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct IpDesc32 {
    pub src: U<128>,
    pub dst: U<128>,
    pub proto: U<8>,
    pub len: U<16>,
    pub hop: U<8>,
    pub eth_src: U<48>,
    pub multicast: Bit,
    pub rx_ts: U<64>,
    /// Clock generation captured with this timestamp at RX SFD.
    pub rx_epoch: U<16>,
    /// Original traffic class and flow label. Version, length, next header
    /// and hop are already known from the validated descriptor.
    pub ipv6_flow: U<28>,
    pub ipv6_atomic: Bit,
    /// Atomic UDP fragment: reserved byte, reserved bits and identification.
    /// Next Header, offset and M are fixed by admission.
    pub ipv6_fragment: U<42>,
}
// State holds the remaining option data bytes, whether a TLV length is
// due, whether EOL has been seen, and whether the option list is invalid.
#[lower]
fn ipv4_option_byte(state: U<11>, byte: U<8>) -> U<11> {
    let remaining = state.slice::<0, 8>();
    let needs_length = state.bit(8);
    let padding = state.bit(9);
    let invalid = state.bit(10);
    let in_value = Bit::from(remaining != 0u8);
    let at_type = !padding & !needs_length & !in_value;
    let is_eol = Bit::from(byte == 0u8);
    let is_tlv = Bit::from(byte > 1u8);
    // This local endpoint does not accept loose or strict source routing.
    let source_route = Bit::from(byte == 131u8) | Bit::from(byte == 137u8);
    let bad = invalid | (padding & !is_eol)
        | (needs_length & Bit::from(byte < 2u8)) | (at_type & source_route);
    let left = mux(needs_length, byte - 2u8, mux(in_value, remaining - 1u8, remaining));
    left.zext::<11>()
        | ((at_type & is_tlv).zext::<11>() << 8u32)
        | ((padding | (at_type & is_eol)).zext::<11>() << 9u32)
        | (bad.zext::<11>() << 10u32)
}

// ICMP Parameter Problem points to the first offending octet. The option
// parser owns admission. This observer never changes that decision.
#[lower]
fn option_fault(state: U<11>, byte: U<8>, offset: U<6>, end: U<6>) -> Bit {
    let at_type = Bit::from(state.slice::<0, 10>() == 0u8);
    let room = (end - offset).zext::<8>() + 1u8; // Length includes the preceding type
    let bad_length = state.bit(8) & (Bit::from(byte < 2u8) | Bit::from(byte > room));
    let missing = at_type & Bit::from(byte > 1u8) & Bit::from(offset + 1u8 == end);
    let padding = state.bit(9) & Bit::from(byte != 0u8);
    !state.bit(10) & (bad_length | missing | padding)
}

#[derive(Trace, Default)]
pub struct IpClass32<const V6: bool> {
    pub active: Reg<Bit>,
    pub frag_second: Reg<Bit>,
    pub frag_udp: Reg<Bit>,
    pub frag_first_word: Reg<U<32>>,
    pub opt_count: Reg<U<4>>,
    pub opt_done: Reg<Bit>,
    pub opt_ended_frame: Reg<Bit>,
    // At most 30 halfwords (IHL=15), hence at most 30 * 65535.
    pub opt_sum: Reg<U<21>>,
    pub opt_state: Reg<U<11>>,
    pub icmp: Reg<Bit>,
    pub udp: Reg<Bit>,
    pub left: Reg<U<16>>,
    pub held: Reg<Bit>,
    pub data: Reg<U<32>>,
    pub keep: Reg<U<4>>,
}
#[lower]
impl<const V6: bool>
    Unit<
        (
            Rx<EthMeta>,
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<32>>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
            In<U<2>>,
        ),
        (Tx<IpDesc32>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>,
            Out<U<128>>, Out<U<48>>, Out<U<52>>),
    > for IpClass32<V6>
{
    async fn run(
        &mut self,
        (em, head, words, ip, netmask, ll, gua, gv, sn, assigned): (
            Rx<EthMeta>,
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<32>>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
            In<U<2>>,
        ),
        (im, iw, um, uw, quote4, mac4, observe4): (
            Tx<IpDesc32>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>,
            Out<U<128>>, Out<U<48>>, Out<U<52>>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let h = head.head();
            let e = em.head();
            let v6 = Bit::from(V6);
            let src = mux(
                v6,
                h.data.slice::<128, 128>(),
                h.data.slice::<32, 32>().zext::<128>(),
            );
            let dst = mux(
                v6,
                h.data.slice::<0, 128>(),
                h.data.slice::<0, 32>().zext::<128>(),
            );
            let outer_proto = mux(v6, h.data.slice::<264, 8>(), h.data.slice::<80, 8>());
            let hop = mux(v6, h.data.slice::<256, 8>(), h.data.slice::<88, 8>());
            let tl = h.data.slice::<128, 16>();
            let ihl = h.data.slice::<152, 4>();
            let ipv4_header_len = ihl.zext::<16>() << 2u32;
            let ip_len = mux(v6, h.data.slice::<272, 16>(), tl - ipv4_header_len);
            let s4 = src.slice::<0, 32>();
            let hi = s4.slice::<24, 8>();
            // The configured mask only describes our own subnet. /31 and
            // /32 have no directed broadcast (RFC 3021, section 2.2).
            let mask = netmask.get();
            let directed = Bit::from(mask < 0xffff_fffeu32)
                & Bit::from(s4 == (ip.get() | !mask));
            let src4 = !directed
                & Bit::from(hi != 0u8)
                & Bit::from(hi != 127u8)
                & Bit::from(hi < 224u8)
                & Bit::from(s4 != ip.get());
            // Final delivery does not decrement TTL or require a minimum
            // value (RFC 1122 section 3.2.1.7). Preserve it in the descriptor.
            let basic4 = Bit::from(h.data.slice::<156, 4>() == 4u8)
                & Bit::from(ihl >= 5u8)
                & !e.multicast
                & !e.src.bit(40)
                & Bit::from((h.data.slice::<96, 16>() & 0x3fffu16) == 0u8)
                & Bit::from(tl > ipv4_header_len)
                & src4
                & Bit::from(dst.slice::<0, 32>() == ip.get());
            let own_ll = Bit::from(dst == ll.get());
            // Gate unicast before either UDP path (including atomic fragments)
            // and echo. Keep multicast reception open throughout DAD.
            let own = ((assigned.get().bit(0) & own_ll)
                | (assigned.get().bit(1) & gv.get() & Bit::from(dst == gua.get())))
                & !e.dst.bit(40);
            let snaddr =
                U::<128>::from(0xff0200000000000000000001ff000000u128) | sn.get().zext::<128>();
            let snmac = U::<48>::from(0x3333ff000000u64) | sn.get().zext::<48>();
            let solicited = Bit::from(dst == snaddr) & Bit::from(e.dst == snmac);
            let all_nodes = Bit::from(dst == 0xff020000000000000000000000000001u128)
                & Bit::from(e.dst == 0x333300000001u64);
            let group = solicited | all_nodes;
            let top = src.slice::<32, 96>();
            let low = src.slice::<0, 32>();
            let usrc = !(Bit::from(top == 0u8) & Bit::from(low <= 1u8))
                & Bit::from(top != 0xffffu32)
                & Bit::from(src != ll.get())
                & !(gv.get() & Bit::from(src == gua.get()));
            let valid6 = Bit::from(h.data.slice::<316, 4>() == 6u8)
                & !e.src.bit(40)
                & Bit::from(ip_len != 0u8)
                & Bit::from(src.slice::<120, 8>() != 0xffu8);
            let header_available = !self.active.get()
                & Bit::from(head.peek().is_some())
                & Bit::from(em.peek().is_some());
            let w = words.head();
            let word_available = Bit::from(words.peek().is_some());
            let scan_options = !v6 & h.complete & h.payload & basic4
                & Bit::from(ihl > 5u8);
            let opt_done = self.opt_done.get();
            let opt_count = self.opt_count.get();
            let opt_first = Bit::from(opt_count == 0u8);
            let take_opt = header_available & scan_options & !opt_done & word_available;
            let next_opt_count = opt_count + 1u8;
            let last_opt = w.last | Bit::from(next_opt_count == ihl - 5u8);
            let opt_sum = mux(opt_first, h.sum.slice::<0, 21>(), self.opt_sum.get())
                + w.data.slice::<16, 16>().zext::<21>() + w.data.slice::<0, 16>().zext::<21>();
            let opt_state = self.opt_state.get();
            let opt_lane0 = ipv4_option_byte(opt_state, w.data.slice::<24, 8>());
            let opt_lane1 = ipv4_option_byte(opt_lane0, w.data.slice::<16, 8>());
            let opt_lane2 = ipv4_option_byte(opt_lane1, w.data.slice::<8, 8>());
            let next_opt_state = ipv4_option_byte(opt_lane2, w.data.slice::<0, 8>());
            let clean_options = !opt_state.bit(10) & Bit::from(opt_state.slice::<0, 9>() == 0u8);
            let options_ok = mux(
                scan_options,
                opt_done & !self.opt_ended_frame.get() & clean_options,
                Bit::from(ihl == 5u8),
            );
            // The held header cannot change until take_h. Select the sum
            // with registered state, independently of address/length checks.
            // options_ok blocks admission until the last option is included.
            let header_sum = mux(opt_done, self.opt_sum.get().zext::<32>(), h.sum);
            let valid4 = basic4 & options_ok & csum_ok(header_sum);
            let valid = h.complete & h.payload & mux(v6, valid6, valid4);
            // Only atomic UDP is supported. Offset zero and M=0 mean the
            // packet is independent of every other fragment with this ID.
            let scan_frag = valid & v6 & own & usrc
                & Bit::from(outer_proto == 44u8) & Bit::from(ip_len > 8u8);
            let frag_second = self.frag_second.get();
            let frag_first = header_available & scan_frag & !frag_second & word_available;
            let first_atomic_udp = Bit::from(w.data.slice::<24, 8>() == 17u8)
                & Bit::from((w.data & 0x0000_fff9u32) == 0u8);
            let atomic_udp = scan_frag & frag_second & word_available
                & self.frag_udp.get() & !w.last;
            let len = mux(atomic_udp, ip_len - 8u8, ip_len);
            let proto = mux(atomic_udp, U::<8>::from(17u8), outer_proto);
            let to_i = valid
                & mux(
                    v6,
                    Bit::from(outer_proto == 58u8) & (own | group),
                    Bit::from(outer_proto == 1u8),
                );
            let to_u = atomic_udp | (valid & Bit::from(outer_proto == 17u8) & (!v6 | (own & usrc)));
            let finish_frag = word_available & (frag_second | w.last);
            let take_h = header_available
                & (!scan_frag | finish_frag)
                & (!scan_options | opt_done)
                & (!(to_i | to_u) | (to_i & im.ready()) | (to_u & um.ready()));
            let skip_frag_word = frag_first | (take_h & scan_frag);
            let _ = head.recv_if(take_h);
            let _ = em.recv_if(take_h);
            let ipv6_flow = mux(v6, h.data.slice::<288, 28>(), U::<28>::from(0u8));
            let fragment = self.frag_first_word.get();
            let ipv6_fragment = mux(atomic_udp,
                fragment.slice::<16, 8>().concat::<2, 10>(fragment.slice::<1, 2>()).concat::<32, 42>(w.data),
                U::<42>::from(0u8));
            let desc = IpDesc32 {
                src,
                dst,
                proto,
                len,
                hop,
                eth_src: e.src,
                multicast: v6 & group,
                rx_ts: e.ts,
                rx_epoch: e.rx_epoch,
                ipv6_flow, ipv6_atomic: atomic_udp, ipv6_fragment,
            };
            if (take_h & to_i).to_bool() {
                im.send(desc);
            }
            if (take_h & to_u).to_bool() {
                // Admission proved dst is one of the local addresses. Build the
                // same value from configuration so constant bits do not fill
                // every UDP metadata queue. Keep the received dst for ICMP.
                let local_dst = mux(v6, mux(own_ll, ll.get(), gua.get()), ip.get().zext::<128>());
                um.send(IpDesc32 {
                    src,
                    dst: local_dst,
                    proto,
                    len,
                    hop,
                    eth_src: e.src,
                    multicast: v6 & group,
                    rx_ts: e.ts,
                    rx_epoch: e.rx_epoch,
                    ipv6_flow, ipv6_atomic: atomic_udp, ipv6_fragment,
                });
            }
            let count = word_bytes(w.keep).zext::<16>();
            let left = self.left.get();
            let fi = self.icmp.get();
            let fu = self.udp.get();
            let fwd = fi | fu;
            let held = self.held.get();
            let end = w.last | Bit::from(count >= left);
            let hold = !held & Bit::from(count >= left) & !w.last;
            let emit = fwd & mux(held, w.last, !hold);
            let room = (fi & iw.ready()) | (fu & uw.ready());
            let take = self.active.get() & Bit::from(words.peek().is_some()) & (!emit | room);
            let _ = words.recv_if(take | skip_frag_word | take_opt);

            // Passive error path on the split top. Never wait for an ICMP
            // error slot. Only unicast, unfragmented IPv4 with a complete
            // checksum and at least eight bytes to quote can start capture.
            let opt_pos = U::<6>::from(20u8) + (opt_count.zext::<6>() << 2u32);
            let opt_end = ipv4_header_len.slice::<0, 6>();
            let bad0 = option_fault(opt_state, w.data.slice::<24, 8>(), opt_pos, opt_end);
            let bad1 = option_fault(opt_lane0, w.data.slice::<16, 8>(), opt_pos+1u8, opt_end);
            let bad2 = option_fault(opt_lane1, w.data.slice::<8, 8>(), opt_pos+2u8, opt_end);
            let bad3 = option_fault(opt_lane2, w.data.slice::<0, 8>(), opt_pos+3u8, opt_end);
            let fault = mux(bad0, opt_pos, mux(bad1, opt_pos+1u8,
                mux(bad2, opt_pos+2u8, mux(bad3, opt_pos+3u8, U::<6>::from(0u8)))));
            let observe = !v6 & take_h & h.complete & h.payload & basic4
                & csum_ok(header_sum) & Bit::from(outer_proto != 1u8)
                & Bit::from(ip_len >= 8u8) & Bit::from(tl <= 1500u16)
                & (Bit::from(ihl == 5u8) | (opt_done & !self.opt_ended_frame.get()));
            quote4.set(h.data.slice::<32, 128>());
            mac4.set(e.src);
            // 51:46 pointer, 45:42 option index, 41 bad options, 40 header,
            // 39 option, 38 payload, 37 error, 36 last, 35:32 keep, 31:0 data.
            observe4.set(fault.concat::<4, 10>(opt_count)
                .concat::<1, 11>((!options_ok).zext::<1>())
                .concat::<1, 12>(observe.zext::<1>())
                .concat::<1, 13>(take_opt.zext::<1>())
                .concat::<1, 14>(take.zext::<1>())
                .concat::<1, 15>(w.err.zext::<1>())
                .concat::<1, 16>(w.last.zext::<1>())
                .concat::<4, 20>(w.keep).concat::<32, 52>(w.data));
            let keep = mux(
                Bit::from(count > left),
                word_keep(left.slice::<0, 3>()),
                w.keep,
            );
            let okeep = mux(held, self.keep.get(), keep);
            let olast = held | end;
            let oerr = olast & (w.err | (!held & w.last & Bit::from(count < left)));
            let ob = FrameWord32 {
                data: mux(held, self.data.get(), w.data),
                keep: okeep,
                last: olast,
                err: oerr,
            };
            if (take & emit & fi).to_bool() {
                iw.send(ob);
            }
            if (take & emit & fu).to_bool() {
                uw.send(ob);
            }
            check!(
                !take_opt | (Bit::from(h.sum <= 655350u32) & Bit::from(opt_count < 10u8)),
                "IPv4 sum covers five prefix words and at most ten option words"
            );
            check!(
                !(!v6 & header_available & options_ok) | Bit::from(opt_done == scan_options),
                "IPv4 checksum selects the complete header under backpressure"
            );
            check!(
                !fwd | held | Bit::from(left > 0u8),
                "native IP forwarding has a positive remaining length"
            );
            check!(
                !(take & emit) | olast | Bit::from(okeep == 15u8),
                "FrameWord32: partial only with last"
            );
            check!(!(to_i & to_u), "one IP packet can be admitted to only one protocol");
            check!(!fwd | self.active.get(), "IP payload is forwarded only inside an admitted packet");
            check!(!(fi & fu), "IP payload stays on one protocol channel");
            check!(!(take_h & !v6 & (to_i | to_u)) | (valid4 & csum_ok(header_sum)), "IPv4 admission requires the complete valid header checksum");
            check!(!(take_h & v6 & to_u) | (own & usrc & Bit::from(proto == 17u8)), "IPv6 UDP admission requires local destination and unicast source");
            check!(!(take_h & v6 & to_i) | ((own | group) & Bit::from(proto == 58u8)), "IPv6 ICMP admission permits only local, solicited-node or link-local all-nodes traffic");
            check!(!(take & emit) | !oerr | olast, "FrameWord32: err only with last");
            cover!(take_h & to_i, "an IP packet is admitted to ICMP");
            cover!(take_h & to_u, "an IP packet is admitted to UDP");
            cover!(take_h & !(to_i | to_u), "an invalid or unsupported IP packet is discarded");
            with!(self <= {
                take_opt ? {opt_count:next_opt_count,opt_sum:opt_sum,opt_state:next_opt_state,
                    opt_done:last_opt,opt_ended_frame:w.last},
                frag_first ? {frag_second: !w.last, frag_udp: first_atomic_udp, frag_first_word:w.data},
                take_h ? {active:h.payload & !(scan_frag & w.last) & !(scan_options & self.opt_ended_frame.get()),
                    icmp:to_i,udp:to_u,left:len,
                    held:Bit::Zero,frag_second:Bit::Zero,opt_count:U::<4>::from(0u8),
                    opt_done:Bit::Zero,opt_state:U::<11>::from(0u8)},
                take&fwd& !held& !end ? left:left-count,
                take&fwd&hold ? {held:Bit::One,data:w.data,keep:keep},
                take&w.last ? {active:Bit::Zero,icmp:Bit::Zero,udp:Bit::Zero,held:Bit::Zero},
            });
        }
    }
}
#[derive(Trace, Default)]
pub struct Desc4 {}
#[lower]
impl Unit<Rx<IpDesc32>, Tx<IpMeta>> for Desc4 {
    async fn run(&mut self, inp: Rx<IpDesc32>, out: Tx<IpMeta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let m = inp.head();
            let _ = inp.recv_if(take);
            if take.to_bool() {
                out.send(IpMeta {
                    src: m.src.slice::<0, 32>(),
                    dst: m.dst.slice::<0, 32>(),
                    proto: m.proto,
                    len: m.len,
                    eth_src: m.eth_src,
                    ttl: m.hop,
                    rx_ts: m.rx_ts,
                    rx_epoch: m.rx_epoch,
                });
            }
        }
    }
}
#[derive(Trace, Default)]
pub struct Desc6 {}
#[lower]
impl Unit<Rx<IpDesc32>, Tx<Ip6Meta>> for Desc6 {
    async fn run(&mut self, inp: Rx<IpDesc32>, out: Tx<Ip6Meta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let m = inp.head();
            let _ = inp.recv_if(take);
            if take.to_bool() {
                out.send(Ip6Meta {
                    src: m.src,
                    dst: m.dst,
                    next: m.proto,
                    len: m.len,
                    hop: m.hop,
                    eth_src: m.eth_src,
                    multicast: m.multicast,
                    rx_ts: m.rx_ts,
                    rx_epoch: m.rx_epoch,
                });
            }
        }
    }
}
