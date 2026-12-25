#!/usr/bin/env python3
"""wc14-nx (2026-12-24, console runs 50 and 58): the guest's compare-and-swaps and exchanges in the order the 360 gave them
(sdk/include/rex/ppc/guest_order.h says why, what goes wrong without it, and what it costs).

1. The header at the end of the generated pch: every compare-and-swap (REX_GUEST_CAS and the forms made of it) and every exchange
   (REX_INTERLOCKED_SET) of the game is an ordered one from there on. Nothing in the bodies changes for that.
2. The sums (REX_INTERLOCKED_ADD) are reference counts for the most part, a hundred thousand a second, and stay relaxed; but the job
   library's (0x823F9000 - 0x823FEFFF) and the ones of RING are queues' counts and marks: in every body of these functions (their own,
   the inline copies, the hot copies) they become REX_INTERLOCKED_ADD_ORDERED.
3. In the five functions that look whether a job is done (DONE), the load of its counter gets REX_GUEST_SEEN() behind it, on the same
   line.

No line, call or branch is added: the PGO profile stays valid. The list's pop (REX_GUEST_LIST_POP, tools/list_pop.py) stays as it is.

Stops when a function of LIBRARY or RING has no lwarx loop any more or another one of the library has one, when a body in DONE has not
its looks, or when a form is not known. Late in tools/post_codegen.py, after list_pop.py and interlocked.py. A second run changes nothing.

  python tools/guest_order.py --gen app/generated [--check]
"""
import argparse
import concurrent.futures as cf
import glob
import os
import re
import sys

LOW, HIGH = 0x823F9000, 0x823FF000
RING = ('837B59A0', '837B5A78')  # the animation's ring of asset numbers: put, take
# The library's functions with a lwarx / ldarx loop of their own.
LIBRARY = ('823F9CE0 823FA3C8 823FA580 823FA5A0 823FA5E8 823FA620 823FA688 823FA918 823FAA98 823FAAF8 823FAE80 823FB190 823FB468 823FB878 '
           '823FBDB8 823FC110 823FC220 823FC668 823FC748 823FCD18 823FD018 823FD108 823FD3D0 823FD4B0 823FD750 823FD800 823FD8B0 823FD9B0 '
           '823FE2A0').split()
DONE = {'823F9E68': 1, '823FAA58': 1, '823FC4C8': 1, '823FC748': 1, '823FE2A0': 3}  # looks a body

DEF = re.compile(r'^(?:DEFINE_REX_FUNC\w*\((?P<a>sub_[0-9A-F]{8})\) \{|.*\b(?P<k>inl_|f_|o_)(?P<b>sub_[0-9A-F]{8})\(.*\) \{)$')
CAS = re.compile(r'\bREX_GUEST_CAS\w*\(|\bREX_GUEST_LIST_POP\(')
SUM = re.compile(r'^\tREX_INTERLOCKED_ADD(_ORDERED)?\((?:[^,;]+, ){5}\w+\);$')
SET = re.compile(r'^\tREX_INTERLOCKED_SET\((?:[^,;]+, ){4}\w+\);$')
LOAD = re.compile(r'^\t([\w.]+)\.u64 = REX_LOAD(?:_D)?_U64\([^;]*\);( REX_GUEST_SEEN\(\);)?$')
SEEN = ' REX_GUEST_SEEN();'
QUICK = re.compile(r'sub_(?:823F[9A-E][0-9A-F]{3}|%s)[()]' % '|'.join(RING))
MARKER = '// wc14-nx: compare-and-swaps and exchanges with the order the 360 gave them (tools/guest_order.py)\n'
INCLUDE = MARKER + '#include <rex/ppc/guest_order.h>\n'


def ours(name):
    return LOW <= int(name, 16) < HIGH or name in RING


