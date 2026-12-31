#!/usr/bin/env python3
"""Extract named F02 test outcomes, then cross-check the optional campaign evidence."""
import argparse
import ast
import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CASES = """
falseticker selection falseticker_ignored
falseticker selection four_sources_isolate_a_transient_1739_ms_error_in_any_arrival_order
falseticker selection rfc_selection::rfc5905_s11_2_1_three_peer_intersections_match_subset_enumeration
falseticker selection rfc_selection::rfc5905_s11_2_1_four_peer_majorities_match_subset_enumeration
falseticker selection rfc_selection::rfc5905_s11_2_1_asymmetric_intervals_match_subset_enumeration
correlation client_sync rfc8633_s3_2_two_time_scales_without_a_majority_raise_the_alarm
correlation client_sync rfc8633_s3_7_1_two_sources_with_gradual_smear_lose_consensus_then_recover
correlation client_sync retained_best_rejects_unstable_majorities_in_either_arrival_order
correlation selection rfc5905_s11_2_1_secondary_of_the_current_peer_cannot_bias_the_combination
refid client_sync rfc5905_s11_2_1_self_referencing_secondary_never_becomes_system_peer
refid client_sync rfc5905_s11_2_1_local_reference_cannot_supply_a_startup_majority
refid client_sync rfc5905_s11_2_1_loop_on_the_system_peer_fails_over_and_recovers
refid client_sync rfc5905_s7_3_loop_detection_uses_the_deployed_board_addresses
refid client_sync rfc9748_s4_1_private_primary_refid_and_secondary_address_can_share_bytes
refid clock_filter rfc5905_s11_2_1_circular_sample_cannot_survive_a_refid_change
refid clock_filter rfc5905_s7_3_address_comparison_preserves_all_refid_bits_and_primary_codes
refid selection rfc5905_s11_2_1_refid_of_a_primary_is_a_clock_code
refid selection rfc5905_s11_2_1_dependency_is_rechecked_when_the_system_peer_changes
majority selection startup_majority
majority selection each_clock_step_requires_a_fresh_majority_even_under_output_stalls
majority selection generation_selection_ignores_regressions_and_recovers_from_exhaustion_on_reset
majority selection rfc5905_s11_2_1_two_disjoint_pairs_cannot_retain_an_old_majority
majority selection one_poll_round_can_temporarily_lose_a_majority_before_recovering
majority selection rfc_selection::rfc5905_a5_5_1_loss_of_consensus_clears_the_previous_system_peer
majority client_sync upstream_generations_reject_delayed_majorities_and_recover_with_a_silent_peer
majority client_sync four_peers_fail_over_across_era_then_recover_from_total_loss
majority sync_state selection_grace_expires_without_a_new_majority_and_cannot_be_renewed
majority sync_state transient_loss_of_selection_between_peer_updates_preserves_sync
majority sync_state discipline_loss_or_epoch_change_bypasses_selection_grace
majority sync_state upstream_generations_reject_first_late_selection_and_stale_withdrawal
switch selection selection_fails_over_then_recovers_with_one_source
switch selection selected_metadata_stays_with_the_winning_peer_under_backpressure
switch selection rfc5905_s11_2_1_age_alone_can_disqualify_the_incumbent_across_an_era
switch selection rfc_selection::rfc5905_a5_5_1_stratum_change_overrides_clock_hop_protection
switch client_sync rfc5905_a5_5_3_root_distance_failover_follows_the_only_usable_source
switch client_sync rfc5905_s7_3_both_transports_follow_the_selected_ipv4_or_ipv6_refid
ties selection peer_switches_one_unit_past_hysteresis_threshold
ties selection rfc5905_s11_2_2_cluster_stops_strictly_below_minimum_peer_jitter
ties selection rfc_selection::rfc5905_s11_2_2_equal_cluster_scores_drop_the_lowest_slot_even_when_it_arrives_last
ties clock_filter delay_tie_takes_the_newest
""".strip()


def results(path):
    suite = None
    outcomes = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        start = re.match(r"\s*Running tests/(\w+)\.rs ", line)
        if start:
            suite = start[1]
        if line.startswith("test result:"):
            suite = None
        item = re.fullmatch(r"test ([\w:]+) \.\.\. (.*)", line)
        if suite and item:
            key = suite, item[1]
            if key in outcomes:
                raise ValueError(f"duplicate result {key}")
            outcomes[key] = number, item[2]
    return outcomes


def campaign(work):
    archived = HERE.parent / "roadmap-20261230"
    for name in ("selection.csv", "grace.csv"):
        if (work / name).read_bytes() != (archived / name).read_bytes():
            raise ValueError(f"changed phase trace {name}")
    if "PASS selection: 473 scenarios, 1994 events" not in (work / "vectors.log").read_text().splitlines():
        raise ValueError("missing selection vector replay")
    traces = {}
    for line in (work / "co.log").read_text().splitlines():
        if line.startswith("("):
            suite, case, status, count, replay = ast.literal_eval(line)
            if status != "PASS" or replay != "PASS":
                raise ValueError(line)
            traces[suite, case] = count
    path = HERE.parent / "upstream-step-20261230/cosim.csv"
    with path.open() as stream:
        expected = {(r["suite"], r["test"]): int(r["traces"])
                    for r in csv.DictReader(stream) if r["result"] == "PASS"}
    if traces != expected:
        raise ValueError("inconsistent co-simulation results")
    return traces


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--campaign", type=Path, help="directory with the original trace logs")
    options = parser.parse_args()
    outcomes = results(options.log)
    traces = campaign(options.campaign) if options.campaign else {}
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["topic", "suite", "test", "source", "source_line", "result", "log_line", "cosim"])
    for spec in CASES.splitlines():
        topic, suite, case = spec.split()
        line, status = outcomes[suite, case]
        if status != "ok":
            raise ValueError(f"{suite} {case} {status}")
        source = "support/ntp_rfc_selection" if "::" in case else suite
        path = Path(f"rtl/tests/{source}.rs")
        name = case.split("::")[-1]
        definitions = [i for i, text in enumerate((ROOT / path).read_text().splitlines(), 1)
                       if text.startswith(f"fn {name}(")]
        at, = definitions
        output.writerow([topic, suite, case, path, at, status, line, traces.get((suite, case), "")])


if __name__ == "__main__":
    main()
