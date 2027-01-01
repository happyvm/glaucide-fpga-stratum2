// SPDX-License-Identifier: Apache-2.0
//! Passive IPv4 error transmitter for the split endpoint. Never applies
//! backpressure to RX. One snapshot is held until the last TX beat.
//! IpClass32 supplies the original header, option words and untrimmed beats.
use super::comp::{mux, Clock, DefaultClock, In, Mem, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, csum_ok};
use super::csum32::word_sum;
use super::ipv4_tx::IpTxReq;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

const IDLE: u8 = 0;
const VERIFY: u8 = 1;
const META: u8 = 2;
const SEND: u8 = 3;
const RATE_CYCLES: u32 = (100_000_000_000u64 / super::CLOCK_PERIOD_PS) as u32;

#[derive(Trace, Default)]
pub struct Icmp4Unreachable32 {
    pub cooldown: Reg<U<23>>,
    pub collecting: Reg<Bit>,
    pub pointer: Reg<U<6>>,
    pub active: Reg<Bit>,
    pub header: Reg<U<128>>,
    pub mac: Reg<U<48>>,
    // Ten option words at most, then the first two words after the IP header.
    pub quote: Mem<U<32>, 16, DefaultClock>,
    pub quote_q: Reg<U<32>>,
    pub phase: Reg<U<2>>,
    pub left: Reg<U<11>>,
    pub udp_sum: Reg<U<32>>,
    pub absent: Reg<Bit>,
    pub bad: Reg<Bit>,
    pub param: Reg<Bit>,
    pub error_sum: Reg<U<32>>,
    pub tx_st: Reg<U<2>>,
    pub tx_index: Reg<U<5>>,
    pub tx_checksum: Reg<U<16>>,
    pub control_active: Reg<Bit>,
    pub last_error: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (
            In<U<128>>,
            In<U<48>>,
            In<U<52>>,
            In<U<32>>,
            Rx<IpTxReq>,
            Rx<FrameWord32>,
        ),
        (Tx<IpTxReq>, Tx<FrameWord32>),
    > for Icmp4Unreachable32
{
    async fn run(
        &mut self,
        (prefix, source_mac, observe, local, control_meta, control_data): (
            In<U<128>>,
            In<U<48>>,
            In<U<52>>,
            In<U<32>>,
            Rx<IpTxReq>,
            Rx<FrameWord32>,
        ),
        (icmp_meta, icmp_data): (Tx<IpTxReq>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let tx_st = self.tx_st.get();
            let cooldown = self.cooldown.get();
            let free = Bit::from(tx_st == IDLE) & Bit::from(cooldown == 0u8);
            let tap = observe.get();
            let data = tap.slice::<0, 32>();
            let keep = tap.slice::<32, 4>();
            let opt = tap.slice::<42, 4>();
            let fault = tap.slice::<46, 6>();
            let pointer = self.pointer.get();
            let first_opt = Bit::from(opt == 0u8);
            let room = free & (first_opt | self.collecting.get());
            let save_opt = tap.bit(39) & room;
            let start = tap.bit(40) & room & (!tap.bit(41) | Bit::from(pointer != 0u8));
            let original = prefix.get();
            let size =
                original.slice::<96, 11>() - (original.slice::<120, 4>().zext::<11>() << 2u32);
            let full = U::<4>::from(15u8);
            let pseudo = word_sum(original.slice::<0, 32>(), full)
                + word_sum(local.get(), full)
                + size.zext::<32>()
                + 17u8;

            let take = self.active.get() & tap.bit(38);
            let phase = self.phase.get();
            let first = Bit::from(phase == 0u8);
            let second = Bit::from(phase == 1u8);
            let quoting = !phase.bit(1);
            let header = self.header.get();
            let ihl = header.slice::<120, 4>();
            let udp = Bit::from(header.slice::<48, 8>() == 17u8);
            let param = self.param.get();
            let sport = data.slice::<16, 16>();
            let dport = data.slice::<0, 16>();
            let open = Bit::from(dport == 123u16)
                | (Bit::from(dport >= 49152u16) & Bit::from(sport == 123u16));
            // Consume the entire Ethernet frame (including the FCS verdict),
            // while summing exactly the IP payload, never the padding.
            let left = self.left.get();
            let count = word_bytes(keep).zext::<11>();
            let n = mux(left < count, left, count);
            let mask = mux(n == 0u8, U::<4>::from(0u8), word_keep(n.slice::<0, 3>()));
            let sum = word_sum(data, mask);
            let payload = header.slice::<96, 16>() - (ihl.zext::<16>() << 2u32);
            let bad = self.bad.get()
                | tap.bit(37)
                | (tap.bit(36) & Bit::from(left > count))
                | (quoting & Bit::from(keep != 15u8))
                | (udp & first & open & !param)
                | (udp & second & Bit::from(data.slice::<16, 16>() != payload));
            let verifying = Bit::from(tx_st == VERIFY);
            let verified = verifying
                & !self.bad.get()
                & (!udp | self.absent.get() | csum_ok(self.udp_sum.get()));
            // The complete, verified IPv4 header adds one's-complement zero.
            let kind = mux(
                param,
                U::<16>::from(0x0c00u16),
                mux(udp, U::<16>::from(0x0303u16), U::<16>::from(0x0302u16)),
            );
            let ptr = mux(param, pointer, U::<6>::from(0u8));
            let checksum =
                !csum_fold(self.error_sum.get() + kind.zext::<32>() + (ptr.zext::<32>() << 8u32));

            // Echo and errors alternate at packet boundaries.
            let control = self.control_active.get();
            let pending = Bit::from(tx_st == META);
            let sending = Bit::from(tx_st == SEND);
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
            let index = self.tx_index.get();
            let last = Bit::from(index == ihl.zext::<5>() + 3u8);
            let length = (ihl.zext::<16>() + 4u8) << 2u32;
            let read_index = index.slice::<0, 4>() - 7u8 + send.zext::<4>();
            let write_index = mux(save_opt, opt, ihl - 5u8 + phase.zext::<4>());
            let output = mux(
                index < 4u8,
                mux(
                    index.bit(1),
                    mux(
                        index.bit(0),
                        header.slice::<64, 32>(),
                        header.slice::<96, 32>(),
                    ),
                    mux(
                        index.bit(0),
                        ptr.zext::<32>() << 24u32,
                        kind.concat::<16, 32>(self.tx_checksum.get()),
                    ),
                ),
                mux(
                    index < 6u8,
                    mux(
                        index.bit(0),
                        header.slice::<0, 32>(),
                        header.slice::<32, 32>(),
                    ),
                    mux(index == 6u8, local.get(), self.quote_q.get()),
                ),
            );
            if grant.to_bool() {
                icmp_meta.send(IpTxReq {
                    dst_mac: mux(send_m, self.mac.get(), h.dst_mac),
                    dst_ip: mux(send_m, header.slice::<0, 32>(), h.dst_ip),
                    proto: U::<8>::from(1u8),
                    len: mux(send_m, length, h.len),
                });
            }
            if (send | forward).to_bool() {
                icmp_data.send(FrameWord32 {
                    data: mux(control, b.data, output),
                    keep: mux(control, b.keep, full),
                    last: mux(control, b.last, last),
                    err: control & b.err,
                });
            }
            check!(!(control & sending), "one ICMPv4 output owner");
            check!(
                !(save_opt | take) | free,
                "ICMPv4 snapshot held until transmission"
            );
            check!(
                !(grant & offered & pending) | (send_m != self.last_error.get()),
                "ICMPv4 arbitration alternates on contention"
            );
            cover!(verified & param, "IPv4 parameter problem admitted");
            cover!(verified & !param & udp, "IPv4 port unreachable admitted");
            cover!(
                verified & !param & !udp,
                "IPv4 protocol unreachable admitted"
            );
            with!(self <= {
                tap.bit(39) & first_opt ? collecting:free,
                save_opt & (first_opt | Bit::from(pointer == 0u8)) ? pointer:fault,
                start ? {
                    active:Bit::One,header:original,mac:source_mac.get(),param:tap.bit(41),
                    phase:U::<2>::from(0u8),left:size,udp_sum:pseudo,
                    bad:Bit::Zero,absent:Bit::Zero,error_sum:U::<32>::from(0u8)
                },
                take ? {left:left-n,udp_sum:self.udp_sum.get()+sum,bad:bad},
                take & second ? absent:Bit::from(data.slice::<0,16>() == 0u8),
                take & quoting ? {phase:phase+1u8,error_sum:self.error_sum.get()+sum},
                save_opt | (take & quoting) ? quote.at(write_index):data,
                quote_q:self.quote.read(read_index),
                take & tap.bit(36) ? {active:Bit::Zero,tx_st:U::<2>::from(VERIFY)},
                Bit::from(cooldown != 0u8) ? cooldown:cooldown-1u8,
                verifying ? tx_st:mux(verified,U::<2>::from(META),U::<2>::from(IDLE)),
                verified ? {tx_checksum:checksum,tx_index:U::<5>::from(0u8),
                    cooldown:U::<23>::from(RATE_CYCLES-1)},
                grant ? {control_active:pass_m,last_error:send_m},
                forward & b.last ? control_active:Bit::Zero,
                send_m ? tx_st:U::<2>::from(SEND),
                send ? tx_index:index+1u8,
                send & last ? tx_st:U::<2>::from(IDLE),
            });
        }
    }
}
