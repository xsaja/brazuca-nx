#!/usr/bin/env python3
"""wc14-nx (2026-12-26): carries a PGO profile over to functions whose inside changed where a piece was taken out.

GCC keeps a function's profile only while its flow graph (after the early inlining) is the one that was trained. When a copy of a
game function loses an inlined callee, because one call to a hand-written function stands in its place, the graph loses the
callee's blocks and GCC drops the counts of the whole function. Everything outside that piece still ran as often as it did, so
the counts can be moved: this tool walks the old and the new graph (the .gcno files of -ftest-coverage, both made with the
training build's own command) side by side, steps over the piece taken out (the blocks between a branch inside it and the block
where its ways meet again), and writes the .gcda with the new graph's checksum and counters.

It changes nothing unless the match is complete: every block of the new graph has one partner in the old one, with the same number
of ways out in the same order, the source lines outside the piece stand in the partners (all but one in fifty: a statement may have
moved), and what enters each block leaves it. A function that does not pass keeps its old record, which GCC then ignores with its warning (tools/pgo_profile_check.py).

py -3 tools/pgo_port.py --old OLD.gcno --new NEW.gcno --gcda TRAINED.gcda --out PORTED.gcda --gone 825AFB18 [--gone ...]
  --gone: the guest functions whose inlined bodies left the copies (their f_sub_ definitions in app/generated/hot/n_*.h).
  --often 83903B08=40000000: a function that is now called where its body was: its counts raised in proportion to that many calls,
          or GCC would take it for one that hardly ever runs (its own door saw a few calls in the training).
"""
import argparse
import bisect
import collections
import os
import re
import struct
import sys

ON_TREE, FAKE = 1, 2
sys.setrecursionlimit(100000)


class Graph:
    def __init__(self, name, sig, first):
        self.name, self.sig, self.first = name, sig, first
        self.n, self.arcs, self.lines = 0, [], {}

    def link(self):
        self.out = collections.defaultdict(list)
        self.into = collections.defaultdict(list)
        self.fake = collections.defaultdict(list)  # to the exit, for a call that may not come back
        for k, (a, b, f) in enumerate(self.arcs):
            (self.fake if f & FAKE else self.out)[a].append(k)
            self.into[b].append(k)


def read_gcno(path):
    d = open(path, 'rb').read()
    u = lambda o: struct.unpack_from('<I', d, o)[0]

    def text(o):
        n = u(o)
        return d[o + 4:o + 4 + n].split(b'\0')[0].decode('latin1'), o + 4 + n
    o = 16
    _, o = text(o)
    o += 4
    found, g = {}, None
    while o + 8 <= len(d):
        tag, n = u(o), u(o + 4)
        o += 8
        if tag == 0:
            break
        if tag == 0x01000000:
            name, e = text(o + 12)
            src, e = text(e + 4)
            g = found[name] = Graph(name, (u(o), u(o + 4), u(o + 8)), (src, u(e)))
        elif tag == 0x01410000:
            g.n = u(o)
        elif tag == 0x01430000:
            a = u(o)
            g.arcs += [(a, u(q), u(q + 4)) for q in range(o + 4, o + n, 8)]
        elif tag == 0x01450000:
            b, q, f, seen = u(o), o + 4, '', []
            while q < o + n:
                v = u(q)
                q += 4
                if v:
                    seen.append((f, v))
                else:
                    f, q = text(q)
                    if not f:
                        break
            g.lines[b] = seen
        o += n
    return found


def read_gcda(path):
    """[(tag, payload)], the header's 16 bytes and what follows the functions, all as they are."""
    d = open(path, 'rb').read()
    out, o = [], 16
    while o + 8 <= len(d):
        tag, n = struct.unpack_from('<Ii', d, o)
        if tag == 0:
            break
        size = max(n, 0)
        out.append([tag, n, d[o + 8:o + 8 + size]])
        o += 8 + size
    return d[:16], out, d[o:]


