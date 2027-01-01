// SPDX-License-Identifier: Apache-2.0
use ntp_fpga::sync25::{selection::Selection, servo::ServoOf};
use std::fs;

#[test]
fn export_d1() {
    fs::write(
        "servo.v",
        ServoOf::<true>::verilog("arty_top_core_sync_engine_servo"),
    )
    .unwrap();
    fs::write(
        "selection.v",
        Selection::verilog("arty_top_core_sync_engine_selection"),
    )
    .unwrap();
}
