#!/usr/bin/env python3
"""wc14-nx (2026-12-22, title update 1): pairs addresses of two builds by who refers to them, from the images alone.

- A pointer in data (a vtable, a callback table): the words around it that point to functions with a sure pair must
  point to those pairs in the new image; the new word at the same place is the new address.
- An address made in code (lis with addi / ori / a load or store): the same instruction of the paired function (equal
  words, address halves blanked) makes the new address.
- A branch: the same instruction's target.
Votes per old address; a check independent of tools/remap_by_image.py, which reads the code at the address itself.

  python tools/remap_by_refs.py --old base.bin --new tu1.bin --maps <dir> [--manual m.json] --addrs file [--out votes.json]
"""
import argparse
import collections
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from remap_by_image import BASE, Aligner  # noqa: E402


def sx(v):
    return v - 0x10000 if v & 0x8000 else v


def made(words, base):
    """(instruction index, address) of every address a run of code makes or branches to."""
    hi = {}
    for j, x in enumerate(words):
        op, rd, ra, im = x >> 26, (x >> 21) & 31, (x >> 16) & 31, x & 0xFFFF
        if op == 15 and ra == 0:
            hi[rd] = im << 16
            continue
        if op == 18:
            li = (x & 0x3FFFFFC) - (0x4000000 if x & 0x2000000 else 0)
            yield j, base + 4 * j + li, 'branch'
            if x & 1:       # a call: the volatile registers are gone
                for r in (0, *range(3, 13)):
                    hi.pop(r, None)
            continue
        if ra in hi and (op == 14 or 32 <= op <= 55):
            yield j, (hi[ra] + sx(im)) & 0xFFFFFFFF, 'made'
        elif op in (58, 62) and ra in hi:
            yield j, (hi[ra] + sx(im & 0xFFFC)) & 0xFFFFFFFF, 'made'
        elif op == 24 and rd in hi:     # ori rA,rS,im: rS is the rd field
            yield j, hi[rd] | im, 'made'
        if op == 24:
            hi.pop(ra, None)
        elif op in (14, 32, 33, 34, 35, 40, 41, 42, 43, 58) or op == 31:
            hi.pop(rd, None)


class Refs:
    def __init__(self, al, manual=None):
        self.al = al
        self.pair = {int(a, 16): int(v[0], 16) for a, v in al.fmap.items() if v[1] in ('same', 'shape')}
        self.pair.update(manual or {})
        self.votes = collections.defaultdict(collections.Counter)

    def data(self, want, text):
        """Pointers in data, by the pairs of their neighbours."""
        al = self.al
        old, new = al.old, al.new
        lo, hi = text
        where = {}
        isptr = (new >= lo) & (new < hi) & ((new & 3) == 0)
        for i in np.nonzero(isptr)[0]:
            where.setdefault(int(new[i]), []).append(int(i))
        for i in np.nonzero(np.isin(old, np.array(sorted(want), dtype=np.uint32)))[0]:
            i = int(i)
            if al.text_old[0] <= BASE + 4 * i < al.text_old[1]:
                continue
            c = collections.Counter()
            for d in [x for x in range(-12, 13) if x]:
                p = self.pair.get(int(old[i + d]))
                if p is None:
                    continue
                for q in where.get(p, ())[:3000]:
                    c[q - d] += 1
            if c:
                top = c.most_common(2)
                if len(top) == 1 or top[0][1] > top[1][1]:
                    self.votes[int(old[i])][(int(new[top[0][0]]), 'pointer')] += 1

    def code(self, want):
        al = self.al
        starts = sorted(self.pair)
        for k, a in enumerate(starts):
            end = min(starts[k + 1] if k + 1 < len(starts) else a + 4, a + 0x4000)
            n = (end - a) // 4
            o, m = (a - BASE) // 4, (self.pair[a] - BASE) // 4
            same = al.bo[o:o + n] == al.bn[m:m + n]
            stop = int(np.argmin(same)) if not same.all() else n
            if stop < 2:
                continue
            old = list(made(al.old[o:o + stop].tolist(), a))
            if not any(x[1] in want for x in old):
                continue
            new = list(made(al.new[m:m + stop].tolist(), self.pair[a]))
            if len(old) != len(new):
                continue
            for (j, x, t), (j2, y, t2) in zip(old, new):
                if j == j2 and x in want:
                    self.votes[x][(y, t)] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--old', required=True)
    ap.add_argument('--new', required=True)
    ap.add_argument('--maps', required=True)
    ap.add_argument('--manual')
    ap.add_argument('--addrs', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    al = Aligner(a.old, a.new, json.load(open(a.maps + '/func_map.json')))
    al.text_old = (al.k[0], al.k[-1] + 0x4000)
    want = {int(x, 16) for x in re.findall(r'\b8[23][0-9A-Fa-f]{6}\b', open(a.addrs).read().replace('0x', ' '))}
    pair = {}
    if a.manual:
        pair = {int(o, 16): int(n, 16) for o, n in json.load(open(a.manual))['funcs'].items()}
    r = Refs(al, pair)
    r.data(want, al.text)
    r.code(want)
    out, tally = {}, collections.Counter()
    for x in sorted(want):
        by = collections.Counter()
        kinds = collections.defaultdict(set)
        for (y, t), n in r.votes.get(x, {}).items():
            by[y] += n
            kinds[y].add(t)
        top = by.most_common(2)
        if not top:
            tally['no reference'] += 1
            if x not in pair:
                print('%08X no reference, no pair' % x)
            continue
        y, n = top[0]
        clear = len(top) == 1 or n >= 3 * top[1][1]
        out['%08X' % x] = ['%08X' % y, n, sum(by.values()), sorted(kinds[y])] if clear else None
        known = pair.get(x)
        if known is None:
            tally['found' if clear else 'unclear'] += 1
            print('%08X -> %08X %s, %d of %d votes (%s)' % (x, y, 'found' if clear else 'UNCLEAR', n, sum(by.values()),
                                                          ' '.join(sorted(kinds[y]))))
        elif known == y:
            tally['agrees'] += 1
        else:
            tally['DIFFERS'] += 1
            print('%08X DIFFERS: pair %08X, references %08X (%d of %d, %s)' % (x, known, y, n, sum(by.values()),
                                                                               ' '.join(sorted(kinds[y]))))
    print(dict(tally))
    if a.out:
        json.dump(out, open(a.out, 'w'), indent=0)


if __name__ == '__main__':
    main()
