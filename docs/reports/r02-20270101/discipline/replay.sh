#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 CARGO_NET_OFFLINE=true
unset PYTHONOPTIMIZE
work=$(realpath -m "$1")
extra=()
if [[ ${2:-} == step ]]; then extra=(--test d1_step); fi
if [[ ${2:-} == evidence ]]; then extra=(--test clock_filter --test selection); fi
mkdir "$work"
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}" TMPDIR="$work"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test servo --test client_sync "${extra[@]}" >"$work/tests.jsonl"
python3 -u - "$work" "${2:-}" <<'PY'
from tools.cosim import replay
import sys
from pathlib import Path
root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
names = {
    'rfc_discipline::tagged_watch_and_active_slew_across_panic',
    'rfc_discipline::tagged_panic_both_recovery_limits_are_inclusive',
    'rfc_discipline::tagged_panic_recovery_across_holdover_and_ignored_observations',
    'rfc_discipline::tagged_panic_requires_two_clean_corrections_in_one_generation',
    'rfc_discipline::rfc5905_a5_5_6_panic_cannot_refresh_the_watch_timer_or_replay_a_correction',
    'rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs',
    'rfc_discipline::rfc5905_a5_5_6_first_large_correction_is_the_only_step_even_past_panic',
    'epoch_change_aborts_the_servo_at_every_busy_cycle',
    'upstream_generations_reject_delayed_majorities_and_recover_with_a_silent_peer',
    'rfc8633_s3_2_one_unavailable_source_still_leaves_three_agreeing_clocks',
    'rfc8633_s3_2_two_time_scales_without_a_majority_raise_the_alarm',
    'four_peers_fail_over_across_era_then_recover_from_total_loss',
    'rfc5905_s7_3_reference_time_must_not_advance_without_a_new_correction',
}
if sys.argv[2] == 'step':
    names.update({
        'step::d1_holdover_uses_full_fraction_across_era',
        'step::d1_holdover_renewal_on_expiry_requires_a_fresh_correction',
        'step::d1_reject_weak_confirmation',
        'step::d1_new_replies_with_unchanged_minimum',
        'step::d1_long_rewind_and_panic_during_requalification',
        'step::d1_distinct_quorums_and_revalidation',
        'staggered_sources',
    })
if sys.argv[2] == 'evidence':
    names = {
        'd1_latest_reply_must_corroborate_retained_minimum',
        'd1_all_survivors_must_corroborate_across_era',
    }
cases = [x for x in replay.inventory(root / 'tests.jsonl') if x[1] in names]
assert len(cases) == len(names)
for case in sorted(cases, reverse=True):
    row = replay.run_case(case, root / 'cosim', 'fst2tb', 600, False)
    print(*row[:4])
    assert row[2] == 'PASS' and row[3] > 0
PY
