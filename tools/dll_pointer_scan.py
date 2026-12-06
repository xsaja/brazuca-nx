#!/usr/bin/env python3
"""wc14-nx (2026-12-06): pointer_fixpoint's first steps for a DLL module (a [[modules]] entry), whose functions only a
data pointer reaches.

tools/pointer_fixpoint.py works on default.xex: its constants (image base, app/generated, overrides.toml) and its scratch
codegen (default.xex as the entrypoint) are the main module's. The game's DLLs (powdllzf.xex.dll,
FootballCompEngzf.xex.dll) have the same need: the vk5input run stopped at a call through a pointer to 0x89798E40, code
of powdllzf in an unclaimed gap. This tool reuses pointer_fixpoint's rules on one DLL:

  1. find_gaps.py on the module's generated folder -> the unclaimed gaps;
  2. every 4-aligned word of the module's image outside its code range, and every address its code builds with
     lis/addi (or ori), whose value lands in a gap is a candidate (pointer_fixpoint.pointer_candidates);
  3. kept only when it is the gap's first word, the word before it ends a function (blr, bctr, an unconditional b),
     the candidate itself is not padding (0) or an invalid word, and its first instructions do not read r0, r11 or r12
     before writing them (a fragment, not a function, as gap_classify's check).

It has no scratch codegen: the codegen run that follows is the check (an unresolved branch or a function that does
not fit stops it). Prints the [functions] lines for the module's config (app/config/dll_*.toml), with the evidence.

  python tools/dll_pointer_scan.py --gen app/generated_powdll --image out/renut_image.powdllzf.xex.bin --base 0x89700000
"""
import argparse
import os
import re
import struct
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)

pf = {'__name__': 'pf', '__file__': os.path.join(TOOLS, 'pointer_fixpoint.py')}
exec(compile(open(os.path.join(TOOLS, 'pointer_fixpoint.py')).read(), 'pf', 'exec'), pf)


def code_range(gen):
    text = open(os.path.join(gen, 'renut_pch.h'), errors='replace').read()
    base = int(re.search(r'REX_CODE_BASE\s+0x([0-9A-Fa-f]+)', text).group(1), 16)
    size = int(re.search(r'REX_CODE_SIZE\s+0x([0-9A-Fa-f]+)', text).group(1), 16)
    return base, base + size


def gaps_of(gen, scratch):
    os.makedirs(scratch, exist_ok=True)
    report, toml = os.path.join(scratch, 'gaps.txt'), os.path.join(scratch, 'gaps.toml')
    subprocess.run([sys.executable, os.path.join(TOOLS, 'find_gaps.py'), '--gen', gen, '--report', report,
                    '--toml', toml], capture_output=True, check=True)
    gaps = []
    for line in open(toml):
        m = re.match(r'"(0x[0-9A-F]+)" = \{ \}\s*#\s*(\d+) bytes', line)
        if m:
            gaps.append((int(m.group(1), 16), int(m.group(2))))
    return sorted(gaps)


def ends_function(w):
    op = w >> 26
    if op == 18 and not w & 1:  # b / ba (not bl)
        return True
    if op == 19 and (w >> 1) & 0x3FF in (16, 528) and not w & 1 and (w >> 21) & 0x14 == 0x14:  # blr / bctr, always
        return True
    return False


def reads_undefined(image, base, addr, count=6):
    """True when one of the first instructions reads r0, r11 or r12 before writing it (D-form loads, stores and
    arithmetic by their rA; mr/or by rS and rB): a fragment of another function, not an entry."""
    written = set()
    for k in range(count):
        w = struct.unpack_from('>I', image, addr - base + 4 * k)[0]
        op, rt, ra, rb = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
        reads, writes = set(), set()
        if op in (14, 15):  # addi / addis: rA 0 means the constant 0
            reads, writes = ({ra} if ra else set()), {rt}
        elif op in (32, 34, 40, 42, 48, 50):  # lwz lbz lhz lha lfs lfd
            reads, writes = ({ra} if ra else set()), ({rt} if op < 48 else set())
        elif op in (36, 38, 44, 52, 54):  # stw stb sth stfs stfd
            reads = ({rt} if op < 52 else set()) | ({ra} if ra else set())
        elif op == 37:  # stwu
            reads, writes = {rt, ra}, {ra}
        elif op == 31 and (w >> 1) & 0x3FF == 444:  # or (mr): rA = rS | rB
            reads, writes = {rt, rb}, {ra}
        elif op == 31 and (w >> 1) & 0x3FF == 339 and ((rb << 5) | ra) == 8:  # mflr rD
            writes = {rt}
        elif op in (18, 19):
            break
        if (reads - written) & {0, 11, 12}:
            return True
        written |= writes
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', required=True)
    ap.add_argument('--image', required=True)
    ap.add_argument('--base', required=True)
    ap.add_argument('--scratch', default=None)
    a = ap.parse_args()
    base = int(a.base, 16)
    image = open(a.image, 'rb').read()
    lo, hi = code_range(a.gen)
    pf['IMAGE_BASE'] = base
    pf['CODE_LO'], pf['CODE_HI'] = lo, hi
    scratch = a.scratch or os.path.join(ROOT, 'out', 'dllscan', os.path.basename(os.path.normpath(a.gen)))
    gaps = gaps_of(a.gen, scratch)
    found = pf['pointer_candidates'](image, gaps, lo, hi)
    gap_starts = {g for g, _ in gaps}
    accepted, rejected = [], {}
    for v in sorted(found):
        left, refs = found[v]
        why = None
        w = struct.unpack_from('>I', image, v - base)[0]
        if v not in gap_starts:
            why = 'inside its gap'
        elif not ends_function(struct.unpack_from('>I', image, v - base - 4)[0]):
            why = 'the word before does not end a function'
        elif w == 0 or w >> 26 == 0:
            why = 'padding or an invalid word'
        elif reads_undefined(image, base, v):
            why = 'fragment (reads r0/r11/r12 first)'
        if why:
            rejected[why] = rejected.get(why, 0) + 1
        else:
            accepted.append((v, left, refs))
    print(f'# {len(gaps)} gaps, {len(found)} candidates, {len(accepted)} accepted, rejected {rejected}',
          file=sys.stderr)
    for v, left, refs in accepted:
        how = 'built at' if lo <= refs[0] < hi else 'pointer at'
        more = f' (+{len(refs) - 1})' if len(refs) > 1 else ''
        print(f'"0x{v:08X}" = {{ }}  # dll_pointer_scan: {how} 0x{refs[0]:08X}{more}, gap of {left} bytes')


if __name__ == '__main__':
    main()
