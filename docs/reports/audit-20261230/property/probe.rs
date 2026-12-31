// SPDX-License-Identifier: Apache-2.0
// Appended only to the temporary copy of rtl/tests/sync_state.rs by build.py.
fn audit_time(b: &Bench, now: u64, epoch: u64) {
    b.time.set(U::new(((now as u128) << 32) | epoch as u128));
}

fn audit_snap(s: Snap) -> String {
    format!(
        "{} {} {} {} {} {} {}",
        s.synced as u8, s.stratum, s.ref_id, s.ref_ts, s.root_delay, s.root_disp, s.leap
    )
}

fn audit_case(line: &str) -> String {
    use ntp_fpga::{ntp_types::elapsed, root_distance as dist, servo};
    let fields = |s: &str| {
        s.split_whitespace()
            .map(|w| w.parse::<u64>().unwrap())
            .collect::<Vec<_>>()
    };
    let mut parts = line.split(';');
    let header = fields(parts.next().unwrap());
    match header.as_slice() {
        [0, now, then, offset] => {
            let age = elapsed(U::from(*now), U::from(*then));
            format!(
                "{} {} {}",
                age.raw(),
                servo::above_step(U::from(*offset)).to_bool() as u8,
                servo::above_panic(U::from(*offset)).to_bool() as u8
            )
        }
        [1, rdl, delay, floor, rds, disp, jitter, rho, phi] => {
            let half = dist::half_sat(U::from(*rdl as u32), U::from(*delay), U::from(*floor));
            let base = dist::disp_sat(U::from(*rds as u32), U::from(*disp));
            let noise = dist::jitter_sat(U::from(*jitter), U::from(*rho));
            let total = dist::add_phi_sat(
                dist::add_sat(dist::add_sat(half, base), noise),
                U::from(*phi),
            );
            format!(
                "{} {} {} {}",
                half.raw(),
                base.raw(),
                noise.raw(),
                total.raw()
            )
        }
        [2] => {
            let mut b = bench_for_epoch::<true>();
            let mut out = Vec::new();
            for step in parts {
                let v = fields(step);
                assert!(matches!(v.len(), 6 | 18));
                audit_time(&b, v[0], v[1]);
                b.corrected_at.set(U::from(v[2]));
                b.servo.set(Bit::from_bool(v[3] != 0));
                b.prec.set(U::from(v[4] as u8));
                if v.len() == 18 {
                    b.push(Selected {
                        epoch: Bit::from_bool(v[6] != 0),
                        valid: Bit::from_bool(v[7] != 0),
                        peer: U::from(v[8] as u8),
                        stratum: U::from(v[9] as u8),
                        leap: U::from(v[10] as u8),
                        t4: U::from(v[11]),
                        root_delay: U::from(v[12] as u32),
                        root_disp: U::from(v[13] as u32),
                        delay: U::from(v[14]),
                        disp: U::from(v[15]),
                        jitter: U::from(v[16]),
                        offset: U::from(v[17]),
                        ..Default::default()
                    });
                }
                b.run(v[5] as usize);
                out.push(audit_snap(b.snap()));
            }
            out.join(";")
        }
        _ => panic!("invalid audit command"),
    }
}

#[test]
fn generated_probe() {
    use std::io::{BufRead, Write};
    println!("PROBE");
    for line in std::io::stdin().lock().lines() {
        println!("RESULT {}", audit_case(&line.unwrap()));
        std::io::stdout().flush().unwrap();
    }
}
