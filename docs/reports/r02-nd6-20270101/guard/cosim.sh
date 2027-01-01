#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../../.."
work=$(realpath "$1")
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test ntp_client --test control32 --test nd_client --test security_client --test tx_words32 >"$work/tests.jsonl"
python3 -u - "$work" <<'PY'
from tools.cosim import replay
import csv
import sys
from pathlib import Path
root=Path(sys.argv[1])
replay.CACHE_DIR=root/'cache'
selected={
    'na_before_sfd_keeps_the_next_resolution_behind_the_old_confirmation',
    'nd_confirmation_follows_only_the_matching_sfd',
    'nd_failure_skips_denied_aliases_but_reaches_the_other_server_on_that_gateway',
    'lookup_miss_resolve_hit',
    'na_during_resolution_sets_stale_and_router_once',
    'na_without_matching_resolution_is_not_learned',
    'nd_failure_after_a_real_poll_is_delivered_once_under_backpressure',
    'nd_failure_is_not_replayed_across_a_clock_step_or_disable',
    'nd_na_after_the_timeout_is_not_learned',
    'nd_success_after_parking_wakes_all_waiters_without_a_loss',
    'nd_success_releases_its_group_while_another_target_is_resolving',
    'neighbours_sharing_multicast_group_keep_distinct_pending_targets_and_cache_entries',
    'ns_all_solicited_node_bytes',
    'ns_literals_from_python_model',
    'ns_source_selection',
    'resolution_guard_follows_sfd_for_all_gateway_aliases',
    'resolution_guard_skips_held_aliases_without_losing_their_owner',
    'resolution_guard_shares_a_gateway_but_keeps_distinct_targets_independent',
    'rfc5905_s13_2_failed_resolution_counts_once_and_paces_next_attempt',
    'shared_rate_stops_pending_resolution_then_yields_after_last_failure',
    'tagged_startup_bounds_resolution_and_counts_the_first_real_poll',
}
tests=[x for x in replay.inventory(root/'tests.jsonl')
       if x[0]=='control32' or x[1].split('::')[-1] in selected]
assert len(tests)==7 + len(selected), tests
assert {t[1].split("::")[-1] for t in tests if t[0]!="control32"} == selected
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(('suite','test','result','benches'))
failed=[]
for case in sorted(tests):
    row=replay.run_case(case,root/'cosim','fst2tb',600,False)
    writer.writerow(row[:4])
    if row[2]!='PASS' or row[3]<1: failed.append(row)
assert not failed,failed
PY
