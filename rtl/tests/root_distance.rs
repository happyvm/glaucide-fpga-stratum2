// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::root_distance::MAX;
use txhdl::comp::Clock;
crate::cosim::replay_combination!(add_phi_sat, ntp_fpga::root_distance::add_phi_sat, (base: U<33>, phi: U<52>) -> U<33>);
crate::cosim::replay_combination!(add_sat, ntp_fpga::root_distance::add_sat, (a: U<33>, b: U<33>) -> U<33>);
crate::cosim::replay_combination!(disp_sat, ntp_fpga::root_distance::disp_sat, (root_disp: U<32>, disp: U<64>) -> U<33>);
crate::cosim::replay_combination!(half_sat, ntp_fpga::root_distance::half_sat, (root_delay: U<32>, delay: U<64>, min_disp: U<34>) -> U<33>);
crate::cosim::replay_combination!(jitter_sat, ntp_fpga::root_distance::jitter_sat, (jitter: U<64>, rho: U<33>) -> U<33>);
use txhdl::types::U;

fn verify(rdl: u32, dly: u64, rds: u32, dsp: u64, jit: u64, min_disp: u64, rho: u64, phi: u64) {
    let m = MAX as u128;
    let half = ((((rdl as i32 as i128) << 16) + dly as i128).max(min_disp as i128) >> 1) as u128;
    let disp = ((rds as u128) << 16) + dsp as u128;
    let jitter = jit as u128 + rho as u128;
    let h = half_sat(U::from(rdl), U::from(dly), U::from(min_disp));
    let d = disp_sat(U::from(rds), U::from(dsp));
    let j = jitter_sat(U::from(jit), U::from(rho));
    assert_eq!(h.raw(), half.min(m));
    assert_eq!(d.raw(), disp.min(m));
    assert_eq!(j.raw(), jitter.min(m));
    let base = add_sat(h, add_sat(d, j));
    assert_eq!(base.raw(), (half + disp + jitter).min(m));
    assert_eq!(
        add_phi_sat(base, U::from(phi)).raw(),
        (half + disp + jitter + phi as u128).min(m)
    );
}
#[test]
fn saturation_edges_preserve_full_precision_results() {
    let edges = [
        0,
        1,
        MAX - 1,
        MAX,
        MAX + 1,
        2 * MAX - 1,
        2 * MAX,
        2 * MAX + 1,
        2 * MAX + 2,
        u64::MAX,
    ];
    for rdl in [0, 1, (1 << 18) - 1, 1 << 18, (1 << 18) + 1, u32::MAX] {
        for &dly in &edges {
            for rds in [0, (1 << 17) - 1, 1 << 17, u32::MAX] {
                for &dsp in &edges {
                    for &jit in &edges {
                        verify(rdl, dly, rds, dsp, jit, 42_949_673, 256, 1234567);
                    }
                }
            }
        }
    }
    for &min_disp in &[0, 1, (1 << 34) - 1] {
        for &rho in &[0, 1, MAX] {
            for &phi in &[0, MAX - 1, MAX, MAX + 1, (1 << 52) - 1] {
                verify(0, 0, 0, 0, 0, min_disp, rho, phi);
            }
        }
    }
}
#[test]
fn mixed_range_random_inputs_match_an_independent_u128_model() {
    let mut x = 0x9e3779b97f4a7c15u64;
    let mut next = || {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x
    };
    for i in 0..50_000 {
        let (mut rdl, mut dly, mut rds, mut dsp, mut jit) =
            (next() as u32, next(), next() as u32, next(), next());
        if i % 3 == 0 {
            rdl &= 1023;
            rds &= 1023;
            dly &= (1 << 30) - 1;
            dsp &= (1 << 30) - 1;
            jit &= (1 << 30) - 1;
        }
        if i % 3 == 1 {
            rdl &= (1 << 18) - 1;
            rds &= (1 << 17) - 1;
            dly &= (1 << 34) - 1;
            dsp &= (1 << 33) - 1;
            jit &= (1 << 33) - 1;
        }
        let min_disp = next() & ((1 << 34) - 1);
        let rho = next() & MAX;
        let phi = if i % 2 == 0 {
            next() & ((1 << 30) - 1)
        } else {
            next() & ((1 << 52) - 1)
        };
        verify(rdl, dly, rds, dsp, jit, min_disp, rho, phi);
    }
}
