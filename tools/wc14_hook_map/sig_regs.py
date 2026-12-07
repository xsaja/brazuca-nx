#!/usr/bin/env python3
"""wc14-nx (2026-12-06): each registered Renut hook's C++ signature against the argument registers this game's function
reads at its entry (tools/arg_regs_compare.py's entry_reads: r3-r10 / f1-f13 read before written, up to the first
call or branch out). Katamari's generated tree, which arg_regs_compare.py compares with, is not on this machine.

HostToGuestFunction gives integer and pointer parameters r3, r4 ... and float ones f1, f2 ... in order.
  MISSING  a register the hook takes that the function never reads at entry: an argument LTCG dropped here
           (the hook then reads whatever the caller left), or one read only after a call or branch (check by hand).
  EXTRA    a register the function reads that the hook does not take: an argument added at this XDK.

  python -I tools/wc14_hook_map/sig_regs.py [--all]
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from renut_sigmatch import load_tree  # noqa: E402
import reg_liveness as rl  # noqa: E402
from arg_regs_compare import entry_reads  # noqa: E402

HOOKS = os.path.join(ROOT, 'app', 'src', 'renut_engine', 'gpu', 'd3d', 'hooks')
LINE = re.compile(r'^BANJO_RENUT_HOOK\((sub_([0-9A-F]{8})),\s*(\w+)\)')
FLOAT = re.compile(r'^\s*(?:const\s+)?(?:float|double|f32|f64)\b')


def signatures(text):
    sigs = {}
    for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(([^()]*)\)\s*(?:noexcept\s*)?\{', text):
        name, params = m.group(1), m.group(2).strip()
        if name in ('if', 'for', 'while', 'switch', 'return'):
            continue
        sigs.setdefault(name, [] if params in ('', 'void') else [p.strip() for p in params.split(',')])
    return sigs


def main():
    show_all = '--all' in sys.argv
    T = load_tree(os.path.join(ROOT, 'app', 'generated'))
    text = ''
    for f in sorted(os.listdir(HOOKS)):
        if f.endswith('.cpp'):
            text += open(os.path.join(HOOKS, f), encoding='utf-8').read() + '\n'
    sigs = signatures(text)
    same = diff = unknown = 0
    for line in text.split('\n'):
        m = LINE.match(line)
        if not m:
            continue
        sub, addr, fn = m.groups()
        comment = line.split('//', 1)[1].strip().split()[0] if '//' in line else fn
        if fn not in sigs or sub not in T:
            unknown += 1
            print(f'?        {comment:44} {addr} {fn}: no signature or no function')
            continue
        r = f = 0
        regs = 0
        for p in sigs[fn]:
            if FLOAT.match(p):
                regs |= rl.F(1 + f); f += 1
            else:
                regs |= rl.R(3 + r); r += 1
        reads = entry_reads(T[sub][4])
        missing, extra = regs & ~reads, reads & ~regs
        if not missing and not extra:
            same += 1
            if show_all:
                print(f'same     {comment:44} {addr}: {" ".join(rl.reg_names(regs)) or "-"}')
            continue
        diff += 1
        print(f'{"MISSING" if missing else "EXTRA":8} {comment:44} {addr}: hook {" ".join(rl.reg_names(regs)) or "-"}'
              f' | reads {" ".join(rl.reg_names(reads)) or "-"}')
    print(f'# {same} agree, {diff} differ, {unknown} unknown', file=sys.stderr)


if __name__ == '__main__':
    main()
