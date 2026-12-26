#!/usr/bin/env python3
"""wc14-nx (2026-12-24): puts the calls of the match's hand natives (app/src/cpu/hot/wc14_curve_natives.h, wc14_pose_natives.h,
wc14_step_natives.h, wc14_bone_natives.h) into the machine copies that run (app/generated/hot): each function asks its native first and runs as generated when it declines.

  sub_82955020 SpeedPlan, sub_825A5448 SkeletonPose, sub_825AFB18 Heading, sub_8240E788 Squeeze, sub_825A0CE0 Changes,
  sub_83808690 Fades, sub_8355EDF0 Way, sub_82FF6B78 BoneJoin, sub_82FF6CA0 BoneSkin,
  sub_8328FE28 Run: in the header's Native and Entry.
The guard's logged and counted forms stay the generated code. No line is added: the PGO profile of everything else stays valid.
After tools/audio_natives.py in tools/post_codegen.py, on the final text. A second run changes nothing.

  python tools/match_natives.py --gen app/generated [--check]
"""
import argparse
import os
import re
import sys

ROOTS = {
    '82955020': '::wc14::match::SpeedPlan(ctx, base)',
    '825A5448': '::wc14::match::SkeletonPose(ctx, base)',
    '825AFB18': '::wc14::match::Heading(ctx)',
    '8240E788': '::wc14::match::Squeeze(ctx, base)',
    '825A0CE0': '::wc14::match::Changes(ctx, base)',
    '83808690': '::wc14::match::Fades(ctx, base)',
    '8355EDF0': '::wc14::match::Way(ctx, base)',
    '82FF6B78': '::wc14::match::BoneJoin(ctx, base)',
    '82FF6CA0': '::wc14::match::BoneSkin(ctx, base)',
    '8328FE28': '::wc14::match::Run(ctx, base)',
}
HEADS = (r'BANJO_HOT_NATIVE_SPEC inline void Native\(', r'\[\[gnu::always_inline\]\] inline void Entry\(')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    changed = 0
    for name, call in ROOTS.items():
        path = os.path.join(a.gen, 'hot', 'n_%s.h' % name)
        old = t = open(path, encoding='utf-8', newline='').read()
        plain = '  f_sub_%s(ctx, base, s);' % name
        asked = '  if (!%s) [[unlikely]] f_sub_%s(ctx, base, s);' % (call, name)
        for head in HEADS:
            m = re.search(r'^%s[^\n]*\{.*?^\}' % head, t, re.M | re.S)
            if not m:
                sys.exit('match_natives: %s: no %s' % (name, head))
            if asked in m[0]:
                continue
            if m[0].count(plain) != 1:
                sys.exit('match_natives: %s: %d calls in %s' % (name, m[0].count(plain), head))
            t = t[:m.start()] + m[0].replace(plain, asked) + t[m.end():]
        if t.count('\n') != old.count('\n'):
            sys.exit('match_natives: %s: the line count changed' % name)
        if t != old:
            changed += 1
            if not a.check:
                open(path, 'w', encoding='utf-8', newline='').write(t)
    print('match_natives: %d headers %s' % (changed, 'would change' if a.check else 'changed'))
    return bool(a.check and changed)


if __name__ == '__main__':
    sys.exit(main())
