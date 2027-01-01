#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Generate the companion profiles after starting synthesis of the mixed one.
set -euo pipefail
umask 077
gen=$(realpath "${1:?expected candidate top_gen}")
work=$(realpath "${2:?expected existing work directory}")
keys=$(realpath "${3:?expected private test keys}")
native=(--with-client --native32)
split=("${native[@]}" --split-clocks --fr-upstream)
"$gen" "$work/server"
"$gen" "$work/native" "${native[@]}"
"$gen" "$work/plain" "${split[@]}"
"$gen" "$work/full" "${split[@]}" --cmac-server-keys="$keys" --full-metadata
