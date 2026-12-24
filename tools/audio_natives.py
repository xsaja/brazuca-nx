#!/usr/bin/env python3
"""wc14-nx (2026-12-24): puts the calls of the audio thread's hand natives (app/src/cpu/hot/wc14_audio_natives.h) into the
machine copies that run (app/generated/hot): each function asks its native first and runs as generated when it declines.

  sub_8392CDF8 Compressor, sub_83912230 Filter1, sub_83925248 Filter2, sub_8390B710 Filter: in the header's Native and Entry;
  sub_8390C190 Interpolate: at its call inside sub_83925800's copy, and in its own header's Native and Entry.
The guard's logged and counted forms stay the generated code. No line is added: the PGO profile of everything else stays valid.
Late in tools/post_codegen.py, on the final text. A second run changes nothing.

  python tools/audio_natives.py --gen app/generated [--check]
"""
import argparse
import os
import re
import sys

NS = '::wc14::audio::'
ROOTS = {
    '8392CDF8': NS + 'Compressor(ctx, base, [&] { f_sub_82434C08(ctx, base, s); }, [&](bool on) { on ? '
                '__imp__RtlEnterCriticalSection(ctx, base) : __imp__RtlLeaveCriticalSection(ctx, base); })',
    '83912230': NS + 'Filter1(ctx, base)',
    '83925248': NS + 'Filter2(ctx, base)',
    '8390B710': NS + 'Filter(ctx, base)',
    '8390C190': NS + 'Interpolate(ctx, base, ctx.r3.u32, ctx.r4.u32, ctx.r5.u32, ctx.r6.u32, ctx.r7.u32, ctx.r8.u32)',
}
SITE = ('83925800', '8390C190', 'if (!std::is_same_v<S, ::banjo::hot::Fast> || !' + NS +
        'Interpolate(ctx, base, l_r3.u32, l_r4.u32, l_r5.u32, l_r6.u32, l_r7.u32, l_r8.u32)) ')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    changed = 0

    def edit(name, fn):
        nonlocal changed
        path = os.path.join(a.gen, 'hot', 'n_%s.h' % name)
        old = open(path, encoding='utf-8', newline='').read()
        new = fn(old)
        if new.count('\n') != old.count('\n'):
            sys.exit('audio_natives: %s: the line count changed' % name)
        if new != old:
            changed += 1
            if not a.check:
                open(path, 'w', encoding='utf-8', newline='').write(new)

    for name, call in ROOTS.items():
        def roots(t):
            call_line = '  f_sub_%s(ctx, base, s);' % name
            done = '  if (!%s) [[unlikely]] f_sub_%s(ctx, base, s);' % (call, name)
            for head in (r'BANJO_HOT_NATIVE_SPEC inline void Native\(', r'\[\[gnu::always_inline\]\] inline void Entry\('):
                m = re.search(r'^%s[^\n]*\{.*?^\}' % head, t, re.M | re.S)
                if not m:
                    sys.exit('audio_natives: %s: no %s' % (name, head))
                body = m[0]
                if done in body:
                    continue
                body = re.sub(r'  if \(!%s\w+\(.*\)\) \[\[unlikely\]\] f_sub_' % NS, '  f_sub_', body)  # an older form of the call
                if body.count(call_line) != 1:
                    sys.exit('audio_natives: %s: %d calls in %s' % (name, body.count(call_line), head))
                t = t[:m.start()] + body.replace(call_line, done) + t[m.end():]
            if name == '8392CDF8' and 'static void f_sub_82434C08(PPCContext& __restrict REX_CTX_NAME, uint8_t* base, [[maybe_unused]] S& s)' not in t:
                sys.exit('audio_natives: the copy of the game\'s pow is not in the compressor\'s header')
            return t
        edit(name, roots)

    def site(t):
        host, callee, ask = SITE
        plain = '{ f_sub_%s(ctx, base, s, ' % callee
        if t.count('{ ' + ask + 'f_sub_%s(ctx, base, s, ' % callee) == 1:
            return t
        if t.count(plain) != 1:
            sys.exit('audio_natives: %s: %d calls of %s' % (host, t.count(plain), callee))
        return t.replace(plain, '{ ' + ask + plain[2:])
    edit(SITE[0], site)
    print('audio_natives: %d headers %s' % (changed, 'would change' if a.check else 'changed'))
    return bool(a.check and changed)


if __name__ == '__main__':
    sys.exit(main())
