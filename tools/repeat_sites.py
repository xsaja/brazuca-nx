#!/usr/bin/env python3
"""wc14-nx (2026-12-23): the functions of the repeated-work census (rex/ppc/repeat_census.h) and what each one reads.

For every function of FUNCS: the argument registers it reads before writing them (r3-r10, f1-f8, v1-v8), and for each pointer
among them which 16-byte pieces of its first 512 bytes it loads, its direct callees' reads included (a straight pass over the
code: branches are not followed, so this is an estimate that only chooses what to compare). Writes
app/src/cpu/wc14_repeat_sites.inc. Needs out/census/gf.pkl (the guest code of TU1).

  python tools/repeat_sites.py
"""
import os
import pickle
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNCS = '''82954750 82955020 8328FE28 8329B3E8 82D0DDA0 82D16968 82D18AE0 82D22E60 82D225C8 82D159F8 835B4960 835B7110 835B7FA8 835B3708
8355EDF0 835108E8 8351FD00 83808690 836C38D8 836C3BA8 82FF6CA0 82FF6B78 8303ABD0 836174E0 83A596C0 82CACB00
82D33FA0 835FDCD8 82F63E40 825A5448 8240E788 832A8FC0 837FD140 825AFB18 83925800 8390B710 83912230 83927698 830C5A40 837D5858
837DBF40 8381A248 825A0CE0 82952170 8392CDF8'''.split()
ARG = re.compile(r'^(?:r(?:[3-9]|10)|f[1-8]|v[1-8])$')
SIZE = {'lwz': 4, 'lfs': 4, 'lhz': 2, 'lha': 2, 'lbz': 1, 'lfd': 8, 'ld': 8, 'lwa': 4}


# The compiler's register save and restore helpers.
SAVES = ((0x82431580, 0x82431640), (0x82432C80, 0x82432DB0), (0x839E5E00, 0x839E6200))


def scan(code, name, depth, memo):
    """({argument registers read}, {register: {16-byte pieces}})"""
    if name in memo:
        return memo[name]
    memo[name] = (set(), {})                                   # (a cycle adds nothing)
    reads, pieces, written = set(), {}, set()
    alias = {'r%d' % i: ('r%d' % i, 0) for i in range(3, 11)}   # register -> (argument, offset)
    const = {}

    def use(r):
        if ARG.match(r) and r not in written:
            reads.add(r)

    def load(r, off, n):
        if r in alias and off >= 0 and n > 0:
            a, o = alias[r]
            for k in range((o + off) // 16, (o + off + n - 1) // 16 + 1):
                if 0 <= k < 32:
                    pieces.setdefault(a, set()).add(k)
    for ins in code.get(name, []):
        m = re.match(r'([\w.]+)\s*(.*)$', ins)
        if not m or ins.startswith('loc_'):
            continue
        op, rest = m[1].rstrip('.'), m[2]
        base = re.search(r'(-?\d+)\((r\d+)\)', rest)
        regs = re.findall(r'\b[rfv]\d+\b', rest)
        if op == 'bl' or op == 'bctrl':
            t = re.match(r'0x(\w+)', rest)
            if t and any(a <= int(t[1], 16) < z for a, z in SAVES):
                continue                                       # (keeps every argument)
            if t and depth and 'sub_' + t[1].upper() in code:
                sub, sp = scan(code, 'sub_' + t[1].upper(), depth - 1, memo)
                for r in sub:
                    use(r)
                for r, ks in sp.items():
                    for k in ks:
                        load(r, k * 16, 16)
            for i in range(3, 11):
                written.add('r%d' % i); alias.pop('r%d' % i, None)
            written |= {'f%d' % i for i in range(1, 9)} | {'v%d' % i for i in range(1, 9)}
            continue
        if op.startswith(('st', 'cmp', 'fcmp', 'b', 'mt', 'dcb', 'tw')):
            for r in regs:
                use(r)
            continue
        if not regs:
            continue
        dst, src = regs[0], regs[1:]
        for r in src:
            use(r)
        if op.startswith('l') and base:
            load(base[2], int(base[1]), SIZE.get(op.rstrip('u'), 4))
        elif op.startswith('lv') and len(regs) == 3:
            load(regs[2], const.get(regs[1], 0) if regs[1] != 'r0' else 0, 16)
        written.add(dst)
        new = None
        k = re.match(r'(r\d+),(-?\d+)$', rest)
        if op == 'mr' and src and src[0] in alias:
            new = alias[src[0]]
        elif op == 'addi' and src and src[0] in alias:
            a, o = alias[src[0]]
            new = (a, o + int(rest.split(',')[2]))
        const.pop(dst, None)
        if op == 'li' and k:
            const[dst] = int(k[2])
        alias.pop(dst, None)
        if new:
            alias[dst] = new
    memo[name] = (reads, pieces)
    return memo[name]


def main():
    code = pickle.load(open(os.path.join(ROOT, 'out/census/gf.pkl'), 'rb'))
    out = ['// Made by tools/repeat_sites.py: {address, r3-r10 read, f1-f8 read, v1-v8 read, the 16-byte pieces read through r3-r10}.',
           '// The address in two halves: whole, tools/leaf_dead_stores.py takes it for a caller of the function (2026-12-26).']
    for f in FUNCS:
        if 'sub_' + f not in code:
            print('not a function:', f)
            continue
        reads, pieces = scan(code, 'sub_' + f, 3, {})
        r = sum(1 << (int(x[1:]) - 3) for x in reads if x[0] == 'r')
        fl = sum(1 << (int(x[1:]) - 1) for x in reads if x[0] == 'f')
        v = sum(1 << (int(x[1:]) - 1) for x in reads if x[0] == 'v')
        mem = [sum(1 << k for k in pieces.get('r%d' % i, ())) if r >> (i - 3) & 1 else 0 for i in range(3, 11)]
        out.append('{0x%su << 16 | 0x%su, 0x%02X, 0x%02X, 0x%02X, {%s}},' % (f[:4], f[4:], r, fl, v, ', '.join('0x%08Xu' % m for m in mem)))
    open(os.path.join(ROOT, 'app/src/cpu/wc14_repeat_sites.inc'), 'w', newline='\n').write('\n'.join(out) + '\n')
    print(len(out) - 2, 'functions')


if __name__ == '__main__':
    main()