def solve(g, counters):
    """The count of every arc, from those of the arcs off the spanning tree."""
    off = [k for k, a in enumerate(g.arcs) if not a[2] & ON_TREE]
    if len(off) != len(counters):
        raise ValueError('%d counters for %d arcs' % (len(counters), len(off)))
    c = [None] * len(g.arcs)
    for k, v in zip(off, counters):
        c[k] = v
    todo = collections.deque(range(g.n))
    waiting = set(todo)
    # block 0 is the entry, block 1 the exit: what enters by the one leaves by the other.
    while todo:
        b = todo.popleft()
        waiting.discard(b)
        ins, outs = list(g.into[b]), g.out[b] + g.fake[b]
        if b in (0, 1):
            ins, outs = g.into[0] + g.into[1], g.out[0] + g.out[1] + g.fake[0] + g.fake[1]
        open_ = [k for k in ins if c[k] is None] + [k for k in outs if c[k] is None]
        if len(open_) != 1:
            continue
        k = open_[0]
        v = sum(c[x] for x in outs if c[x] is not None) - sum(c[x] for x in ins if c[x] is not None)
        c[k] = v if k in ins else -v
        for x in g.arcs[k][:2]:
            if x not in waiting:
                waiting.add(x)
                todo.append(x)
    if any(x is None for x in c):
        raise ValueError('arcs left open')
    return c


def meets(g):
    """Each block's immediate postdominator (the exit is block 1)."""
    order, seen = [], set()
    stack = [(1, iter([g.arcs[k][0] for k in g.into[1] if not g.arcs[k][2] & FAKE]))]
    seen.add(1)
    while stack:
        b, it = stack[-1]
        for a in it:
            if a not in seen:
                seen.add(a)
                stack.append((a, iter([g.arcs[k][0] for k in g.into[a]])))
                break
        else:
            order.append(b)
            stack.pop()
    rank = {b: i for i, b in enumerate(order)}
    dom = {1: 1}
    moved = True
    while moved:
        moved = False
        for b in reversed(order):
            if b == 1:
                continue
            new = None
            for k in g.out[b]:
                s = g.arcs[k][1]
                if s in dom:
                    if new is None:
                        new = s
                    else:
                        x, y = new, s
                        while x != y:
                            while rank[x] < rank[y]:
                                x = dom[x]
                            while rank[y] < rank[x]:
                                y = dom[y]
                        new = x
            if new is not None and dom.get(b) != new:
                dom[b] = new
                moved = True
    return dom


class Pieces:
    """Which lines of a copy's header belong to a piece that left, with what the piece itself held inside."""

    def __init__(self, gone):
        self.gone, self.files = gone, {}

    def of(self, path):
        if path not in self.files:
            spans = []
            if re.search(r'hot[/\\]n_[0-9A-F]{8}\.h$', path) and os.path.isfile(path):
                name, start, inside = None, 0, {}
                calls = collections.defaultdict(set)
                for i, s in enumerate(open(path, encoding='utf8', errors='replace'), 1):
                    m = re.match(r'(?:\[\[gnu::always_inline\]\] )?static inline void f_(\w+)\(.*\{', s)
                    if m:
                        name, start = m[1], i
                    elif name and s.startswith('}'):
                        inside[name] = (start, i)
                        name = None
                    elif name:
                        calls[name].update(re.findall(r'\bf_(\w+)\(ctx', s))
                want, todo = set(), ['sub_' + a for a in self.gone if 'sub_' + a in inside]
                self_left = set()
                while todo:
                    a = todo.pop()
                    if a not in want and a in inside:
                        want.add(a)
                        todo += calls[a]
                # a callee the rest of the copy calls too is no part of the piece alone: its lines say nothing
                for a, b in calls.items():
                    if a not in want:
                        self_left |= b
                spans = [(inside[a], a in self_left and a[4:] not in self.gone) for a in want]
            self.files[path] = spans
        return self.files[path]

    def kind(self, f, line):
        """0: not of the piece; 1: of it; 2: of a callee both have."""
        for (lo, hi), shared in self.of(f):
            if lo <= line <= hi:
                return 2 if shared else 1
        return 0


