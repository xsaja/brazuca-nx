#!/usr/bin/env python3
"""wc14-nx (2026-12-24): puts the calls of the match's hand natives (app/src/cpu/hot/wc14_curve_natives.h, wc14_pose_natives.h,
wc14_step_natives.h, wc14_bone_natives.h) into the machine copies that run (app/generated/hot): each function asks its native first and runs as generated when it declines.

  sub_82955020 SpeedPlan, sub_825A5448 SkeletonPose, sub_825AFB18 Heading, sub_8240E788 Squeeze, sub_825A0CE0 Changes,
  sub_83808690 Fades, sub_8355EDF0 Way, sub_82FF6B78 BoneJoin, sub_82FF6CA0 BoneSkin,
  sub_8328FE28 Run, sub_82F63E40 Moves: in the header's Native and Entry.
The guard's logged and counted forms stay the generated code. No line is added: the PGO profile of everything else stays valid.
After tools/audio_natives.py in tools/post_codegen.py, on the final text. A second run changes nothing.

  python tools/match_natives.py --gen app/generated [--check]
"""
import argparse
import glob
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
    '82F63E40': '::wc14::match::Moves(ctx, base)',
}
# Inside the copies (2026-12-26): a guest function whose inlined body leaves every copy that holds one, for one call to a function out of
# line that gives what the game reads of it. The body stays in the header after the call (WC14_INNER returns, and is nothing on a build
# without the native), so the line numbers stay; its blocks leave the copies' graphs, and tools/pgo_port.py carries the profile over.
# KEPT: copies whose profile does not carry over (the compiler laid them out in another way): they keep the original.
# Of the sound's three the function that has the native is called as any other (it asks it): the copies held the original (762 gains,
# 179 meters and 800 copies of memory a step went past theirs).
CALL = 'ctx.r1.u64 = l_r1.u64; %sREX_CARD_FLUSH(); ::sub_%s(ctx, base); l_r3.u64 = ctx.r3.u64'


def call(name, *passed):
    return CALL % (''.join('ctx.%s.%s = l_%s.%s; ' % (r, x, r, x) for r in passed for x in [('u64' if r[0] == 'r' else 'f64')]), name)


INNER = {
    '825AFB18': 'l_f1.f64 = ::wc14::match::AngleOf(l_f1.f64, l_f2.f64)',
    '83903B08': call('83903B08', 'r3', 'r4', 'r7', 'f1', 'f2'),
    '83916C60': call('83916C60', 'r3', 'r4'),
    '8246BA20': call('8246BA20', 'r3', 'r4', 'r5'),
}
KEPT = set('''
    836B57E0 839324D8 8344AC70 832FE180 83928410 83930310 835C2DA8 830C0398 835C6740 839240C0 832EDC30 8351E278 8391E708
    835C4FA8 83927258 839328D8 83516010 8395E190 8390DA78 835BC1D0 83924368 8393A680 830B6860 83936938 832A09E8 83932680
'''.split())
# Copies that keep two steps of the reciprocal root (RENUT_RSQRT_ONE_STEP gives one): with one the compiler folds a division's blocks
# elsewhere in them and their profile does not carry over.
TWO_STEPS = {'831E48C0'}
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
    for path in sorted(glob.glob(os.path.join(a.gen, 'hot', 'n_*.h'))):
        old = t = open(path, encoding='utf-8', newline='').read()
        for name, does in INNER.items():
            stays = os.path.basename(path)[2:10] in KEPT | {name}
            line = 'WC14_INNER(%s)' % does
            for m in reversed(list(re.finditer(r'inline void f_sub_%s\([^\n]*\{\r?\n(?:[^}\n][^\n]*\n){0,60}?(\s*)REX_FUNC_PROLOGUE\(\);([^\r\n]*)' % name, t))):
                if any(' %s,' % x not in m[0] for x in set(re.findall(r'\bl_\w+', does))):
                    sys.exit('match_natives: %s: %s in another shape' % (path, name))
                t = t[:m.start(2)] + ('' if stays else '  ' + line) + t[m.end(2):]
        if os.path.basename(path)[2:10] in TWO_STEPS:
            t = re.sub(r'(l_v\d+\.f32, )REX_VRSQRTEFP\(', r'\1WC14_RSQRT_TWO(', t)
        if t.count('\n') != old.count('\n'):
            sys.exit('match_natives: %s: the line count changed' % path)
        if t != old:
            changed += 1
            if not a.check:
                open(path, 'w', encoding='utf-8', newline='').write(t)
    print('match_natives: %d headers %s' % (changed, 'would change' if a.check else 'changed'))
    return bool(a.check and changed)


if __name__ == '__main__':
    sys.exit(main())
