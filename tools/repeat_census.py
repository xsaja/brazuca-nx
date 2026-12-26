#!/usr/bin/env python3
"""wc14-nx (2026-12-23): the calls of the repeated-work census (rex/ppc/repeat_census.h), put into the generated code.

Each function of app/src/cpu/wc14_repeat_sites.inc gets, on its body's first line, `ctx.r3.u64 += REX_REPEAT_CALL(n, ctx, base);`
(+= 0): in its own definition and in the machine copy's root body, whose arguments are in the context. The copies inlined into
other copies hold them in locals and are not counted. No line is added. A second run changes nothing; a change of the list needs
--remove first.

  python tools/repeat_census.py --gen app/generated [--check | --remove]
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CALL = re.compile(r'  ctx\.r3\.u64 \+= REX_REPEAT_CALL\(\d+u, ctx, base\);')
MARKER = '// wc14-nx: the repeated-work census (tools/repeat_census.py)\n'
INCLUDE = MARKER + '#include <rex/ppc/repeat_census.h>\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--remove', action='store_true')
    args = ap.parse_args()
    sites = [h + l for h, l in re.findall(r'^\{0x([0-9A-F]{4})u << 16 \| 0x([0-9A-F]{4})u,',
                                          open(os.path.join(ROOT, 'app/src/cpu/wc14_repeat_sites.inc')).read(), re.M)]
    number = {a: i for i, a in enumerate(sites)}
    any_of = '|'.join(sites)
    head = re.compile(r'^(DEFINE_REX_FUNC\w*\(sub_(%s)\) \{|BANJO_HOT_ROOT_SPEC static void f_sub_(%s)\([^\n]*\) \{)([^\r\n]*)' % (any_of, any_of), re.M)
    own, copies, changed = set(), set(), 0

    def put(m):
        a = m[2] or m[3]
        (own if m[2] else copies).add(a)
        rest = CALL.sub('', m[4])
        return m[1] + ('' if args.remove else '  ctx.r3.u64 += REX_REPEAT_CALL(%du, ctx, base);' % number[a]) + rest
    for path in sorted(glob.glob(os.path.join(args.gen, '*_recomp.*.cpp')) + glob.glob(os.path.join(args.gen, 'hot', '*.h'))):
        raw = open(path, encoding='utf-8', newline='').read()
        text = head.sub(put, raw)
        if text != raw:
            changed += 1
            if not args.check:
                open(path, 'w', encoding='utf-8', newline='').write(text)
    if own != set(sites):
        sys.exit('repeat_census: not found in %s: %s' % (args.gen, ', '.join(sorted(set(sites) - own))))
    for pch in glob.glob(os.path.join(args.gen, '*_pch.h')):
        raw = open(pch, encoding='utf-8', newline='').read()
        if MARKER not in raw.replace('\r\n', '\n') and not args.remove:
            changed += 1
            if not args.check:
                nl = '\r\n' if '\r\n' in raw else '\n'
                open(pch, 'w', encoding='utf-8', newline='').write(raw.rstrip('\r\n') + nl + INCLUDE.replace('\n', nl))
    print('repeat_census: %d functions, %d machine copies, %d file(s)%s' % (len(own), len(copies), changed, ' to change' if args.check else ' changed'))
    if args.check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
