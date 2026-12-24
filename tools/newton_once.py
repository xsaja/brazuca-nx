#!/usr/bin/env python3
"""wc14-nx (2026-12-24, console run 57): the second round of Newton of the game's 1 / x, left out where it changes nothing.

The game works out 1 / x as vrefp and two rounds of Newton. On the 360 the estimate has 12 bits and needs both. The Switch's
vrefp (REX_VMX_FAST_ESTIMATES: frecpe and two frecps steps) has already 23 or so: after ONE of the game's rounds, with fused
multiply-adds, the number is the final one, bit for bit, for every x (tools/tests/newton_once_test.cpp tries all 2^32). The second
round only adds 18 cycles to a chain of 69 that everything after it waits for. So where this tool can prove the shape

  r0 = vrefp(x)   e0 = 1 - x * r0   r1 = r0 + r0 * e0   e1 = 1 - x * r1   r2 = r1 + r1 * e1

the last statement becomes a copy of r1: REX_NEWTON_LAST(r1, e1), which is r1 on such a build and the round itself on any other (the
PC). e1 stays where it is, for the compiler to drop when nothing else reads it. Each step may stand anywhere in one block: the
registers' values are followed from write to write, and a line this tool does not know forgets every register it names. That the
constant is 1.0 is followed through the whole function (blocks and jumps).

One statement for another on the same line: no line and no branch changes, so the PGO profile stays valid. Not done to square roots
(vrsqrtefp): there the last round does change the last bit of one number in ten.

After tools/match_natives.py in tools/post_codegen.py, on the final text. A second run changes nothing.
  python tools/newton_once.py --gen app/generated [--check]
"""
import argparse
import concurrent.futures as cf
import glob
import os
import re
import sys

REG = r'(?:ctx\.)?(?:l+_)?v\d+'
LD = r'simde_mm_load_ps\((%s)\.f32\)' % REG
LOAD = re.compile(r'simde_mm_load_(?:ps\(|si128\(\(simde__m128i\*\))(%s)\.\w+\)' % REG)
ANY = re.compile(r'(?<![\w.])%s\b' % REG)
REF = re.compile(r'^\tsimde_mm_store_ps\((%s)\.f32, REX_VREFP\(%s\)\);' % (REG, LD))
MUL = re.compile(r'^\tsimde_mm_store_ps\((%s)\.f32, REX_(VMADDFP|VNMSUBFP)\(%s, %s, %s\)\);' % (REG, LD, LD, LD))
COPY = re.compile(r'^\tsimde_mm_store_si128\(\(simde__m128i\*\)(%s)\.u8, simde_mm_load_si128\(\(simde__m128i\*\)(%s)\.u8\)\);' % (REG, REG))
ONE = re.compile(r'^\tsimde_mm_store_si128\(\(simde__m128i\*\)(%s)\.u32, simde_mm_set1_epi32\(int\(0x3F800000\)\)\);' % REG)
INT1 = re.compile(r'^\tsimde_mm_store_si128\(\(simde__m128i\*\)(%s)\.u32, simde_mm_set1_epi32\(int\(0x1\)\)\);' % REG)
FLOAT = re.compile(r'^\tsimde_mm_store_ps\((%s)\.f32, (?:simde_mm_cvtepi32_ps|rex::ppc::simde_mm_cvtepu32_ps_)\(simde_mm_load_si128\(\(simde__m128i\*\)(%s)\.u32\)\)\);' % (REG, REG))
LOOP = re.compile(r'^\tREX_LOOP_(IN|OUT)\((%s), (%s)\);' % (REG, REG))  # IN(a, b): a = b; OUT(a, b): b = a
ZERO = re.compile(r'^\tsimde_mm_store_si128\(\(simde__m128i\*\)(%s)\.u32, simde_mm_set1_epi32\(int\(0x0\)\)\);' % REG)
UNPACK = re.compile(r'^\tREX_VUPKD3D_SHORT2\(vTemp, temp, (%s)\);' % REG)  # of zeros: (3, 3, 0, 1)
TAKE = re.compile(r'^\t(%s) = vTemp;' % REG)
LAST = re.compile(r'^\tsimde_mm_store_si128\(\(simde__m128i\*\)(%s)\.u32, simde_mm_shuffle_epi32\(simde_mm_load_si128\(\(simde__m128i\*\)(%s)\.u32\), 0x0\)\);' % (REG, REG))
FUNC = re.compile(r'^(?:DEFINE_REX_FUNC\(\w+\)|(?:BANJO_HOT_ROOT_SPEC |\[\[gnu::\w+\]\] )?static (?:inline )?void \w+\(.*\)) \{')
LABEL = re.compile(r'^(\w+):')
GOTO = re.compile(r'\bgoto (\w+);')
CALL = re.compile(r'\b(?:(?:[fo]_)?(?:sub_[0-9A-F]{8}|__\w+)|REX_CALL_\w+|REX_INL\(\w+\)|\w*Call\w*)\(')
STAY = re.compile(r'(?:ctx\.)?(?:l+_)?v(\d+)$')


