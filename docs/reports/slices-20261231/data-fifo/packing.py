#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Disjoint site counts for the two UDP transmitters and the TX path."""
import csv
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from occupancy import summarize


def measure(route, units):
    sites = route/'sites.tsv'
    reports = route/'route/reports'
    summarize(sites,reports/'utilization.rpt',True)
    own, other, lut, ff = (set() for _ in range(4))
    with sites.open() as stream:
        for row in csv.DictReader(stream,delimiter='\t'):
            site = row['site']
            (own if row['owner'] in units else other).add(site)
            if row['bel'].endswith('LUT'):
                lut.add(site)
            if row['bel'].endswith('FF'):
                ff.add(site)
    stats = {}
    for line in (reports/'utilization_hier.rpt').read_text().splitlines():
        fields = [x.strip() for x in line.split('|')]
        if len(fields)>9 and fields[1] in units:
            if fields[1] in stats:
                raise ValueError(fields[1])
            stats[fields[1]] = tuple(int(fields[k]) for k in (3,5,7,8,9))
    if set(stats)!=units or not own:
        raise ValueError(stats)
    return [len(own|other),len(lut&ff),len(lut-ff),len(ff-lut),len((own|other)-lut-ff),
            len(own-other),len(own&other),len(other-own),*map(sum,zip(*stats.values()))]


if __name__ == '__main__':
    base, work = map(Path,sys.argv[1:])
    out = csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(('variant,group,slices,lut_ff,lut_only,ff_only,other,exclusive,shared,outside,'
                  'group_lut,group_lutram,group_ff,group_ramb36,group_ramb18').split(','))
    for variant in ('base','completion','payload'):
        route = base if variant=='base' else work/variant/'region'
        for name, units in [('tx',{'tx_path'}),('udp',{'udp4_tx','udp6_tx'})]:
            out.writerow([variant,name,*measure(route,units)])
