#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Budget conditionnel du dernier mot serveur au SFD sur Arty split 32 bits."""
from argparse import ArgumentParser
from fractions import Fraction


def budget(*, rounds, source_cycles, network_cycles, frame_cycles, tx_ns):
    """Toutes les durées sont en ns. Aucun coefficient issu des mesures."""
    net = 20
    # Avant l'arbitre IP. Six mots au plus restent en rp, y et uy.
    prefix = 64 * net
    # Trames antérieures déjà totalement ou partiellement en magasin.
    store_words = 1024
    store_frames = 64
    pending_ack = 1
    # Après lecture du magasin, deux mots + un mot + deux octets + un octet.
    post_words = (2 * 4 + 4 + 2 + 1 + 3) // 4
    # ef, word_tx_cross et fast_words, plus les restes de pt, bt et FcsAppend.
    cross_words = 2 + 16 + 2
    tail_units = 2 + 2 + 1
    carry_words = cross_words + tail_units * 16
    carry_frames = cross_words + tail_units
    # EthPrepend, grant courant, autre famille, ARP, IP étudié.
    max_frame_words = (1518 + 3) // 4
    grants_words = 4 * max_frame_words + 16
    grants_frames = 5
    stock = store_words + post_words
    total_words = stock + carry_words + grants_words
    total_frames = store_frames + pending_ack + carry_frames + grants_frames
    # Charge cumulée, même pour les unités déjà comptées en amont et en aval.
    serial = (8 * total_words + frame_cycles * total_frames) * tx_ns
    net_work = (128 + network_cycles * (post_words + carry_words + grants_words)) * net
    outside = 4 * source_cycles * net
    step = serial + net_work + outside
    return dict(
        prefix_ns=prefix,
        bytes_per_round=4 * total_words,
        frames_per_round=total_frames,
        serial_ns=serial,
        network_ns=net_work,
        source_ns=outside,
        round_ns=step,
        total_ns=prefix + rounds * step,
        committed_ns=(8 * stock + frame_cycles * (store_frames + pending_ack)) * tx_ns,
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--source-cycles", type=int, default=8192)
    parser.add_argument("--network-cycles", type=int, default=16)
    parser.add_argument("--frame-cycles", type=int, default=128)
    parser.add_argument("--tx-ns", type=int, default=40)
    parser.add_argument("--guard-divisor", type=int, default=64)
    parser.add_argument("--clock-fast-ppm", type=int, default=501)
    parser.add_argument("--notice-ns", type=int, default=0)
    args = vars(parser.parse_args())
    divisor = args.pop("guard_divisor")
    ppm = args.pop("clock_fast_ppm")
    notice = args.pop("notice_ns")
    if min(*args.values(), divisor) <= 0 or min(ppm, notice) < 0:
        parser.error("Les durées et diviseurs doivent être positifs.")
    result = budget(**args)
    for name, value in result.items():
        print(f"{name}={value}")
    # L'horloge NTP la plus rapide minimise le temps physique restant.
    guard = int(Fraction(10**9 * 10**6, divisor * (10**6 + ppm)))
    print(f"physical_guard_ns={guard}")
    print(f"notice_ns={notice}")
    print(f"slack_ns={guard - notice - result['total_ns']}")


if __name__ == "__main__":
    main()
