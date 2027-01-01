#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Draw actual routed SLICE occupancy for the unchanged two-entry design."""
import csv
from itertools import groupby
from pathlib import Path
import re
import sys


def coords(site):
    return tuple(map(int, re.fullmatch(r'SLICE_X(\d+)Y(\d+)', site).groups()))


def paint(points, color):
    # One horizontal stroke per contiguous run, in site coordinates.
    parts = []
    for y, row in groupby(sorted((y, x) for x, y in points), lambda p: p[0]):
        for _, seq in groupby(enumerate(row), lambda t: t[1][1]-t[0]):
            xs = [x for i, (_, x) in seq]
            parts.append(f'M{xs[0]} {199-y}h{len(xs)}')
    return f'<path stroke="{color}" d="{"".join(parts)}"/>'


def draw(grid, original, work, stats):
    with grid.open() as stream:
        sites = {coords(name) for name, kind, flag in csv.reader(stream, delimiter='\t') if flag == '0'}
    with stats.open() as stream:
        counts = {int(r['rows']): int(r['occupied']) for r in csv.DictReader(stream)
                  if r['design'] == 'reference'}
    print('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="544" viewBox="0 0 900 544" '
          'font-family="DejaVu Sans,sans-serif" fill="#192d43" text-anchor="middle">')
    print('<title>Occupation des sites SLICE, files TX à deux entrées</title>')
    print('<rect width="900" height="544" fill="white"/>')
    for i, rows in enumerate((0, 25, 39)):
        label = f'floor{rows}' if rows else 'net_auto'
        run = work/label/'reference' if rows else original
        with (run/'sites.tsv').open() as stream:
            used = {coords(r['site']) for r in csv.DictReader(stream, delimiter='\t')}
        blocked = {(x,y) for x,y in sites if y < rows}
        if (len(sites) != 15850 or len(used) != counts[rows] or len(blocked) != 82*rows
                or not used <= sites-blocked):
            raise ValueError(label)
        print(f'<g transform="translate({150+300*i},0)">')
        print(f'<text y="28" font-size="20" font-weight="bold">{label}</text>')
        value = f'{len(used):,}'.replace(',', ' ')
        print(f'<text y="53" font-size="17">{value} sites occupés</text>')
        print('<g transform="translate(-135 72) scale(3 2)" shape-rendering="crispEdges">')
        print(paint(sites-blocked, '#dae3eb'), paint(used, '#136568'))
        if blocked:
            print(paint(blocked, '#f3b354'))
        print('</g></g>')
    for x, color, label in [(145,'#136568','Occupé'),(425,'#dae3eb','Libre'),(710,'#f3b354','Réservé')]:
        print(f'<rect x="{x-67}" y="502" width="18" height="18" fill="{color}"/>')
        print(f'<text x="{x}" y="517" font-size="17">{label}</text>')
    print('</svg>')


if __name__ == '__main__':
    draw(*map(Path, sys.argv[1:]))
