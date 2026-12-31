#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Conditional service from commit to drain of that prefix, no later arrivals needed."""
from math import ceil

TX_NS = 40
SYS_NS = 10
WORDS = 1024
FRAMES = ceil(WORDS/16)  # first frame may already be partly read
PUBLISH_NS = 6*TX_NS + 3*SYS_NS
# Count separate service intervals, even when confirmation and MII overlap.
FEEDBACK = 18 + ceil(4*SYS_NS/TX_NS) + 1
AFTER = 88
FRAME = 18 + 24 + 1  # includes up to two fetch ticks and first arrival at zero debt
TICKS = AFTER + WORDS*8 + FRAMES*FRAME + (FRAMES+1)*FEEDBACK
BOUND_NS = PUBLISH_NS + TICKS*TX_NS

if __name__ == '__main__':
    print('words,frames,publication_ns,residual_tx,extra_per_frame_tx,feedback_tx,service_tx,total_ns')
    print(WORDS, FRAMES, PUBLISH_NS, AFTER, FRAME, FEEDBACK, TICKS, BOUND_NS, sep=',')
