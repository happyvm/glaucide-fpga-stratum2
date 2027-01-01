#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Complement the three unit-level batches in offline-20261231.
set -euo pipefail
export FORMAL_GENERATOR FORMAL_WORK_DIR
FORMAL_GENERATOR=$(realpath "${1:?expected formal_gen}")
FORMAL_WORK_DIR=$(realpath -m "${2:?expected fresh output directory}")
mkdir "$FORMAL_WORK_DIR"
cd "$(dirname "$0")/../../../../.."
crc=docs/reports/crc-word32-20261230
"$FORMAL_GENERATOR" crc_word32 | cmp - "$crc/crc_word32.v"
python3 "$crc/prove.py" > "$FORMAL_WORK_DIR/crc_word32.log"
{
    awk -F, '$2 == "pdr" && $1 != "pack32" {print $1, $2, $3}' docs/reports/word-formal-migration/proofs.csv
    printf '%s\n' 'arp prove 20' 'nbr_cache prove 6' 'ipv4_hdr_equiv pdr 4' \
        'entropy prove 3' 'formal_smoke prove 4' 'cfg prove 4' 'phy_init prove 8' \
        'udp_rx32 prove 4' 'csum32 prove 4' 'mii_rx pdr 40' 'mii_tx pdr 40' 'crc_equiv prove 4'
} > "$FORMAL_WORK_DIR/tasks"
for name in csum32 udp_rx32; do
    FORMAL_WORK_DIR="$FORMAL_WORK_DIR/cover" bash tools/formal/prove.sh "$name" cover 24 > "$FORMAL_WORK_DIR/$name-cover.log" 2>&1
done
xargs -n3 -P2 bash -c '
    set -eu
    log="$FORMAL_WORK_DIR/$1.log"
    if timeout -k 10 600 bash tools/formal/prove.sh "$@" > "$log" 2>&1 &&
        grep -q "DONE (PASS, rc=0)" "$log"; then
        echo "PASS $*"
    else
        echo "CHECK $*"
        exit 1
    fi
' _ < "$FORMAL_WORK_DIR/tasks"
