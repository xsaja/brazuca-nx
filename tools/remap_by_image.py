#!/usr/bin/env python3
"""wc14-nx (2026-12-22, title update 1): pairs code addresses of two builds of one executable from their images alone.

tools/map_functions.py pairs what the generator made a function of; the entries of app/overrides.toml (functions found
by the pointer and gap tools) are in neither tree's lists. Here an address is paired by its instructions: the words from
it to the function's end with everything a relink moves blanked (branch targets, the halves of an address, data
offsets; r1's offsets kept), looked for between the pairs of the neighbours tools/map_functions.py is sure of, then in
the whole of .text. Accepted ('exact') only when one place matches whole; the rest is reported, never guessed.

  python tools/remap_by_image.py --old base.bin --new tu1.bin --maps <dir> --addrs file [--out manual.json]
"""
import argparse
import bisect
import json
import re

import numpy as np

BASE = 0x82000000


def load(path):
    return np.frombuffer(open(path, 'rb').read(), dtype='>u4').astype(np.uint32)


def blank(w):
    """The words with what a relink moves taken out."""
    op = w >> 26
    out = w.copy()
    out[op == 18] &= 0xFC000003
    ra = (w >> 16) & 31
    imm = w & 0xFFFF
    hi = (op == 15) & (ra == 0) & (imm >= 0x8200) & (imm < 0x8400)
    out[hi] &= 0xFFFF0000
    d = ((op == 14) | (op == 24) | ((op >= 32) & (op <= 55))) & (ra != 1) & ~((op == 14) & (ra == 0))
    out[d] &= 0xFFFF0000
    ds = ((op == 58) | (op == 62)) & (ra != 1)
    out[ds] &= 0xFFFF0003
    return out


def terminator(x):
    return x in (0x4E800020, 0x4E800420) or (x >> 26 == 18 and not x & 1)


