#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make sure the length checker detects corruptions of known-good traces."""
from copy import deepcopy
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import length


def main(work):
    for v in (4, 6):
        traces = {}
        for plan in length.batches(length.cases(v)):
            events, _ = length.read_log(length.path_for(work, plan), plan)
            for i, case in enumerate(plan, 1):
                length.inspect(case, events[i])
                traces[case.name] = (case, events[i])
        for name, channel, bit in [
            ('ip_tail_over_mtu', 'fcf', 0),          # missed Ethernet cut
            ('ip_body_2104', f'u{v}m', 208+11),      # lost high length bit
            ('ip_tail_to_mtu', f'u{v}p', 1),         # incorrect last
            ('payload_47', f'n{v}p', 2),             # incorrect final keep
            ('cmac_mtu_+0', f'n{v}m', 128),          # wrong payload length
            ('cut_1', f'n{v}p', 0),                  # lost error after truncation
            ('echo_8', f'i{v}p', 37),                # corrupted echo byte
            ('probe_tail', 'decision', 0),           # lost response on recovery
            ('udp_field_55', f'n{v}p', None),        # should never forward payload
        ]:
            case, original = traces[name]
            altered = deepcopy(original)
            if bit is None:
                assert not altered[channel]
                altered[channel].append(0x3e)
            else:
                altered[channel][-1] ^= 1 << bit
            try:
                length.inspect(case, altered)
            except AssertionError:
                print(v, name, channel, 'rejected')
            else:
                raise AssertionError((v, name, channel, bit))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]))
