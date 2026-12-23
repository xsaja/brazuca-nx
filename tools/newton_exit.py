#!/usr/bin/env python3
"""wc14-nx (2026-12-23): the motion curves' Newton iteration ends when its result repeats (sdk/include/rex/ppc/fixed_point.h
says why the result is the original's, bit for bit).

sub_82950D78 runs up to r6 (20) rounds and is the hottest loop of the match (console run 51: half of the samples of
sub_82953F70, the first function of all). In its function and in the machine copies' bodies (f_ and o_) two lines change:

    ... {                               the body's first line also declares the record of the last two results
    if (cr6.lt) goto loc_82950DE0;      -> if (newton_x.Going(cr6.lt, v63.f32, <r6> - <r10>)) goto loc_82950DE0;

No line is added and no branch: the PGO profile stays valid. Every body must have its one loop, its count's compare and its
one update of v63, or this stops. Late in tools/post_codegen.py, on the final text. A second run changes nothing.

  python tools/newton_exit.py --gen app/generated [--check]
"""
import argparse
import glob
import os
import re
import sys

FUNC = '82950D78'
DEF = re.compile(r'^(?:DEFINE_REX_FUNC\w*\(sub_%s\) \{|.*\b(?:inl_|f_|o_)sub_%s\(.*\) \{)$' % (FUNC, FUNC))
DECL = '  ::rex::ppc::FixedPoint newton_x;'
COUNT = re.compile(r'^\tcr6\.compare<int32_t>\(([\w.]+)\.s32, ([\w.]+)\.s32, xer\);$')
UPDATE = re.compile(r'^\tsimde_mm_store_ps\(v63\.f32, simde_mm_sub_ps\(simde_mm_load_ps\(v63\.f32\), simde_mm_load_ps\(v34\.f32\)\)\);$')
BACK = re.compile(r'^\tif \((.*cr6\.lt.*)\) goto loc_82950DE0;$')
HEAD = 'loc_82950DE0:'
MARKER = '// wc14-nx: the end of an iteration whose result repeats (tools/newton_exit.py)\n'
INCLUDE = MARKER + '#include <rex/ppc/fixed_point.h>\n'


def rewrite(lines, path):
    """(bodies, bodies changed)"""
    bodies = changed = 0
    for i, line in enumerate(lines):
        done = line.endswith(DECL)
        if not DEF.match(line[:-len(DECL)] if done else line):
            continue
        bodies += 1
        end = next(k for k in range(i + 1, len(lines)) if lines[k].startswith('}'))
        body = range(i + 1, end)
        heads = [k for k in body if lines[k].startswith(HEAD)]
        updates = [k for k in body if UPDATE.match(lines[k])]
        backs = [k for k in body if BACK.match(lines[k])]
        where = 'newton_exit: %s:%d' % (path, i + 1)
        if done:
            if len([k for k in body if 'newton_x.Going(' in lines[k]]) != 1:
                sys.exit(where + ': declared but not used once')
            continue
        if len(heads) != 1 or len(updates) != 1 or len(backs) != 1 or not heads[0] < updates[0] < backs[0]:
            sys.exit(where + ': loop heads %d, updates of x %d, back edges %d' % (len(heads), len(updates), len(backs)))
        counts = [k for k in range(heads[0], backs[0]) if COUNT.match(lines[k])]
        # the count's compare is the last one of cr6 before the back edge, and nothing touches either register after it
        if not counts or any('cr6.' in lines[k] for k in range(counts[-1] + 1, backs[0])):
            sys.exit(where + ": the count's compare is not the last use of cr6")
        now, limit = COUNT.match(lines[counts[-1]]).groups()
        if any(re.search(r'(?<![\w.])%s\.\w+ (?:=|\+=|-=)' % re.escape(r), lines[k])
               for r in (now, limit) for k in range(counts[-1] + 1, backs[0])):
            sys.exit(where + ': the count changes after its compare')
        if not now.endswith('r10') or not limit.endswith('r6'):
            sys.exit(where + ': the count is %s of %s, not r10 of r6' % (now, limit))
        k = backs[0]
        lines[k] = '\tif (newton_x.Going(%s, v63.f32, %s.s32 - %s.s32)) goto loc_82950DE0;' % (BACK.match(lines[k]).group(1), limit, now)
        lines[i] = line + DECL
        changed += 1
    return bodies, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true', help='only report; exit 1 if something would change')
    args = ap.parse_args()
    bodies = changed = 0
    found = False
    files = sorted(glob.glob(os.path.join(args.gen, '*_recomp.*.cpp')) + glob.glob(os.path.join(args.gen, 'hot', '*.h')))
    for path in files:
        with open(path, 'rb') as f:
            data = f.read()
        if b'sub_' + FUNC.encode() not in data:
            continue
        raw = data.decode('utf-8')
        lines = raw.replace('\r\n', '\n').split('\n')
        found |= any(l.startswith('DEFINE_REX_FUNC') and 'sub_%s)' % FUNC in l for l in lines)
        b, c = rewrite(lines, path)
        bodies += b
        changed += c
        if c and not args.check:
            text = '\n'.join(lines)
            open(path, 'w', encoding='utf-8', newline='').write(text.replace('\n', '\r\n') if '\r\n' in raw else text)
    if not found:
        sys.exit('newton_exit: sub_%s not found in %s' % (FUNC, args.gen))
    for pch in glob.glob(os.path.join(args.gen, '*_pch.h')):
        raw = open(pch, encoding='utf-8', newline='').read()
        if MARKER not in raw.replace('\r\n', '\n'):
            changed += 1
            if not args.check:
                nl = '\r\n' if '\r\n' in raw else '\n'
                open(pch, 'w', encoding='utf-8', newline='').write(raw.rstrip('\r\n') + nl + INCLUDE.replace('\n', nl))
    print('newton_exit: %d bodies, %d change(s)%s' % (bodies, changed, ' to make' if args.check else ''))
    if args.check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