class Aligner:
    def __init__(self, old, new, fmap):
        self.old, self.new = load(old), load(new)
        self.bo, self.bn = blank(self.old), blank(self.new)
        sure = sorted((int(a, 16), int(v[0], 16)) for a, v in fmap.items() if v[1] in ('same', 'shape'))
        self.fmap = fmap
        self.k, self.v = [a for a, _ in sure], [b for _, b in sure]
        self.starts = sorted(int(a, 16) for a in fmap)
        self.text = (min(self.v), max(self.v) + 0x4000)

    def body(self, a, extra=(), cap=400):
        """The words of the code at a: to the next known start, or its last terminator before one."""
        i = bisect.bisect_right(self.starts, a)
        end = self.starts[i] if i < len(self.starts) else a + 4 * cap
        for e in extra:
            if a < e < end:
                end = e
        o, n = (a - BASE) // 4, min(cap, (end - a) // 4)
        w = self.old[o:o + n]
        far = 0         # the furthest forward branch inside: the code goes on at least to there
        for j, x in enumerate(int(q) for q in w):
            if x >> 26 == 16:
                bd = (x & 0xFFFC) - (0x10000 if x & 0x8000 else 0)
                far = max(far, j + bd // 4)
            if x >> 26 == 18 and not x & 1:
                li = (x & 0x3FFFFFC) - (0x4000000 if x & 0x2000000 else 0)
                if 0 < li < 4 * (n - j):
                    far = max(far, j + li // 4)
            if terminator(x) and j >= far:
                return j + 1
        return max(n, 1)

    def find(self, a, n, lo, hi):
        o = (a - BASE) // 4
        pat = self.bo[o:o + n]
        i0, i1 = (lo - BASE) // 4, (hi - BASE) // 4
        c = np.nonzero(self.bn[i0:i1] == pat[0])[0] + i0
        for j in range(1, n):
            if not len(c):
                break
            c = c[c + j < len(self.bn)]
            c = c[self.bn[c + j] == pat[j]]
        return [BASE + int(x) * 4 for x in c]

    def branch_ok(self, a, b, n):
        """The branch targets of the pair, as far as the map knows them: (agree, differ)."""
        yes = no = 0
        for j in range(n):
            x, y = int(self.old[(a - BASE) // 4 + j]), int(self.new[(b - BASE) // 4 + j])
            if x >> 26 != 18 or x & 2:
                continue
            f = lambda q: (q & 0x3FFFFFC) - (0x4000000 if q & 0x2000000 else 0)
            t, u = '%08X' % (a + 4 * j + f(x)), '%08X' % (b + 4 * j + f(y))
            if t in self.fmap and self.fmap[t][1] in ('same', 'shape'):
                if self.fmap[t][0] == u:
                    yes += 1
                else:
                    no += 1
        return yes, no

    def map(self, a, extra=()):
        if not self.k[0] <= a < self.k[-1] + 0x4000:
            return None, 'data', 'outside the code'
        n = self.body(a, extra)
        i = bisect.bisect_right(self.k, a)
        lo = self.v[i - 1] if i else self.text[0]
        hi = self.v[i] if i < len(self.v) else self.text[1]
        near = self.k[i - 1] if i else a
        for where, l, h in (('between', lo, hi + 4), ('text', *self.text)):
            if h <= l:
                continue
            c = self.find(a, n, l, h)
            if len(c) > 1:      # the branch targets tell equal bodies apart
                s = [(self.branch_ok(a, x, n), x) for x in c[:4000]]
                good = [x for (y, z), x in s if y and not z]
                if len(good) == 1:
                    c = good
                elif where == 'between':
                    d = lo + (a - near)     # equal bodies in a row: the same distance from the neighbour
                    e = [x for x in c if x == d]
                    if e and h - 4 - l == self.k[i] - near:
                        c = e
            if len(c) == 1:
                y, z = self.branch_ok(a, c[0], n)
                if not z:
                    return c[0], 'exact', '%d words, %s, %d calls agree' % (n, where, y)
                return None, 'calls', '%08X: %d calls agree, %d differ' % (c[0], y, z)
            if len(c) > 1:
                return None, 'many', '%d places (%d words)' % (len(c), n)
        return None, 'none', '%d words, between %08X and %08X' % (n, lo, hi)


    def anchor(self, exact):
        """The pairs the distances are taken from: the map's sure ones that the images agree with, and the exact ones."""
        pairs = dict(exact)
        for a, b in zip(self.k, self.v):
            n = min(self.body(a), 24)
            i, j = (a - BASE) // 4, (b - BASE) // 4
            if n >= 6 and np.array_equal(self.bo[i:i + n], self.bn[j:j + n]):
                pairs.setdefault(a, b)
        self.ak = sorted(pairs)
        self.av = [pairs[a] for a in self.ak]

    def by_distance(self, a, extra=()):
        """For bodies too short or repeated: the anchors before and after moved by the same distance, and the words at
        that distance are the same (address halves blanked)."""
        n = self.body(a, extra)
        i, j = bisect.bisect_left(self.ak, a), bisect.bisect_right(self.ak, a)
        if not i or j >= len(self.ak):
            return None, ''
        d1, d2 = self.av[i - 1] - self.ak[i - 1], self.av[j] - self.ak[j]
        if d1 != d2:
            return None, ''
        o, m = (a - BASE) // 4, (a + d1 - BASE) // 4
        if not np.array_equal(self.bo[o:o + n], self.bn[m:m + n]):
            return None, ''
        return a + d1, 'moved %+d as both neighbours' % d1


    def by_context(self, a, extra=(), reach=48):
        """For a body with twins: the place whose surroundings (reach words each side) agree best, the offsets counted
        (two thunks of a row differ only in their slot); accepted when it is clearly the best."""
        n = self.body(a, extra)
        i = bisect.bisect_right(self.k, a)
        lo = self.v[max(0, i - 40)] - 0x4000
        hi = self.v[min(len(self.v) - 1, i + 40)] + 0x4000
        o = (a - BASE) // 4
        best = []
        for c in self.find(a, n, max(lo, BASE), hi):
            m = (c - BASE) // 4
            x, y = self.old[o - reach:o + n + reach], self.new[m - reach:m + n + reach]
            bx, by = self.bo[o - reach:o + n + reach], self.bn[m - reach:m + n + reach]
            own = int((self.old[o:o + n] == self.new[m:m + n]).sum())
            best.append((int((x == y).sum()) + int((bx == by).sum()), own, c))
        best.sort(reverse=True)
        if not best:
            return None, ''
        total = 2 * (n + 2 * reach)
        second = best[1][0] if len(best) > 1 else 0
        if best[0][0] >= 0.75 * total and best[0][0] - second >= 0.15 * total:
            return best[0][2], 'surroundings %d of %d, the next %d' % (best[0][0], total, second)
        return None, ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--old', required=True)
    ap.add_argument('--new', required=True)
    ap.add_argument('--maps', required=True)
    ap.add_argument('--addrs', required=True)
    ap.add_argument('--out')
    a = ap.parse_args()
    al = Aligner(a.old, a.new, json.load(open(a.maps + '/func_map.json')))
    addrs = sorted({int(x, 16) for x in re.findall(r'\b8[23][0-9A-Fa-f]{6}\b', open(a.addrs).read().replace('0x', ' '))})
    first = {x: al.map(x, addrs) for x in addrs}
    al.anchor({x: r[0] for x, r in first.items() if r[0]})
    got, count = {}, {}
    for x in addrs:
        b, how, note = first[x]
        if not b:
            c, why = al.by_distance(x, addrs) if how != 'data' else (None, '')
            if c:
                b, how, note = c, 'distance', why + '; ' + note
            elif how == 'many':
                c, why = al.by_context(x, addrs)
                if c:
                    b, how, note = c, 'context', why + '; ' + note
        count[how] = count.get(how, 0) + 1
        known = al.fmap.get('%08X' % x)
        if b:
            got['%08X' % x] = '%08X' % b
        if not b or (known and known[0] != '%08X' % b):
            print('%08X -> %s  %s: %s%s' % (x, '%08X' % b if b else '-', how, note,
                                           '  (map: %s %s)' % tuple(known[:2]) if known else ''))
    print(count)
    if a.out:
        json.dump({'funcs': got, 'addrs': {}}, open(a.out, 'w'), indent=0)


if __name__ == '__main__':
    main()