def rewrite(lines, path, tally):
    """The text's lines in place; `tally` gets (function, its own body?, lwarx loops, sums, looks) a body. How many changes."""
    changed = 0
    i = 0
    while i < len(lines):
        m = DEF.match(lines[i])
        name = m and (m['a'] or m['b'])[4:]
        if not m or not ours(name):
            i += 1
            continue
        loops = sums = done = 0
        k = i + 1
        while k < len(lines) and not lines[k].startswith('}'):
            line = lines[k]
            if 'REX_INTERLOCKED_' in line and not line.startswith('#'):
                s = SUM.match(line)
                if s:
                    sums += 1
                    if not s[1]:
                        lines[k] = line.replace('REX_INTERLOCKED_ADD(', 'REX_INTERLOCKED_ADD_ORDERED(', 1)
                        changed += 1
                elif not SET.match(line) and not line.startswith('\tREX_INTERLOCKED_SOON('):
                    sys.exit('guest_order: %s:%d: a pair in another form: %s' % (path, k + 1, line.strip()[:160]))
            elif CAS.search(line):
                loops += 1
            elif name in DONE:
                s = LOAD.match(line)
                # the counter's high half, taken by a turn of 32, a few statements on (comments between them in a function's own body)
                if s and any(re.match(r'\t%s\.u64 = __builtin_rotateleft64\(%s\.u64, 32\) & 0xFFFFFFFF;' % ((re.escape(s[1]),) * 2), x)
                             for x in lines[k + 1:k + 7]):
                    done += 1
                    if not s[2]:
                        lines[k] = line + SEEN
                        changed += 1
            k += 1
        own = bool(m['a'])
        tally.append((name, own, loops, sums, done))
        where = 'guest_order: %s:%d: sub_%s' % (path, i + 1, name)
        if name in DONE and done != DONE[name]:
            sys.exit('%s looks %d times whether a job is done, not %d' % (where, done, DONE[name]))
        if own and not loops and (name in LIBRARY or name in RING):
            sys.exit('%s has no lwarx loop' % where)
        if own and loops and name not in LIBRARY and name not in RING:
            sys.exit('%s has a lwarx loop and is not in LIBRARY' % where)
        i = k + 1
    return changed


def one(args):
    path, check = args
    raw = open(path, encoding='utf-8', newline='').read()
    if not QUICK.search(raw):
        return 0, []
    lines, tally = raw.replace('\r\n', '\n').split('\n'), []
    changed = rewrite(lines, path, tally)
    if changed and not check:
        text = '\n'.join(lines)
        open(path, 'w', encoding='utf-8', newline='').write(text.replace('\n', '\r\n') if '\r\n' in raw else text)
    return changed, tally


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true', help='only report; exit 1 if something would change')
    args = ap.parse_args()
    files = sorted(glob.glob(os.path.join(args.gen, '*_recomp.*.cpp')) + glob.glob(os.path.join(args.gen, 'hot', '*.h')))
    with cf.ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        res = list(ex.map(one, [(f, args.check) for f in files], chunksize=16))
    changed = sum(c for c, _ in res)
    tally = [t for _, ts in res for t in ts]
    lost = (set(LIBRARY) | set(RING) | set(DONE)) - {t[0] for t in tally if t[1]}
    if lost:
        sys.exit('guest_order: not found in %s: %s' % (args.gen, ', '.join(sorted(lost))))
    for pch in glob.glob(os.path.join(args.gen, '*_pch.h')):
        raw = open(pch, encoding='utf-8', newline='').read()
        if MARKER not in raw.replace('\r\n', '\n'):
            changed += 1
            if not args.check:
                nl = '\r\n' if '\r\n' in raw else '\n'
                open(pch, 'w', encoding='utf-8', newline='').write(raw.rstrip('\r\n') + nl + INCLUDE.replace('\n', nl))
    print('guest_order: %d bodies, %d sums of the job library and the ring, %d looks at a job; %d change(s)%s' % (
        len(tally), sum(t[3] for t in tally), sum(t[4] for t in tally), changed, ' to make' if args.check else ''))
    if args.check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
