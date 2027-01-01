// SPDX-License-Identifier: Apache-2.0
//! Native IPv4 echo reply, one word per cycle with a late checksum verdict.
use super::comp::{mux, Clock, DefaultClock, Out, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, csum_ok};
use super::csum32::word_sum;
use super::ipv4_rx::IpMeta;
use super::ipv4_tx::IpTxReq;
use super::stream32::FrameWord32;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

#[derive(Trace, Default)]
pub struct IcmpEcho32 {
    pub active: Reg<Bit>,
    pub reply: Reg<Bit>,
    pub sum: Reg<U<32>>,
}

#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameWord32>), (Tx<IpTxReq>, Tx<FrameWord32>, Out<U<39>>, Out<U<128>>)> for IcmpEcho32 {
    async fn run(
        &mut self,
        (meta, payload): (Rx<IpMeta>, Rx<FrameWord32>),
        (req, out_payload, error_beat, error_dst): (Tx<IpTxReq>, Tx<FrameWord32>, Out<U<39>>, Out<U<128>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let first = !self.active.get();
            let word = payload.head();
            let m = meta.head();
            let have = Bit::from(payload.peek().is_some());
            let valid = Bit::from(word.data.slice::<16, 16>() == 0x0800u16)
                & Bit::from(word.keep == 15u8)
                & !word.last
                & Bit::from(m.len >= 8u8);
            let start = first & valid;
            let reply = mux(first, valid, self.reply.get());
            let take = have
                & (!first | Bit::from(meta.peek().is_some()))
                & (!start | req.ready())
                & (!reply | out_payload.ready());
            let _ = payload.recv_if(take);
            let _ = meta.recv_if(take & first);
            let sum =
                mux(first, U::<32>::from(0u8), self.sum.get()) + word_sum(word.data, word.keep);
            error_beat.set(super::ntp_icmp::tap(word.data, take, word.last,
                word.keep, !word.err & csum_ok(sum)));
            error_dst.set(mux(take & first, m.dst.zext::<128>(), U::<128>::from(0u8)));
            let ck = csum_fold(word.data.slice::<0, 16>().zext::<32>() + U::<32>::from(0x0800u32));
            if (take & start).to_bool() {
                req.send(IpTxReq {
                    dst_mac: m.eth_src,
                    dst_ip: m.src,
                    proto: U::<8>::from(1u8),
                    len: m.len,
                });
            }
            if (take & reply).to_bool() {
                out_payload.send(FrameWord32 {
                    data: mux(first, ck.zext::<32>(), word.data),
                    keep: word.keep,
                    last: word.last,
                    err: word.last & (word.err | !csum_ok(sum)),
                });
            }
            check!(
                !take | !start | req.ready(),
                "echo descriptor is accepted with its first word"
            );
            check!(!self.reply.get() | self.active.get(), "echo forwarding belongs to an active request");
            check!(!(take & first & reply) | valid, "only supported echo request headers generate replies");
            cover!(take & start, "an IPv4 echo request produces a reply descriptor");
            cover!(take & first & !valid, "a non-echo or truncated ICMP request is ignored");
            cover!(take & reply & word.last & !csum_ok(sum), "bad echo checksum aborts the reply");
            with!(self <= {
                take ? { active: !word.last, reply: reply & !word.last, sum: sum },
            });
        }
    }
}