def kept(reg):
    n = int(STAY.match(reg)[1])
    return 14 <= n <= 31 or n >= 64


def names(line):
    """The registers a line names outside a plain load: written, or used in a way this tool does not know."""
    return set(ANY.findall(LOAD.sub('', line)))  # (the caller took the comment off)


def copied(line):
    """(to, from) of a line that only copies a register."""
    m = COPY.match(line)
    if m:
        return m[1], m[2]
    m = LOOP.match(line)
    return (m[2], m[3]) if m and m[1] == 'IN' else (m[3], m[2]) if m else None


def with_value(st, reg, v):
    st = {k: x for k, x in st.items() if k != reg}
    if v is not None:
        st[reg] = v
    return st


def constants(line, st):
    """The registers that hold 1.0 / 0.0 / the integer 1 (all four lanes) / vupkd3d's (3, 3, 0, 1) after the line."""
    if st is None:
        return None
    m = ONE.match(line)
    if m:
        return {**st, m[1]: 1}
    m = ZERO.match(line)
    if m:
        return {**st, m[1]: 0}
    m = INT1.match(line)
    if m:
        return {**st, m[1]: 'i'}
    m = copied(line)
    if m:
        return with_value(st, m[0], st.get(m[1]))
    m = FLOAT.match(line)
    if m:
        return with_value(st, m[1], {'i': 1, 0: 0}.get(st.get(m[2])))
    m = UNPACK.match(line)
    if m:
        return {**{k: v for k, v in st.items() if k != 'vTemp'}, **({'vTemp': 'w'} if st.get(m[1]) == 0 else {})}
    m = TAKE.match(line)
    if m:
        return with_value(st, m[1], st.get('vTemp'))
    m = LAST.match(line)
    if m:
        v = st.get(m[2])
        return with_value(st, m[1], 1 if v == 'w' else v)
    if CALL.search(line):  # what the ABI keeps stays, unless the call is one that brings such registers back
        if 'restvmx' in line:
            return {}
        st = {k: v for k, v in st.items() if k != 'vTemp' and kept(k)}
        return st
    gone = names(line)
    if 'vTemp' in line:
        gone.add('vTemp')
    return {k: v for k, v in st.items() if k not in gone} if gone & st.keys() else st


def meet(a, b):
    if a is None:
        return b
    return {k: v for k, v in a.items() if b.get(k, None) == v and k in b}


