#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with the private R02 fixture available.
set -euo pipefail
umask 077
test -f "${KEYS:?Set KEYS to the R02 lab test fixture}"
report="$PWD/docs/reports/r02-20270101/arty/simulation"
reports="$PWD/docs/reports"
turn="$reports/s01-turn-20270101"
mkdir -p out
work=$(mktemp -d "$PWD/out/r02-arty-sim.XXXXXXXX")
echo "Private work directory: $work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true
export SOURCE_DATE_EPOCH=1798761600 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden"
unset PYTHONOPTIMIZE GLAUCIDE_COSIM_DIR
bash "$reports/r02-nd6-20270101/dad/generate.sh" "$work" "$KEYS" \
    "$reports/r02-20270101/icmp4/inputs.sha256"

# Adapt the S01 locked bench for a post-DAD start without changing the DUT.
for profile in compact sfd; do
    top="$work/rtl/arty_top.v"
    if [[ $profile == sfd ]]; then top="$work/synth/rtl/arty_top.v"; fi
    run="$work/$profile"
    mkdir "$run"
    {
        sed -e '/^endmodule$/d' -e 's/ || (reserve && grants!=0)//' \
            "$reports/s01-top-20270101/top.sv"
        sed -e '/wire .* usable=/d' -e '/^  wire .* winners=/,+1d' \
            -e '/^  reg .*retained=/,$d' "$reports/s01-access-20270101/monitor.svh"
        echo "  initial force dut.core.icmp6.dad_transmits = 8'd0;"
        cat "$turn/locked.svh" "$turn/monitor.svh"
    } >"$run/top.sv"
    verilator --binary --timing -j 3 -Wno-fatal --top-module route_top_tb \
        --Mdir "$run/obj" -DCHECK_METADATA -DDEFERRED "$run/top.sv" "$top" \
        "$PWD"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$run/build.log" 2>&1
done
python3 "$report/campaign.py" "$work" >"$work/results.csv"
diff -u "$report/results.csv" "$work/results.csv"

cargo test --release --offline --locked -p ntp_fpga --test top_split32 -- \
    --test-threads=1 --nocapture --exact \
    server_t3_error_during_mixed_icmp_burst_at_mii_100mbit \
    server_xleave_uses_confirmed_tx_sfd_under_icmp_load \
    split_mii_admission_keeps_wire_rate_and_t3_for_alternating_families \
    split_clock_preserves_distinct_off_subnet_ipv4_load_clients \
    client_t1_uses_confirmed_sfd_during_icmp_bursts \
    cold_france_four_sources_sync_the_mixed_server \
    icmp4_rejects_invalid_frames_then_limits_errors_without_blocking_ntp \
    >"$work/rust.log" 2>&1
grep 'test result: ok. 7 passed; 0 failed' "$work/rust.log"
