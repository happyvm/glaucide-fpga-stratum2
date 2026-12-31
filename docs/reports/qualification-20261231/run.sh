#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Local, offline qualification. The timing stage reads existing reports.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
reports=$(dirname "$here")
local_report="$reports/local-20261231"
root=$(realpath "$reports/../..")
cd "$root"
mode=${1:-checks}
case "$mode" in
  checks|proofs|cosim|mii|timing|all) ;;
  *) echo 'expected checks, proofs, cosim, mii, timing or all' >&2; exit 2 ;;
esac
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2} CARGO_NET_OFFLINE=true
export RUST_TEST_THREADS=${RUST_TEST_THREADS:-3} PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
mkdir -p out
work=$(mktemp -d "$root/out/qualification.XXXXXXXX")
echo "Artifacts $work"
git rev-parse HEAD > "$work/revision.txt"
git status --porcelain --untracked-files=normal > "$work/changes.txt"
if [[ $mode == all ]]; then
    cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/all.log" 2>&1
    cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/long.log" 2>&1
    python3 "$reports/inventory-20261230/inventory.py" --candidate "$work/all.log" "$work/long.log"
fi
if [[ $mode != cosim ]]; then
    src="$work/profiles"
    cargo build --offline --locked --release -p ntp_fpga --bin top_gen
    python3 "$reports/tx-expiry-20261230/profiles.py" "${CARGO_TARGET_DIR:-target}/release/top_gen" \
        "$src" > "$work/profiles.csv"
    diff -u "$reports/local-20261231/profiles.csv" "$work/profiles.csv"
    top="$src/rtl/arty_top.v"
fi
if [[ $mode == checks || $mode == all ]]; then
    for suite in golden/ntpclient/tests golden/tests formal ntpperf mixed cosim; do
        python3 -m unittest discover "tools/$suite" 2>&1 | tee "$work/${suite//\//-}.log"
        grep -qx 'OK' "$work/${suite//\//-}.log"
    done
    python3 "$reports/rfc-20261230/matrix.py"
    python3 "$reports/rfc-20261230/test_matrix.py"
    python3 "$here/commands.py" "$top" | diff -u "$here/commands.txt" -
    python3 "$here/bucket.py" "$top" "$work/bucket" | diff -u "$here/bucket.txt" -
    python3 "$here/service.py" "$top" "$work/service" | diff -u "$here/service.txt" -
    iverilog -g2012 -s repeated -o "$work/repeat" "$top" "$here/repeat.sv"
    vvp "$work/repeat" | diff -u "$here/repeat.csv" -
    if [[ -n ${MIX_LOGS:-} ]]; then
        mkdir "$work/logs"
        for phase in 8 21; do
            mkdir "$work/logs/$phase"
            cp "$MIX_LOGS/$phase/"*.log "$work/logs/$phase/"
        done
        python3 "$reports/network-20261230/mix/traffic.py" "$top" "$work/logs" --logs --distinct-kod \
            | diff -u "$reports/kod-20261230/mix.csv" -
        diff -u "$reports/network-20261230/mix/frames.csv" "$work/logs/frames.csv"
    fi
    python3 "$here/wire.py" "$reports/network-20261230/mix/frames.csv" | diff -u "$here/wire.csv" -
    for profile in rtl full; do
        iverilog -g2012 -s capture -o "$work/capture" "$src/$profile/arty_top.v" "$local_report/capture.sv"
        vvp "$work/capture" | diff -u "$local_report/capture.csv" -
    done
    echo 'PASS checks'
fi
if [[ $mode == proofs || $mode == all ]]; then
    python3 "$here/limit.py" "$top" | diff -u "$here/limit.txt" -
    bash "$here/proofs.sh" "$src" "$work/proofs"
    for proof in events ticks restart; do
        python3 "$local_report/$proof.py" "$top" "$work/$proof"
    done
    echo 'PASS proofs'
fi
if [[ $mode == cosim || $mode == all ]]; then
    for name in tx-accuracy kod-policy; do
        directory="$reports/$name-20261230"
        bash "$directory/cosim.sh" "$work/$name" | diff -u "$directory/cosim.csv" -
    done
    bash "$here/ready.sh" "$work/ready" | diff -u "$here/ready.csv" -
    bash "$local_report/replay.sh" "$work/strict" | diff -u "$local_report/replay.csv" -
    echo 'PASS cosim'
fi
if [[ $mode == mii || $mode == all ]]; then
    python3 "$here/steps.py" "$top" "$work/steps" | diff -u "$here/steps.csv" -
    python3 "$here/duplicate.py" "$top" "$work/duplicate" | diff -u "$here/duplicate.csv" -
    python3 "$reports/network-20261230/mix/traffic.py" "$top" "$work/mix" --distinct-kod \
        | diff -u "$reports/kod-20261230/mix.csv" -
    diff -u "$reports/network-20261230/mix/frames.csv" "$work/mix/frames.csv"
    python3 "$here/wire.py" "$work/mix/frames.csv" | diff -u "$here/wire.csv" -
    for scenario in edges interleave; do
        python3 "$local_report/$scenario.py" "$top" "$work/$scenario" | diff -u "$local_report/$scenario.csv" -
    done
    echo 'PASS mii'
fi
if [[ $mode == timing || $mode == all ]]; then
    base=$(realpath "${2:?expected directory containing the Vivado reports}")
    if [[ -d "$base/final" ]]; then
        cmp "$top" "$base/profiles/rtl/arty_top.v"
        (cd "$base/route/rtl" && sha256sum --check <<'HASHES'
8dabd456de3c82bfe0c84bba129f35b55a194f27d330a4e521bfe82e7f717433  arty_top.v
7079242fe1f65cdd50bf12e7d88c5ba4d44fc17d0ba91472d34f86b3c9e00f48  arty_top_board.v
HASHES
        )
        python3 "$here/timing.py" "$base/route" "$base/paths"
        python3 "$reports/t3-path-20261231/measure.py" "$base/route" "$base/paths" \
            | diff -u "$local_report/metrics.csv" -
        python3 "$local_report/signoff.py" "$base/final" | diff -u "$local_report/signoff.txt" -
        python3 "$local_report/test_signoff.py" "$base/final"
        echo 'PASS timing SFD'
        exit 0
    fi
    # The archived three placements predate the Rust scheduling correction.
    python3 "$reports/local-20261231/order.py" "$base/profiles" "$src"
    (cd "$base/route/rtl" && sha256sum --check <<'HASHES'
2f15de354c1cb7a211fba943247f754c343f25f88c4a9bbb0dadc85acdd480a1  arty_top.v
7079242fe1f65cdd50bf12e7d88c5ba4d44fc17d0ba91472d34f86b3c9e00f48  arty_top_board.v
HASHES
    )
    for pair in 'route paths default' 'other review explore' 'spread audit spread'; do
        read -r route paths tag <<< "$pair"
        python3 "$here/timing.py" "$base/$route" "$base/$paths" >> "$work/timing.txt"
        python3 "$reports/t3-path-20261231/measure.py" "$base/$route" "$base/$paths" \
            | diff -u "$reports/t3-path-20261231/$tag.csv" -
    done
    diff -u "$here/timing.txt" "$work/timing.txt"
    echo 'PASS timing'
fi
