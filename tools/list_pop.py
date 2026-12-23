#!/usr/bin/env python3
"""wc14-nx (2026-12-23): the pop of a guest lock-free list as one reservation (sdk/include/rex/ppc/list_pop.h says why).

A lwarx loop whose new value is read from memory between the lwarx and the stwcx. cannot be a compare-and-swap: the value of the
head may be the same again (ABA). This game has 1,089 lwarx / ldarx loops and one of this kind, sub_823FA5A0 (the pools' free
lists), in its function and in the machine copies' bodies (f_ and o_). The compare-and-swap's line becomes

    REX_GUEST_LIST_POP(ea, reserved.s32, <the address the next was read from>, <the next's register>)

and nothing else changes: the first read of the next stays (its prefetch rule uses it). Every definition of a function in
FUNCS must have its one place, or this stops. Late in tools/post_codegen.py, after every step that reads the old line.
A second run changes nothing.

  python tools/list_pop.py --gen app/generated [--check]
"""
import argparse
import glob
import os
import re
import sys

FUNCS = ['823FA5A0']
DEF = re.compile(r'^(?:DEFINE_REX_FUNC\w*\(sub_(%s)\) \{|.*\b(?:inl_|f_|o_)sub_(%s)\(.*\) \{)$' % ('|'.join(FUNCS), '|'.join(FUNCS)))
LOAD = re.compile(r'^\t([\w.]+)\.u64 = REX_LOAD_U32\((.+)\);\s*$')
CAS = re.compile(r'REX_GUEST_CAS_C\(ea, reinterpret_cast<uint32_t\*>\(REX_RAW_ADDR\(ea\)\), (\w+\.s32), __builtin_bswap32\(([\w.]+)\.s32\)\)')
POP = 'REX_GUEST_LIST_POP('
MARKER = '// wc14-nx: the pop of a lock-free list (tools/list_pop.py)\n'
INCLUDE = MARKER + '#include <rex/ppc/list_pop.h>\n'


def rewrite(lines, path):
    """(bodies, lines changed)"""
    bodies = changed = 0
    for i, line in enumerate(lines):
        if not DEF.match(line):
            continue
        bodies += 1
        load = None
        places = 0
        for k in range(i + 1, len(lines)):
            if lines[k].startswith('}'):
                break
            m = LOAD.match(lines[k])
            if m:
                load = m
                continue
            if POP in lines[k]:
                places += 1
                continue
            c = CAS.search(lines[k])
            if c and load and c.group(2) == load.group(1):
                lines[k] = (lines[k][:c.start()] + 'REX_GUEST_LIST_POP(ea, %s, %s, %s)' % (c.group(1), load.group(2), load.group(1))
                            + lines[k][c.end():])
                places += 1
                changed += 1
        if places != 1:
            sys.exit('list_pop: %s:%d: %d places in this body, not one' % (path, i + 1, places))
    return bodies, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true', help='only report; exit 1 if something would change')
    args = ap.parse_args()
    bodies = changed = 0
    found = set()
    files = sorted(glob.glob(os.path.join(args.gen, '*_recomp.*.cpp')) + glob.glob(os.path.join(args.gen, 'hot', '*.h')))
    for path in files:
        raw = open(path, encoding='utf-8', newline='').read()
        if not any('sub_%s(' % f in raw or 'sub_%s)' % f in raw for f in FUNCS):
            continue
        lines = raw.replace('\r\n', '\n').split('\n')
        found |= {f for f in FUNCS if any(l.startswith('DEFINE_REX_FUNC') and 'sub_%s)' % f in l for l in lines)}
        b, c = rewrite(lines, path)
        bodies += b
        changed += c
        if c and not args.check:
            text = '\n'.join(lines)
            open(path, 'w', encoding='utf-8', newline='').write(text.replace('\n', '\r\n') if '\r\n' in raw else text)
    if found != set(FUNCS):
        sys.exit('list_pop: not found in %s: %s' % (args.gen, ', '.join(sorted(set(FUNCS) - found))))
    for pch in glob.glob(os.path.join(args.gen, '*_pch.h')):
        raw = open(pch, encoding='utf-8', newline='').read()
        if MARKER not in raw.replace('\r\n', '\n'):
            changed += 1
            if not args.check:
                nl = '\r\n' if '\r\n' in raw else '\n'
                open(pch, 'w', encoding='utf-8', newline='').write(raw.rstrip('\r\n') + nl + INCLUDE.replace('\n', nl))
    print('list_pop: %d bodies, %d change(s)%s' % (bodies, changed, ' to make' if args.check else ''))
    if args.check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