def port(old, new, counters, pieces):
    """The new graph's counters, or the reason there are none."""
    count = solve(old, counters)
    meet = meets(old)

    def outside(g, b):
        return [x for x in g.lines.get(b, []) if re.search(r'n_[0-9A-F]{8}\.h$', x[0]) and not pieces.kind(*x)]

    def inside(b, before):
        """Does the block's branch belong to the piece? By the last line of the copy's header it holds; a block that has none is
        still in the statement of the block before it (an inline function's own branches)."""
        for x in reversed(old.lines.get(b, [])):
            if re.search(r'n_[0-9A-F]{8}\.h$', x[0]):
                return pieces.kind(*x) == 1
        return before

    def end(g, b):
        seen = g.lines.get(b, [])
        return seen[-1:], [x for x in seen if re.search(r'n_[0-9A-F]{8}\.h$', x[0])][-1:]

    partner, chain, used, agree, moved, dead, lost = {}, {}, set(), 0, [], 0, {}
    known = {x for b in range(old.n) for x in outside(old, b)}
    todo = [(0, 0, False)]
    while todo:
        b1, b0, w = todo.pop()
        if b1 in partner:
            if partner[b1] != b0:
                return None, 'block %d has two partners' % b1
            continue
        partner[b1] = b0
        want = len(new.out[b1])
        # Over the pieces that left: from a branch inside one to where its ways meet, as often as they follow each other. Or a
        # branch whose value only the piece used, which left with it: the first block that ends as the new one does is the partner,
        # and without one the first outside the piece with as many ways out.
        at, way, last, best, w0, passed = b0, [b0], end(new, b1), None, w, set()
        while at != 1:
            w = inside(at, w)
            ways = len(old.out[at])
            if not w and ways == want:
                same = end(old, at) == last
                if same or best is None:
                    best = (len(way), w)
                if same or want == 1:
                    break
            if ways == 1 and want == 1:
                # the piece's own last block, when it goes to where other ways come in too, is where the new block ends
                after = old.arcs[old.out[at][0]][1]
                if not w or any(old.arcs[k][0] not in passed and old.arcs[k][0] != at for k in old.into[after]):
                    best = best or (len(way), w)
                    break
            if ways > 1:
                todo_in = [old.arcs[k][1] for k in old.out[at]]
                passed.add(at)
                while todo_in:
                    x = todo_in.pop()
                    if x not in passed and x != meet[at]:
                        passed.add(x)
                        todo_in += [old.arcs[k][1] for k in old.out[x]]
            passed.add(at)
            at = meet[at] if ways > 1 else old.arcs[old.out[at][0]][1] if ways else 1
            way.append(at)
        if want == 0 or b0 == 1:
            best = best or (1, w0)
        if best is None:
            return None, 'block %d (partner %d, by %s): no block with %d ways out' % (b1, b0, way[1:], want)
        gone, w = way[:best[0]], best[1]
        lost[b1] = sum(count[k] for y in gone for k in old.fake[y])
        at = gone[-1]
        dead += sum(not inside(x, w0) and len(old.out[x]) > 1 for x in gone[:-1])
        lines0 = [x for y in gone for x in outside(old, y)]
        if len(old.out[at]) != want:
            return None, 'block %d (partner %d): %d ways out for %d' % (b1, b0, want, len(old.out[at]))
        lines1, there = set(outside(new, b1)), set(lines0)
        agree += len(lines1 & there)
        moved += [(b1, x) for x in lines1 - there if x in known]
        chain[b1] = at
        used.update(gone)
        for k1, k0 in zip(new.out[b1], old.out[at]):
            todo.append((new.arcs[k1][1], old.arcs[k0][1], w))
    if len(partner) != len([b for b in range(new.n) if b in new.out or b in new.into]):
        return None, 'blocks of the new graph left over'
    if len(set(partner.values())) != len(partner):
        return None, 'a block is the partner of two'
    # A line the compiler dropped, or kept, for want of the piece's results says nothing; one that stands in another block does.
    if len(moved) * 50 > agree:
        return None, '%d lines in other blocks, %d in theirs: %s' % (len(moved), agree, moved[:3])
    arcs = [None] * len(new.arcs)
    for b1, at in chain.items():
        for k1, k0 in zip(new.out[b1], old.out[at]):
            arcs[k1] = count[k0]
        for i, k1 in enumerate(new.fake[b1]):
            arcs[k1] = 0 if i else lost[b1]
    # What enters a block must leave it, or the match is wrong; but for the little that the counters, which several threads raise at
    # once, lose (it shows as calls that did not come back).
    most = max([abs(x) for x in count] + [1])
    for b in range(2, new.n):
        a, z = sum(arcs[k] for k in new.into[b]), sum(arcs[k] for k in new.out[b] + new.fake[b])
        if abs(a - z) > max(2, abs(a) // 200, most // 10000):
            return None, 'block %d: %d enter and %d leave' % (b, a, z)
    return [v for v, a in zip(arcs, new.arcs) if not a[2] & ON_TREE], ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--old', required=True)
    ap.add_argument('--new', required=True)
    ap.add_argument('--gcda', required=True)
    ap.add_argument('--out')
    ap.add_argument('--gone', action='append', required=True)
    ap.add_argument('--often', action='append', default=[])
    ap.add_argument('--new-dir', help='where the new headers are, when not in place of the old')
    a = ap.parse_args()
    old, new = read_gcno(a.old), read_gcno(a.new)
    for g in list(old.values()) + list(new.values()):
        g.link()
    by_id = {g.sig[0]: g for g in old.values()}
    # A static function's number has the object's name in it, and the notes were made under another: found by its lines and graph.
    alike = collections.Counter(g.sig[1:] for g in old.values())
    by_shape = {g.sig[1:]: g for g in old.values() if alike[g.sig[1:]] == 1}
    head, records, tail = read_gcda(a.gcda)
    pieces = Pieces(a.gone)
    if a.new_dir:  # the same line numbers: read the piece's lines from the old header
        for g in new.values():
            for b, seen in g.lines.items():
                g.lines[b] = [(re.sub(r'^.*[/\\](n_[0-9A-F]{8}\.h)$', r'S:/Proyectos/wc14-nx/app/generated/hot/\1', f), n) for f, n in seen]
    done, failed, same, cold = [], [], 0, 0
    often = {'sub_' + x.split('=')[0]: int(x.split('=')[1]) for x in a.often}
    for i, (tag, n, body) in enumerate(records):
        if tag != 0x01000000 or n != 12:
            continue
        ident, line_sum, cfg_sum = struct.unpack('<III', body)
        g0 = by_id.get(ident) or by_shape.get((line_sum, cfg_sum))
        if g0 and g0.name in often and g0.sig[2] == cfg_sum and records[i + 1][0] == 0x01a10000 and records[i + 1][1] > 0:
            c = struct.unpack('<%dq' % (records[i + 1][1] // 8), records[i + 1][2])
            count = solve(g0, list(c))
            calls = sum(count[k] for k in g0.out[0])
            if 0 < calls < often[g0.name]:
                records[i + 1][2] = struct.pack('<%dq' % len(c), *(v * often[g0.name] // calls for v in c))
                print('  %s: from %d calls to %d' % (g0.name, calls, often[g0.name]))
        g1 = new.get(g0.name) if g0 else None
        if g1 is None:
            continue
        if g0.sig[2] != cfg_sum:
            failed.append((g0.name, 'the old notes are not those of the training'))
            continue
        if g1.sig[2] == cfg_sum:
            same += 1
            continue
        t, m, raw = records[i + 1] if i + 1 < len(records) else (0, 0, b'')
        if t != 0x01a10000:
            failed.append((g0.name, 'no arc counters'))
            continue
        size = abs(m) // 8
        counters = list(struct.unpack('<%dq' % size, raw)) if m > 0 else [0] * size
        try:
            made, why = port(g0, g1, counters, pieces)
        except ValueError as e:
            made, why = None, str(e)
        if made is None:
            failed.append((g0.name, why))
            continue
        records[i][2] = struct.pack('<III', ident, line_sum, g1.sig[2])
        if m > 0:
            records[i + 1][1:] = [8 * len(made), struct.pack('<%dq' % len(made), *made)]
        else:
            records[i + 1][1:] = [-8 * len(made), b'']
            cold += 1
        done.append((g0.name, sum(counters), g1.sig, g0.sig))
    if a.out:
        with open(a.out, 'wb') as f:
            f.write(head)
            for tag, n, body in records:
                f.write(struct.pack('<Ii', tag, n) + body)
            f.write(tail)
    print('pgo_port: %d functions as they were, %d carried over (%d never ran), %d not' % (same, len(done), cold, len(failed)))
    for x in failed:
        print('  not carried over: %s: %s' % x)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