def function(lines, lo, hi):
    """The rounds to leave out in lines[lo:hi]: [(line, r1's register, e1's register, ...)]."""
    if not any('REX_VREFP(' in l for l in lines[lo:hi]):
        return []
    lines = {i: lines[i].split('//')[0] for i in range(lo, hi)}  # the comments name registers too
    cuts = [lo] + [i for i in range(lo + 1, hi) if LABEL.match(lines[i])] + [hi]
    blocks = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
    where = {LABEL.match(lines[a])[1]: n for n, (a, _) in enumerate(blocks) if LABEL.match(lines[a])}
    ins = [None] * len(blocks)
    ins[0] = {}
    todo = [0]
    while todo:
        n = todo.pop()
        st = ins[n]
        a, b = blocks[n]
        outs = []
        for i in range(a, b):
            for g in GOTO.findall(lines[i]):
                if g in where:
                    outs.append((where[g], st))
            st = constants(lines[i], st)
        if n + 1 < len(blocks):  # a label after a goto or a return is entered too, as if: only less is known then
            outs.append((n + 1, st))
        for m, s in outs:
            new = meet(ins[m], s)
            if new != ins[m]:
                ins[m] = new
                todo.append(m)
    found = []
    for n, (a, b) in enumerate(blocks):
        one, val, fresh = ins[n] if ins[n] is not None else {}, {}, 0

        def of(r):  # the value a register holds now: a number of its own the first time it is met
            nonlocal fresh
            if r not in val:
                fresh += 1
                val[r] = ('v', fresh)
            return val[r]
        for i in range(a, b):
            l = lines[i]
            m = REF.match(l)
            k = MUL.match(l)
            new = None
            if m:
                new = (m[1], ('r0', of(m[2])))
            elif k:
                p, q, c = of(k[3]), of(k[4]), of(k[5])
                fresh += 1
                new = (k[1], ('v', fresh))
                if k[2] == 'VNMSUBFP' and one.get(k[5]) == 1:
                    for x, r in ((p, q), (q, p)):
                        if r in (('r0', x), ('r1', x)):
                            new = (k[1], ('e', x, r))
                elif k[2] == 'VMADDFP':
                    for r, e, rr, er in ((p, q, k[3], k[4]), (q, p, k[4], k[3])):
                        if c == r and e[0] == 'e' and e[2] == r:
                            if r[0] == 'r0':
                                new = (k[1], ('r1', r[1]))
                            else:
                                found.append((i, k[1], rr, er))
            else:
                m = copied(l)
                if m:
                    new = (m[0], of(m[1]))
            if new:
                val[new[0]] = new[1]
            elif CALL.search(l):
                val = {r: v for r, v in val.items() if kept(r)} if 'restvmx' not in l else {}
            else:
                for r in names(l):
                    val.pop(r, None)
            one = constants(l, one)
    return found


def one_file(path):
    t = open(path, encoding='utf-8', newline='').read()
    if 'REX_VREFP(' not in t:
        return path, t, 0, 0, 0
    nl = '\r\n' if '\r\n' in t[:2000] else '\n'
    lines = t.split(nl)
    starts = [i for i, l in enumerate(lines) if FUNC.match(l)]
    n = 0
    for s in starts:
        e = next((i for i in range(s + 1, len(lines)) if lines[i].startswith('}')), len(lines))
        for i, d, r, er in function(lines, s, e):
            old = lines[i]
            end = old.index(');') + 2
            m = MUL.match(old)
            lines[i] = '\tsimde_mm_store_ps(%s.f32, REX_NEWTON_LAST(simde_mm_load_ps(%s.f32), simde_mm_load_ps(%s.f32)));' % (d, r, er) + old[m.end():]
            n += 1
    new = nl.join(lines)
    return path, new if n else t, n, new.count('REX_VREFP('), new.count('REX_NEWTON_LAST(')


HELPER = r'''// tools/newton_once.py (2026-12-24): the last round of Newton of 1 / x: nothing after this build's vrefp, the round itself on any other.
#if (defined(__aarch64__) || defined(_M_ARM64)) && defined(REX_VMX_FUSED_MADD) && defined(REX_VMX_FAST_ESTIMATES) && !defined(REX_VMX_ESTIMATE_ONE_STEP)
#define REX_NEWTON_LAST(r, e) (r)
#else
#define REX_NEWTON_LAST(r, e) REX_VMADDFP(r, e, r)
#endif
// (end of tools/newton_once.py)
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    changed = 0
    pch = os.path.join(a.gen, 'renut_pch.h')
    t = open(pch, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in t[:2000] else '\n'
    if 'REX_NEWTON_LAST' not in t:
        t += HELPER.replace('\n', nl)  # at the end: the profile knows the inline functions above by their lines
        changed += 1
        if not a.check:
            open(pch, 'w', encoding='utf-8', newline='').write(t)
    files = glob.glob(os.path.join(a.gen, 'renut_recomp.*.cpp')) + glob.glob(os.path.join(a.gen, 'hot', 'n_*.h'))
    done = refs = have = 0
    with cf.ProcessPoolExecutor(8) as ex:
        for path, new, n, r, h in ex.map(one_file, files, chunksize=8):
            done += n
            refs += r
            have += h
            if n:
                changed += 1
                if not a.check:
                    open(path, 'w', encoding='utf-8', newline='').write(new)
    print('newton_once: %d last rounds of %d estimates (%d now); %d files %s' % (done, refs, have, changed, 'would change' if a.check else 'changed'))
    return bool(a.check and changed)


if __name__ == '__main__':
    sys.exit(main())
