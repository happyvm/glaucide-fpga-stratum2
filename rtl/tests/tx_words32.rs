// SPDX-License-Identifier: Apache-2.0
//! Exercise the native word port directly, without the MII width adapters.
use ntp_fpga::stream::Ts;
use ntp_fpga::stream32::FrameWord32;
use ntp_fpga::tx_words32::TxWords32G;
use txhdl::comp::{chan, tie, DefaultClock, Running, Unit};
use txhdl::types::{Bit,U};

#[test]
fn native_commit_store_sustains_one_word_per_cycle() {
    let (tx,rx)=chan::<FrameWord32,DefaultClock>();
    let (otx,orx)=chan::<FrameWord32,DefaultClock>();
    let (stx,_srx)=chan::<Ts,DefaultClock>();
    let mut dut=TxWords32G::<10,1024,11,DefaultClock,DefaultClock>::default();
    let mut sim=Running::new(dut.run((rx,tie(U::<96>::from(0u8)),tie(Bit::Zero),tie(Bit::Zero)),(stx,otx)));
    let mut sent=0;let mut got=Vec::new();let mut input_cycles=Vec::new();
    for t in 0..500 {
        if sent<64 && tx.ready().to_bool() {
            tx.send(FrameWord32 {data:U::from(0x10203040u32+sent),keep:U::from(if sent==63 {14u8}else{15u8}),last:Bit::from_bool(sent==63),err:Bit::Zero});
            sent+=1;input_cycles.push(t);
        }
        if let Some(w)=orx.recv() {
            assert_eq!(sent,64,"no release before the final input beat");
            got.push((t,w));
        }
        sim.cycle();if got.len()==64 {break;}
    }
    assert_eq!(input_cycles.len(),64);assert_eq!(got.len(),64);
    assert!(got[0].0>*input_cycles.last().unwrap());
    for (i,(t,w)) in got.iter().enumerate() {
        assert_eq!(input_cycles[i],input_cycles[0]+i);
        assert_eq!(*t,got[0].0+i,"no read bubble at word {i}");
        assert_eq!(w.data.raw(),0x10203040+i as u128);
        assert_eq!(w.keep.raw(),if i==63 {14}else{15});
        assert_eq!(w.last.to_bool(),i==63);assert!(!w.err.to_bool());
    }
}
