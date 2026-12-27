#!/usr/bin/env python3
"""wc14-nx (2026-12-24): puts the calls of the audio thread's hand natives (app/src/cpu/hot/wc14_audio_natives.h,
wc14_mixer_natives.h) into the generated code: each function asks its native first and runs as generated when it declines.

  ROOTS   in the machine copies that run (app/generated/hot), in the header's Native and Entry;
  SITES   at a call inside another function's copy;
  LINES   on a line of a copy: the envelope's last loop (sub_83911270), the look ahead in the loop over the voices
          (sub_83930310; a pure call that returns 0: no branch, so the loop keeps its PGO profile);
  ENTRIES at the entry of functions without a copy, in renut_recomp.N.cpp: a call of wc14_audio_calls.cpp (three filters, and
          what makes a voice: wc14_audio_stereo).
The guard's logged and counted forms stay the generated code. No line is added: the PGO profile, which goes by line, stays valid
for everything else (a function that asks a native inside its own body loses its own).
Late in tools/post_codegen.py, on the final text. A second run changes nothing.

  python tools/audio_natives.py --gen app/generated [--check]
"""
import argparse
import concurrent.futures as cf
import glob
import os
import re
import sys

NS = '::wc14::audio::'
HOLD = '[&](bool on) { on ? __imp__RtlEnterCriticalSection(ctx, base) : __imp__RtlLeaveCriticalSection(ctx, base); }'
ROOTS = {
    '8392CDF8': NS + 'Compressor(ctx, base, [&] { f_sub_82434C08(ctx, base, s); }, ' + HOLD + ')',
    '83912230': NS + 'Filter1(ctx, base, [&] { ::sub_8390BC88(ctx, base); })',
    '83925248': NS + 'Filter2(ctx, base, [&] { ::sub_83914208(ctx, base); })',
    '8390B710': NS + 'Filter(ctx, base)',
    '8390C190': NS + 'Interpolate(ctx, base, ctx.r3.u32, ctx.r4.u32, ctx.r5.u32, ctx.r6.u32, ctx.r7.u32, ctx.r8.u32)',
    '83927698': NS + 'Send(ctx, base, ' + HOLD + ')',
    '83928410': NS + 'ReadBus(ctx, base, ' + HOLD + ')',
    '83903B08': NS + 'Scale(ctx, base)',
    '83916C60': NS + 'Meter(ctx, base)',
    '8246BA20': NS + 'Copy(base, ctx.r3.u32, ctx.r4.u32, ctx.r5.u32)',
}
FAST = 'std::is_same_v<S, ::banjo::hot::Fast>'
SITES = [  # (the copy, the function it calls there, what is asked before the call)
    ('83925800', '8390C190', 'if (!' + FAST + ' || !' + NS +
     'Interpolate(ctx, base, l_r3.u32, l_r4.u32, l_r5.u32, l_r6.u32, l_r7.u32, l_r8.u32)) '),
    ('83925800', '8246BA20', 'if (!' + FAST + ' || !' + NS + 'Copy(base, l_r3.u32, l_r4.u32, l_r5.u32)) '),
]
LINES = [  # (the copy, the label before it, the line, what it becomes)
    ('83911270', 'loc_839114C4', '\tif (__builtin_expect_with_probability(cr0.eq, 1, 0.500)) goto loc_8391156C;',
     '\tif (cr0.eq || (' + FAST + ' && ' + NS + 'Shape(ctx, base, r31.u32, r28.u32, r29.u32, r11.u32))) goto loc_8391156C;'),
    ('83930310', 'loc_8393042C', '\tr31.u64 = REX_LOAD_U32(r30.u32);',
     '\tr31.u64 = REX_LOAD_U32(r30.u32) + ' + NS + 'VoicesAhead(base, r30.u32);'),
]
FILTER = ' { bool Wc14AudioFilterCall(unsigned, PPCContext&, uint8_t*); if (Wc14AudioFilterCall(%d, ctx, base)) return; }'
STEREO = ' { bool Wc14StereoVoice(PPCContext&, uint8_t*); if (Wc14StereoVoice(ctx, base)) return; }'
ENTRIES = (('83911CE8', FILTER % 0), ('83911E48', FILTER % 1), ('83912388', FILTER % 2), ('8393AC80', STEREO))
PROLOGUE = '\tREX_FUNC_PROLOGUE();'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    changed = 0

    def edit(path, fn):
        nonlocal changed
        old = open(path, encoding='utf-8', newline='').read()
        new = fn(old)
        if new.count('\n') != old.count('\n'):
            sys.exit('audio_natives: %s: the line count changed' % path)
        if new != old:
            changed += 1
            if not a.check:
                open(path, 'w', encoding='utf-8', newline='').write(new)

    def header(name):
        return os.path.join(a.gen, 'hot', 'n_%s.h' % name)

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
        edit(header(name), roots)

    for host, callee, ask in SITES:
        def site(t):
            plain = '{ f_sub_%s(ctx, base, s, ' % callee
            if t.count('{ ' + ask + 'f_sub_%s(ctx, base, s, ' % callee) == 1:
                return t
            if t.count(plain) != 1:
                sys.exit('audio_natives: %s: %d calls of %s' % (host, t.count(plain), callee))
            return t.replace(plain, '{ ' + ask + plain[2:])
        edit(header(host), site)

    for host, label, old, new in LINES:
        def line(t):
            at = t.find('\n%s:' % label)  # the copy that runs comes first, the guard's (o_sub_) after it
            end = t.find('\nloc_', at + 1)
            if at < 0 or end < 0:
                sys.exit('audio_natives: %s: no %s' % (host, label))
            part = t[at:end]
            if part.count(new) == 1:
                return t
            if part.count(old + '\n') != 1:
                sys.exit('audio_natives: %s: the line after %s is not in its known form' % (host, label))
            return t[:at] + part.replace(old, new) + t[end:]
        edit(header(host), line)

    # The functions without a copy: found by their definitions.
    wanted = {('DEFINE_REX_FUNC(sub_%s) {' % n).encode(): k for k, (n, _) in enumerate(ENTRIES)}

    def look(path):
        raw = open(path, 'rb').read()
        return [(path, k) for d, k in wanted.items() if d in raw]
    with cf.ThreadPoolExecutor(8) as ex:
        found = [x for l in ex.map(look, sorted(glob.glob(os.path.join(a.gen, '*_recomp.*.cpp')))) for x in l]
    if sorted(k for _, k in found) != list(range(len(ENTRIES))):
        sys.exit('audio_natives: the entries found: %s' % found)
    for path, k in found:
        def entry(t):
            nl = '\r\n' if '\r\n' in t else '\n'
            head = 'DEFINE_REX_FUNC(sub_%s) {%s' % (ENTRIES[k][0], nl)
            at = t.index(head) + len(head)
            end = t.index(nl, at)
            new = PROLOGUE + ENTRIES[k][1]
            if t[at:end] == new:
                return t
            if t[at:end] != PROLOGUE:
                sys.exit('audio_natives: %s: the first line of sub_%s is not in its known form' % (path, ENTRIES[k][0]))
            return t[:at] + new + t[end:]
        edit(path, entry)
    print('audio_natives: %d files %s' % (changed, 'would change' if a.check else 'changed'))
    return bool(a.check and changed)


if __name__ == '__main__':
    sys.exit(main())
