#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
work=$(mktemp -d "${TMPDIR:-$root/out}/dad-metadata.XXXXXXXX")
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
printf 'DAD metadata %s\n' "$work" >&2
test "$#" -eq 2
for profile in compact sfd; do
    python3 "$root/tools/formal/arty_metadata.py" --require-dad "$1"
    python3 "$root/docs/reports/store-20261231/channels.py" "$1" "$work/$profile" \
        | diff -u "$here/channels.txt" -
    shift
done
