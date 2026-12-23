#!/usr/bin/env python3
"""wc14-nx (2026-12-08, wc14_cpu_reads_resolves; docs/wc14-reference-fixes.md): a call at the entry of three generated
functions, before their body, to wc14_before_gpu_read (app/src/renut_engine/gpu/d3d/hooks/draw.cpp).

The game reads on the CPU what it resolved on the GPU in its memcpy (sub_824318B0), XGUntileSurface (sub_82430098) and
the crowd's pixel sampler (sub_82FDDA58). A hook would do (rex/hook.h), but the memcpy is called directly from 5,300
places in 415 generated files (tools/direct_calls.py makes calls to an unhooked function direct): hooking it would
rebuild nearly all of them. The call inside the body rebuilds one file each, and every way in (direct, indirect, an
inlined copy made after this step) passes it.

The call is put right after REX_FUNC_PROLOGUE(), before the function's locals copy any register, and reads the guest
registers from ctx. One marker comment per call: a second run changes nothing. Run last by tools/post_codegen.py.

THE JOB WATCHDOG (2026-12-23): sub_823F9F90 keeps the game's handler (sub_82F7E908) for waits of the job library that pass
8.0 s. Its answer "no" ends the wait with the job still pending (sub_823FE2A0) or drops the job that found a full queue
(sub_823FD1E8). At the start the main thread then went on without the allocator table that the job
SecondInitGameComponent fills, and called address 0 (lr 826EB808 or 8238E070): seen on a loaded PC. The store keeps 0 now,
"no handler", which the library has a path for (sub_831DCBB0 stores it too): a wait lasts until its job is done. In the
function and in every inlined copy of it.

  python tools/wc14_entry_hooks.py [--gen <generated folder>] [--check]
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, 'app', 'generated')
MARK = '// wc14_entry_hooks.py'
DECL = ('extern "C" void wc14_before_gpu_read(uint32_t kind, uint32_t a, uint32_t b, uint32_t c, uint32_t d);  '
        + MARK)
# address -> the call's arguments (render/draw.cpp's ReadBackResolvesForCpu and wc14_before_gpu_read say what they are)
HOOKS = {
    '824318B0': '0, ctx.r4.u32, ctx.r5.u32, 0, 0',                     # memcpy(r3 dest, r4 source, r5 length)
    '82430098': '1, ctx.r6.u32, ctx.r7.u32, ctx.r8.u32, ctx.r10.u32',  # XGUntileSurface: r6 source, r7 x r8, r10 pitch
    '82FDDA58': '2, ctx.r4.u32, 0, 0, 0',                              # the crowd sampler: r4 the surface record
}

WATCHDOG = re.compile(r'^(\tREX_STORE_D_U32\w*\(r11\.u32, -25772, )ctx\.r3\.u32\);$', re.M)
WATCHDOG_DONE = re.compile(r'^\tREX_STORE_D_U32\w*\(r11\.u32, -25772, 0u\);  ' + re.escape(MARK) + '$', re.M)


def drop_watchdog(files, check):
    """Returns (stores in place, files changed). Exact text of the setter's one store; the count is checked by main."""
    stores = changed = 0
    for path in files:
        raw = open(path, encoding='utf-8', newline='').read()
        if '-25772, ' not in raw:
            continue
        text = raw.replace('\r\n', '\n')
        new, n = WATCHDOG.subn(lambda m: m.group(1) + '0u);  ' + MARK, text)
        # one store for each body: the function's and its inlined copies'
        bodies = len(re.findall(r'^(?:DEFINE_REX_FUNC\(sub_823F9F90\)|static inline void inl_sub_823F9F90\().*\{$', new, re.M))
        if len(WATCHDOG_DONE.findall(new)) != bodies:
            sys.exit('wc14_entry_hooks: %s: the job watchdog setter is not in its known form' % path)
        stores += bodies
        if n:
            changed += 1
            if not check:
                open(path, 'w', encoding='utf-8', newline='').write(new.replace('\n', '\r\n') if '\r\n' in raw else new)
    return stores, changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', default=GEN)
    ap.add_argument('--check', action='store_true', help='only report; exit 1 if a call is missing')
    args = ap.parse_args()
    files = sorted(glob.glob(os.path.join(args.gen, '*_recomp.*.cpp')))
    found = {}
    changed = 0
    for path in files:
        raw = open(path, encoding='utf-8', newline='').read()
        if not any('DEFINE_REX_FUNC(sub_%s) {' % a in raw for a in HOOKS):
            continue
        nl = '\r\n' if '\r\n' in raw else '\n'
        lines = raw.replace('\r\n', '\n').split('\n')
        out = []
        touched = False
        i = 0
        while i < len(lines):
            line = lines[i]
            m = re.match(r'^DEFINE_REX_FUNC\(sub_([0-9A-F]{8})\) \{$', line)
            if not m or m.group(1) not in HOOKS:
                out.append(line)
                i += 1
                continue
            addr = m.group(1)
            if i + 1 >= len(lines) or lines[i + 1].strip() != 'REX_FUNC_PROLOGUE();':
                sys.exit('wc14_entry_hooks: sub_%s in %s does not start with REX_FUNC_PROLOGUE()' % (addr, path))
            # The memcpy runs very often: the call only for a source in a physical view (heap memory is below
            # 0x7F000000; wc14_before_gpu_read would leave it at once too).
            guard = 'if (ctx.r4.u32 >= 0x7F000000u) ' if addr == '824318B0' else ''
            call = '\t%swc14_before_gpu_read(%s);  %s' % (guard, HOOKS[addr], MARK)
            out += [line, lines[i + 1]]
            i += 2
            # a later step puts its own line in between (REX_CARD_RUN_DECL_G, gen_card_runs.py)
            if i + 1 < len(lines) and MARK not in lines[i] and MARK in lines[i + 1]:
                out.append(lines[i])
                i += 1
            if i < len(lines) and MARK in lines[i]:
                if lines[i] != call:  # an older form of the call: replaced
                    lines[i] = call
                    touched = True
                out.append(lines[i])
                i += 1
            else:
                out.append(call)
                touched = True
            found[addr] = path
        if not any(MARK in l and l.startswith('extern "C"') for l in out):
            first = next(k for k, l in enumerate(out) if l.startswith('DEFINE_REX_FUNC('))
            out.insert(first, DECL)
            touched = True
        if touched:
            changed += 1
            if not args.check:
                open(path, 'w', encoding='utf-8', newline='').write(nl.join(out))
    stores, n = drop_watchdog(files, args.check)
    changed += n
    if not stores:
        sys.exit('wc14_entry_hooks: the job watchdog setter sub_823F9F90 not found in %s' % args.gen)
    missing = sorted(set(HOOKS) - set(found))
    for addr in missing:
        print('wc14_entry_hooks: sub_%s not found in %s' % (addr, args.gen))
    if args.check:
        print('wc14_entry_hooks: %d file(s) would change' % changed)
        sys.exit(1 if changed or missing else 0)
    print('wc14_entry_hooks: %d call(s) and %d watchdog store(s) in place, %d file(s) changed'
          % (len(found), stores, changed))
    if missing:
        sys.exit(1)


if __name__ == '__main__':
    main()
