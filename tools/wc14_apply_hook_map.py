#!/usr/bin/env python3
"""wc14-nx (2026-12-06): moves Renut's Direct3D hooks (app/src/renut_engine/gpu/d3d/hooks) from Beautiful Katamari's
addresses (XDK 2.0.5632) to this game's (XDK 2.0.21250), from the maps of tools/wc14_hook_map (README.md there; the scripts beside them made them):
  state_map.tsv  file, line, old, new, name, evidence: the 222 state getters / setters, from the game's state tables
                 (render 0x83BC4150, sampler 0x83BC4610: records {getter, setter, default}).
  manual.tsv     name, address, evidence: the others, each placed by size, the device fields it touches and its calls.
A bound hook whose name is in neither becomes BANJO_RENUT_UNHOOKED_*: its handler compiles, nothing is registered.
Lines already UNHOOKED keep Katamari's address (registered nowhere). Prints what it changed; --check changes nothing.

  python -I tools/wc14_apply_hook_map.py [--check]
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPS = os.path.join(ROOT, 'tools', 'wc14_hook_map')
HOOKS = os.path.join(ROOT, 'app', 'src', 'renut_engine', 'gpu', 'd3d', 'hooks')
# The raw hooks (no name in their line): Katamari's address -> this game's, with the evidence.
RAW = {'824EFBC8': ('824581E8', 'D3DDevice_BeginTiling: st TileCount 0x3344; r4 flags, r5 count, r6 rects, r7 colour, '
                                'f1 Z, r9 stencil as read here; calls ClearF'),
       '824F0150': ('82458558', 'D3DDevice_EndTiling: calls Resolve 82467568; the game calls it at 83628BB8')}
CR = chr(13)
LINE = re.compile(r'^(BANJO_RENUT_(?:UNHOOKED_)?HOOK(?:_SHARED|_RAW|_RAW_SHARED)?)\((sub_([0-9A-F]{8}))(.*)$')


def main():
    check = '--check' in sys.argv
    by_line = {}
    for l in open(os.path.join(MAPS, 'state_map.tsv')):
        f, ln, old, new, name, ev = l.rstrip('\n').split('\t')
        by_line[(f, int(ln))] = (old, new, name, ev)
    by_name = {}
    for l in open(os.path.join(MAPS, 'manual.tsv')):
        if l.strip() and not l.startswith('#'):
            name, addr, ev = l.rstrip('\n').split('\t')[:3]
            by_name[name] = (addr, ev)
    moved = unhooked = 0
    for path in sorted(glob.glob(os.path.join(HOOKS, '*.cpp'))):
        f = os.path.basename(path)
        lines = open(path, encoding='utf-8').read().split('\n')
        for i, l in enumerate(lines):
            cr = CR if l.endswith(CR) else ''
            l = l[:-1] if cr else l
            m = LINE.match(l)
            if not m or 'UNHOOKED' in m.group(1) or 'wc14-nx:' in l:  # already moved: run it again safely
                continue
            macro, sub, old, rest = m.groups()
            if (f, i + 1) in by_line:
                o, new, name, ev = by_line[(f, i + 1)]
                assert o == sub, (f, i + 1, o, sub)
                note = 'wc14-nx: %s' % ev
            elif macro.endswith('_RAW') and old in RAW:
                new, note = RAW[old][0], 'wc14-nx: ' + RAW[old][1]
            else:
                c = re.search(r'//\s*(\S+)', rest)
                name = c.group(1) if c else None
                if name not in by_name:
                    lines[i] = macro.replace('BANJO_RENUT_', 'BANJO_RENUT_UNHOOKED_') + '(' + sub + rest + \
                        '  // wc14-nx: not hooked (no such function in this game; tools/wc14_hook_map/manual.tsv)' + cr
                    unhooked += 1
                    print('unhooked %s:%d %s' % (f, i + 1, name))
                    continue
                new, ev = by_name[name]
                note = 'wc14-nx: ' + ev
            lines[i] = '%s(sub_%s%s  // %s (Katamari sub_%s)%s' % (macro, new, rest, note, old, cr)
            moved += 1
        if not check:
            open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
    print('%d hooks moved, %d unhooked%s' % (moved, unhooked, ' (check only)' if check else ''))


if __name__ == '__main__':
    main()
