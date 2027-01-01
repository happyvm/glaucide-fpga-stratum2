#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Verify each synthesis and common implementation commands before comparison.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
base=$(realpath "${1:?region or net_auto run}")
work=$(realpath "${2:?trial directory}")
dest=$(realpath -m "${3:?new output directory}")
case "$(basename "$base")/${4:-placement}" in
    region/placement) profiles=("$base" "$work"/{region_merge,region_nopsip,region_both,net_auto}) ;;
    net_auto/placement)
        python3 "$sl/check.py" packing/net_auto "$base"
        profiles=("$base" "$work"/{sys_auto,root_auto,all_auto,uart_auto}) ;;
    net_auto/server)
        python3 "$sl/check.py" packing/net_auto "$base"
        profiles=("$base" "$work"/{writes,shared}) ;;
    net_auto/channels)
        python3 "$sl/check.py" packing/net_auto "$base"
        profiles=("$base" "$work"/{chan4,chan8}) ;;
    *) exit 2 ;;
esac
mkdir "$dest"
for d in "${profiles[@]}"; do
    name=$(basename "$d")
    manifest="$sl/selection/input.sha256"
    if [[ $name == uart_auto ]]; then manifest="$sl/uart-crc-nd/uart/input.sha256"; fi
    if [[ $name == writes || $name == shared ]]; then manifest="$sl/server/$name/input.sha256"; fi
    expected=$(awk '$2=="synth/post_synth.dcp" {print $1}' "$manifest")
    [[ $expected =~ ^[0-9a-f]{64}$ ]]
    [[ $(awk '{print $1}' "$d/input.sha256") == "$expected" ]]
    sha256sum --check "$d/input.sha256"
    log="$d/route.log"
    extra=()
    place='place_design -directive AltSpreadLogic_high'
    case "$name" in region_merge|region_both) extra=('opt_design -control_set_merge') ;; esac
    case "$name" in region_nopsip|region_both) place+=' -no_psip' ;; esac
    printf 'Command: %s\n' 'opt_design -directive ExploreArea' "${extra[@]}" "$place" \
        'phys_opt_design -directive Explore' route_design > "$dest/expected.txt"
    grep -E '^Command: (opt|place|phys_opt|route)_design( |$)' "$log" | diff -u "$dest/expected.txt" -
    grep -Fxq '# set_clock_uncertainty -hold 0.050 $clocks' "$log"
    grep -Fxq '# set_param general.maxThreads 2' "$log"
    if [[ $name == region ]]; then
        python3 "$sl/check.py" density/region "$d"
        grep -Eq '^Reset experiment net 128 ->  on u_reset/rst_net( mode=CLOCK_REGION)?$' "$log"
    elif [[ $name == *_auto || $name == writes || $name == shared || $name == chan[48] ]]; then
        grep -Fxq 'Reset experiment net 128 ->  on u_reset/rst_net mode=' "$log"
        sys='64 on u_reset/rst mode=CLOCK_REGION'
        root=CLOCK_REGION
        case "$name" in
            sys_auto|all_auto) sys=' on u_reset/rst mode=' ;;
            uart_auto|writes|shared) sys='64 on u_reset/reset_sys_q_reg_0[0] mode=CLOCK_REGION' ;;
        esac
        case "$name" in root_auto|all_auto) root='' ;; esac
        grep -Fxq "Reset experiment sys 64 -> $sys" "$log"
        if [[ $name == chan[48] ]]; then
            groups=465
            if [[ $name == chan8 ]]; then groups=231; fi
            grep -Fxq "Channel macros $groups width=${name#chan}" "$log"
            grep -Fxq "Verified $groups channel macros after routing" "$log"
        fi
        # The original net_auto log predates the startup_hold diagnostic.
        if [[ $name != net_auto ]] || grep -q '^Reset experiment root ' "$log"; then
            grep -Fxq "Reset experiment root on u_reset/startup_hold mode=$root" "$log"
        fi
    else
        grep -Fxq 'Reset experiment sys 64 -> 64 on u_reset/rst mode=CLOCK_REGION' "$log"
        grep -Fxq "Reset experiment net 128 ->  on u_reset/rst_net mode=CLOCK_REGION" "$log"
    fi
    if [[ $name == chan[48] ]]; then
        # Compare rejected checkpoints only. review.py checks both failure modes.
        [[ ! -e $d/final/arty_sfd.bit && ! -e $d/signoff.txt ]]
        (cd "$d" && sha256sum --check "$sl/channel-place/$name/routed.sha256")
        continue
    fi
    grep -Fxq PASS "$d/signoff.txt"
    (cd "$d" && sha256sum --check images.sha256)
done
if [[ ${4:-placement} == channels ]]; then
    echo "Rejected checkpoints: chan4 failed setup, chan8 failed routing. No candidate image."
    python3 "$sl/channel-place/review.py" "${profiles[@]}" > "$dest/comparison.csv"
    python3 "$sl/channel-place/measure.py" "$work" "${profiles[@]}" > "$dest/banks.csv"
else
    python3 "$sl/compare.py" "${profiles[@]}" > "$dest/comparison.csv"
fi
python3 "$sl/density/measure_density.py" "${profiles[@]}" > "$dest/controls.csv"
python3 "$here/fill.py" "${profiles[@]}" > "$dest/fill.csv"
cat "$dest"/{comparison,controls,fill}.csv
if [[ $(basename "$base") == net_auto && ${4:-placement} != channels ]]; then
    python3 "$sl/auto/resets.py" "${profiles[@]}" > "$dest/resets.csv"
    python3 "$sl/auto/paths.py" "${profiles[@]}" > "$dest/paths.csv"
    if [[ ${4:-placement} == server ]]; then
        python3 "$sl/server/packing.py" "${profiles[@]}" > "$dest/packing.csv"
        python3 "$sl/server/auto/channels.py" "${profiles[@]}" > "$dest/channels.csv"
    else
        python3 "$sl/uart-crc-nd/packing.py" --uart-auto "$base" "$work/uart_auto" > "$dest/uart.csv"
    fi
fi
