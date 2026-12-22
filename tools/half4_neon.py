#!/usr/bin/env python3
"""wc14-nx (2026-12-22): vupkd3d128 and vpkd3d128 of four 16-bit floats as one vector operation on the Switch.

The generator's text of either is four lanes of integer statements (sdk/src/codegen/builders/vector.cpp, FLOAT16_4), each
with a test and a branch. This puts, in the generated files and the hot copies,
    #if REX_HALF4_NEON
    REX_UNPACK_HALF4(vD, vS);            (rex/ppc/half_vec.h)
    #else
    ... the generator's text ...
    #endif
so the PC build keeps its form. Only the exact text is taken (every name and lane checked). The two scratch registers of
the text (temp, vTemp) are not written: the generator writes them before every read. Exact: half_vec.h.
A late step (post_codegen.py): nothing after it reads these statements. RENUT_HALF4_NEON=0 (environment): not run;
REX_HALF4_NEON=0 (define): the generator's form on the Switch too.

usage: half4_neon.py --gen <app/generated>     (a second run changes nothing)
"""
import concurrent.futures as cf
import glob
import os
import re
import sys

PCH = '''
// wc14-nx: tools/half4_neon.py (rex/ppc/half_vec.h)
#ifndef REX_HALF4_NEON
#if defined(__aarch64__)
#define REX_HALF4_NEON 1
#else
#define REX_HALF4_NEON 0
#endif
#endif
#include <rex/ppc/half_vec.h>
'''
R = r'[A-Za-z_][\w.]*?'


def unpack_pattern():
    out = []
    for k, i in enumerate((3, 2, 1, 0)):
        t, v, d, s = ((r'(?P<t>%s)' % R, r'(?P<v>%s)' % R, r'(?P<d>%s)' % R, r'(?P<s>%s)' % R) if k == 0 else
                      ('(?P=t)', '(?P=v)', '(?P=d)', '(?P=s)'))
        T, V = '(?P=t)', '(?P=v)'
        out.append(r'[ \t]*' + t + r'\.u32 = ' + s + r'\.u16\[%d\];\n' % i)
        out.append(r'[ \t]*' + v + r'\.u32\[0\] = \(\(' + T + r'\.u32 & 0x8000\) << 16\) \| \(\(\(' + T +
                   r'\.u32 & 0x7C00\) \+ 0x1C000\) << 13\) \| \(\(' + T + r'\.u32 & 0x03FF\) << 13\);\n')
        out.append(r'[ \t]*if \(\(' + T + r'\.u32 & 0x7C00\) == 0\) ' + V + r'\.u32\[0\] = \(' + T +
                   r'\.u32 & 0x8000\) << 16;\n')
        out.append(r'[ \t]*' + d + r'\.u32\[%d\] = ' % i + V + r'\.u32\[0\];\n')
    return re.compile(r'(?m)^' + ''.join(out))


def pack_pattern():
    out = []
    for k, i in enumerate((3, 2, 1, 0)):
        t, v, d, s = ((r'(?P<t>%s)' % R, r'(?P<v>%s)' % R, r'(?P<d>%s)' % R, r'(?P<s>%s)' % R) if k == 0 else
                      ('(?P=t)', '(?P=v)', '(?P=d)', '(?P=s)'))
        T, V, D, S = '(?P=t)', '(?P=v)', '(?P=d)', '(?P=s)'
        lane = S + r'\.u32\[%d\]' % i
        half = r'\.u16\[%d\]' % (4 + i)
        out.append(r'[ \t]*' + t + r'\.u32 = \(' + s + r'\.u32\[%d\]&0x7FFFFFFF\);\n' % i)
        out.append(r'[ \t]*' + v + r'\.u8\[0\] = \(' + T + r'\.f32 != ' + T + r'\.f32\) \|\| \(' + T +
                   r'\.f32 > 65504\.0f\) \? 0xFF : \(\(' + lane + r'&0x7f800000\)>>23\);\n')
        out.append(r'[ \t]*' + T + r'\.u16 = ' + V + r'\.u8\[0\] != 0xFF \? \(\(' + lane + r'&0x7FE000\)>>13\) : 0x0;\n')
        out.append(r'[ \t]*' + d + half + ' = ' + V + r'\.u8\[0\] != 0xFF \? \(' + V + r'\.u8\[0\] > 0x70 \? \(\(\(' + V +
                   r'\.u8\[0\]-0x70\)<<10\)\+' + T + r'\.u16\) : \(0x71-' + V + r'\.u8\[0\] > 31 \? 0x0 : \(\(0x400\+' + T +
                   r'\.u16\)>>\(0x71-' + V + r'\.u8\[0\]\)\)\)\) : 0x7FFF;\n')
        out.append(r'[ \t]*' + D + half + r' \|= \(\(' + lane + r'&0x80000000\)>>16\);\n')
    return re.compile(r'(?m)^' + ''.join(out))


UNPACK, PACK = unpack_pattern(), pack_pattern()


def rewrite(text):
    """(new text, unpacks, packs). A site already behind the #if stays as it is."""
    n = [0, 0]

    def put(which, macro):
        def one(m):
            if m.string.endswith('#else  // half4\n', 0, m.start()):
                return m.group(0)
            if m['t'] == m['v'] or m['s'] in (m['t'], m['v']) or m['d'] in (m['t'], m['v']):
                return m.group(0)
            if which == 1 and m['s'] == m['d']:
                return m.group(0)  # the text would read lanes it has written
            n[which] += 1
            return '#if REX_HALF4_NEON  // half4\n\t%s(%s, %s);\n#else  // half4\n%s#endif  // half4\n' % (
                macro, m['d'], m['s'], m.group(0))
        return one
    text = UNPACK.sub(put(0, 'REX_UNPACK_HALF4'), text)
    text = PACK.sub(put(1, 'REX_PACK_HALF4_HIGH'), text)
    return text, n[0], n[1]


def one_file(path):
    raw = open(path, 'rb').read()
    if b'0x1C000) << 13' not in raw and b'&0x7FE000)>>13' not in raw:
        return 0, 0
    text = raw.decode('utf-8')
    crlf = '\r\n' in text
    new, u, p = rewrite(text.replace('\r\n', '\n'))
    if u or p:
        open(path, 'w', encoding='utf-8', newline='\r\n' if crlf else '\n').write(new)
    return u, p


def main():
    if os.environ.get('RENUT_HALF4_NEON') == '0':
        print('half4_neon: off (RENUT_HALF4_NEON=0)')
        return
    gen = sys.argv[sys.argv.index('--gen') + 1]
    pch = [p for p in sorted(glob.glob(os.path.join(gen, '*_pch.h')))]
    if len(pch) != 1:
        sys.exit('half4_neon: no pch header in ' + gen)
    p = open(pch[0], encoding='utf-8').read()
    if 'REX_HALF4_NEON' not in p:
        open(pch[0], 'w', encoding='utf-8', newline='\n').write(p + PCH)
    files = glob.glob(os.path.join(gen, '*_recomp.*.cpp')) + glob.glob(os.path.join(gen, 'hot', '*.h'))
    with cf.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one_file, files))
    print('half4_neon: %d unpacks and %d packs of four halves in the vector unit' % (sum(u for u, _ in got), sum(p for _, p in got)))


if __name__ == '__main__':
    main()
