// Test-only byte interfaces around production word engines, for shared byte oracles.
use ntp_fpga::eth_tx::EthHdr;
use ntp_fpga::ipv4_tx::IpTxReq;
use ntp_fpga::ipv6_tx::Ip6TxReq;
use ntp_fpga::ntp_server::NtpReplyMeta;
use ntp_fpga::stream::{FrameByte, Meta};
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use ntp_fpga::udp4_tx::UdpTxReq;
use ntp_fpga::udp6_tx::Udp6TxReq;
use txhdl::comp::{tie, chan, signal, join2, Clock, DefaultClock, In, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace, Default)]
pub struct Ip4 {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::ipv4_tx32::Ipv4Tx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<IpTxReq>, Rx<FrameByte>, In<U<32>>), (Tx<EthHdr>, Tx<FrameByte>)> for Ip4 {
    async fn run(
        &mut self,
        (req, payload, local_ip): (Rx<IpTxReq>, Rx<FrameByte>, In<U<32>>),
        (hdr, out): (Tx<EthHdr>, Tx<FrameByte>),
    ) {
        let (pt, wr) = chan::<FrameWord32, DefaultClock>();
        let (wt, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(payload, pt),
            join2(
                self.native.run((req, wr, local_ip), (hdr, wt)),
                self.unpack.run(ur, out),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Ip6 {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::ipv6_tx32::Ipv6Tx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<Ip6TxReq>, Rx<FrameByte>), (Tx<EthHdr>, Tx<FrameByte>)> for Ip6 {
    async fn run(
        &mut self,
        (req, payload): (Rx<Ip6TxReq>, Rx<FrameByte>),
        (hdr, out): (Tx<EthHdr>, Tx<FrameByte>),
    ) {
        let (pt, wr) = chan::<FrameWord32, DefaultClock>();
        let (wt, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(payload, pt),
            join2(
                self.native.run((req, wr), (hdr, wt)),
                self.unpack.run(ur, out),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Udp4 {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::udp4_tx32::Udp4Tx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<UdpTxReq>, Rx<FrameByte>, In<U<32>>), (Tx<IpTxReq>, Tx<FrameByte>)> for Udp4 {
    async fn run(
        &mut self,
        (req, payload, local_ip): (Rx<UdpTxReq>, Rx<FrameByte>, In<U<32>>),
        (ip_req, ip_payload): (Tx<IpTxReq>, Tx<FrameByte>),
    ) {
        let (pt, wr) = chan::<FrameWord32, DefaultClock>();
        let (wt, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(payload, pt),
            join2(
                self.native.run((req, wr, local_ip), (ip_req, wt)),
                self.unpack.run(ur, ip_payload),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Udp6 {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::udp6_tx32::Udp6Tx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<Udp6TxReq>, Rx<FrameByte>), (Tx<Ip6TxReq>, Tx<FrameByte>)> for Udp6 {
    async fn run(
        &mut self,
        (req, payload): (Rx<Udp6TxReq>, Rx<FrameByte>),
        (ip_req, ip_payload): (Tx<Ip6TxReq>, Tx<FrameByte>),
    ) {
        let (pt, wr) = chan::<FrameWord32, DefaultClock>();
        let (wt, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(payload, pt),
            join2(
                self.native.run((req, wr), (ip_req, wt)),
                self.unpack.run(ur, ip_payload),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Eth {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::eth_tx32::EthTx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<EthHdr>, Rx<FrameByte>, In<U<48>>), Tx<FrameByte>> for Eth {
    async fn run(
        &mut self,
        (hdr, payload, local_mac): (Rx<EthHdr>, Rx<FrameByte>, In<U<48>>),
        frames: Tx<FrameByte>,
    ) {
        let (pt, wr) = chan::<FrameWord32, DefaultClock>();
        let (wt, ur) = chan::<FrameWord32, DefaultClock>();
        let (finished, _finished) = signal::<Bit, DefaultClock>();
        let (body_len, _body) = signal::<U<16>, DefaultClock>();
        join2(
            self.pack.run(payload, pt),
            join2(
                self.native.run((hdr, wr, local_mac, tie(Bit::Zero), tie(Bit::Zero)), (wt, body_len, finished)),
                self.unpack.run(ur, frames),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Server {
    pub p4: Pack32<DefaultClock>,
    pub p6: Pack32<DefaultClock>,
    pub native: ntp_fpga::ntp_server32::NtpServer32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl
    Unit<
        (
            Rx<Meta>,
            Rx<FrameByte>,
            Rx<Meta>,
            Rx<FrameByte>,
            In<U<96>>,
            In<Bit>,
            In<U<8>>,
            In<U<32>>,
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<32>>,
            In<U<8>>,
            In<U<64>>,
            In<U<16>>,
            In<Bit>,
            In<U<64>>,
            In<U<16>>,
        ),
        (Tx<NtpReplyMeta>, Tx<FrameByte>),
    > for Server
{
    async fn run(
        &mut self,
        (
            meta4,
            req4,
            meta6,
            req6,
            time,
            synced,
            stratum,
            ref_id,
            ref_id6,
            ref_ts,
            root_delay,
            root_disp,
            precision,
            tx_latency,
            rate_limit,
            kod_enable,
            hash_key,
            leak,
        ): (
            Rx<Meta>,
            Rx<FrameByte>,
            Rx<Meta>,
            Rx<FrameByte>,
            In<U<96>>,
            In<Bit>,
            In<U<8>>,
            In<U<32>>,
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<32>>,
            In<U<8>>,
            In<U<64>>,
            In<U<16>>,
            In<Bit>,
            In<U<64>>,
            In<U<16>>,
        ),
        (reply_meta, reply): (Tx<NtpReplyMeta>, Tx<FrameByte>),
    ) {
        let (a_tx, a_rx) = chan::<FrameWord32, DefaultClock>();
        let (b_tx, b_rx) = chan::<FrameWord32, DefaultClock>();
        let (w_tx, w_rx) = chan::<FrameWord32, DefaultClock>();
        let (compare, _unused) = signal::<Bit, DefaultClock>();
        join2(
            join2(self.p4.run(req4, a_tx), self.p6.run(req6, b_tx)),
            join2(
                self.native.run(
                    (
                        meta4, a_rx, meta6, b_rx, time, synced, stratum, ref_id, ref_id6, ref_ts,
                        root_delay, root_disp, precision, tx_latency, rate_limit, kod_enable,
                        hash_key, leak, tie(U::<128>::from(0u8)), tie(U::<12>::from(0u8)),
                    ),
                    (reply_meta, w_tx, compare),
                ),
                self.unpack.run(w_rx, reply),
            ),
        )
        .await;
    }
}


#[derive(Trace, Default)]
pub struct Arb {
    pub p0: Pack32<DefaultClock>,
    pub p1: Pack32<DefaultClock>,
    pub p2: Pack32<DefaultClock>,
    pub p3: Pack32<DefaultClock>,
    pub native: ntp_fpga::tx_arb32::TxArb32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<
    (Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>),
    (Tx<EthHdr>, Tx<FrameByte>)
> for Arb {
    async fn run(&mut self, (h0, p0, h1, p1, h2, p2, h3, p3):
        (Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>, Rx<EthHdr>, Rx<FrameByte>),
        (header, bytes): (Tx<EthHdr>, Tx<FrameByte>)) {
        let (arp, _arp) = signal::<Bit, DefaultClock>();
        let (w0t, w0r) = chan::<FrameWord32, DefaultClock>();
        let (w1t, w1r) = chan::<FrameWord32, DefaultClock>();
        let (w2t, w2r) = chan::<FrameWord32, DefaultClock>();
        let (w3t, w3r) = chan::<FrameWord32, DefaultClock>();
        let (ot, or) = chan::<FrameWord32, DefaultClock>();
        join2(join2(self.p0.run(p0, w0t), self.p1.run(p1, w1t)),
            join2(join2(self.p2.run(p2, w2t), self.p3.run(p3, w3t)),
                join2(self.native.run((h0, w0r, h1, w1r, h2, w2r, h3, w3r, tie(Bit::Zero)), (header, ot, arp)), self.unpack.run(or, bytes))))
            .await;
    }
}
