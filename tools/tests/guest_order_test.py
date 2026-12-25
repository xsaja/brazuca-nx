#!/usr/bin/env python3
"""rex/ppc/guest_order.h and tools/guest_order.py (wc14-nx, 2026-12-24): the guest's compare-and-swaps with the 360's order.

1. Every order in which two cores can do their accesses, for the patterns the header names. A core may do two accesses to different
   places in either order unless something orders them (Arm's rules, all cores seeing a store at once): with the order on both sides
   the bad end is never reached; with it missing on either side it is.
2. The Switch's instructions, by devkitA64 with the generated pch's compare-and-swap and the pairs of rex/ppc/interlocked.h: before the
   header ldxr / stxr and no barrier; behind it stlxr and a dmb ish that no way out avoids, and otherwise the same instructions;
   dmb ishld for a look at a job.
3. The tool: a small text, a second run, and what it does not know. On the generated tree, if there is one: nothing left to do.
"""
import itertools
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
ROOT = re.sub(r'^/([a-z])/', lambda m: m[1].upper() + ':/', ROOT)
GXX = 'C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe'
bad = []


def check(name, ok, more=''):
    print(('ok    ' if ok else 'WRONG ') + name + ('' if ok else '  %s' % (more,)))
    if not ok:
        bad.append(name)


# ---- 1. two cores, two accesses each: ('W', place, value) or ('R', place, name); `kept`: the second waits for the first
def ends(a, a_kept, b, b_kept):
    """All (what was read) of every order of the four accesses."""
    out = set()
    for pa in [(0, 1)] if a_kept else [(0, 1), (1, 0)]:
        for pb in [(0, 1)] if b_kept else [(0, 1), (1, 0)]:
            for turn in set(itertools.permutations('aabb')):
                memory, read, at = {}, {}, {'a': 0, 'b': 0}
                for t in turn:
                    kind, place, x = (a[pa[at['a']]] if t == 'a' else b[pb[at['b']]])
                    at[t] += 1
                    if kind == 'W':
                        memory[place] = x
                    else:
                        read[x] = memory.get(place, 0)
                out.add(tuple(sorted(read.items())))
    return out


CASES = {
    # the pusher notes a job and looks for sleepers; the worker notes that it sleeps and looks for a job: both find nothing
    'a job queued beside a worker going to sleep': (
        [('W', 'job', 1), ('R', 'sleeper', 'pusher')], [('W', 'sleeper', 1), ('R', 'job', 'worker')], (('pusher', 0), ('worker', 0))),
    # link, then head; the taker's read of the link needs the head's value (always in order): the head new, the link old
    'a node put on a list': (
        [('W', 'link', 1), ('W', 'head', 1)], [('R', 'head', 'head'), ('R', 'link', 'link')], (('head', 1), ('link', 0))),
    # what the lock guards, then the lock given back; the next one takes it, then reads what it guards: the lock free, the old contents
    'a lock given back by an exchange': (
        [('W', 'kept', 1), ('W', 'free', 1)], [('R', 'free', 'free'), ('R', 'kept', 'kept')], (('free', 1), ('kept', 0))),
    # results, then "done"; the waiter reads "done", then the results: done, and the old results
    'a job done': (
        [('W', 'result', 1), ('W', 'done', 1)], [('R', 'done', 'done'), ('R', 'result', 'result')], (('done', 1), ('result', 0))),
}
for name, (a, b, end) in CASES.items():
    hit = {(x, y): end in ends(a, x, b, y) for x in (False, True) for y in (False, True)}
    check('%s: right with the order on both sides, wrong without it on either' % name,
          hit == {(False, False): True, (False, True): True, (True, False): True, (True, True): False}, hit)

# ---- 2. the Switch's instructions
PCH = ROOT + '/app/generated/renut_pch.h'
FRONT = '''#include <cstdint>
struct R { union { uint64_t u64; int64_t s64; uint32_t u32; int32_t s32; }; };
#define REX_RAW_ADDR(ea) (base + (uint32_t)(ea))
#define MARK(ea) ((void)(base[0x100000000ull + ((ea) >> 12)] = 0))
'''
CODE = '''
extern "C" bool NAME_cas64(uint64_t* p, int64_t e, uint64_t d) { return REX_GUEST_CAS(p, e, d); }
extern "C" bool NAME_cas32(uint32_t* p, int32_t e, uint32_t d) { return REX_GUEST_CAS(p, e, d); }
extern "C" void NAME_add(uint8_t* base, uint32_t ea, R& t, R& s, R& res) { REX_INTERLOCKED_ADD_NAME(t, s, res, ea, 1, MARK); }
extern "C" void NAME_sub(uint8_t* base, uint32_t ea, R& t, R& s, R& res) { REX_INTERLOCKED_ADD_NAME(t, s, res, ea, -1, MARK); }
extern "C" void NAME_sum(uint8_t* base, uint32_t ea, R& t, R& s, R& res) { REX_INTERLOCKED_ADD_NAME(t, s, res, ea, t.s64, MARK); }
extern "C" void NAME_set(uint8_t* base, uint32_t ea, R& t, R& s, R& res) { REX_INTERLOCKED_SET(t, res, ea, s.u32, MARK); }
'''
SEEN = '''
extern "C" uint64_t seen(const uint64_t* p, const uint64_t* q) { const uint64_t a = *p; REX_GUEST_SEEN(); return a + *q; }
'''
FORMS = ('cas64', 'cas32', 'add', 'sub', 'sum', 'set')
if os.path.exists(GXX) and os.path.exists(PCH):
    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, 'a.cpp'), os.path.join(d, 'a.s')
        pch = open(PCH, encoding='utf-8').read().replace('\r\n', '\n')
        block = pch[pch.index('// rexglue ports: guest compare-and-swap'):pch.index('// rexglue ports: guest fences')]  # its own form of it
        open(src, 'w').write(FRONT + block + '#include <rex/ppc/interlocked.h>\n#define REX_INTERLOCKED_ADD_plain REX_INTERLOCKED_ADD\n' +
                             CODE.replace('NAME', 'plain') + '#include <rex/ppc/guest_order.h>\n#define REX_INTERLOCKED_ADD_kept REX_INTERLOCKED_ADD_ORDERED\n' +
                             CODE.replace('NAME', 'kept') + SEEN)
        r = subprocess.run([GXX, '-O2', '-w', '-std=c++23', '-march=armv8-a+crc+simd', '-mtune=cortex-a57', '-D__SWITCH__', '-S',
                            '-I' + ROOT + '/sdk/include', src, '-o', out], capture_output=True, text=True)
        check('devkitA64 compiles it with the generated form of the compare-and-swap', r.returncode == 0, r.stderr[:900])
        if r.returncode == 0:
            text = open(out).read()

            def ops(name):
                body = re.search(r'^%s:\n(.*?)^\t\.size' % name, text, re.M | re.S)[1]
                body = re.sub(r'^(\d+:)\t', r'\1\n\t', body, flags=re.M)  # an asm's own label stands in front of its instruction
                return [re.sub(r'\s+', ' ', l.strip()) for l in body.split('\n') if re.match(r'^(\t(?!\.)|(?:\.L\w+|\d+):)', l) and not l.strip().startswith('//')]

            def without(o):  # registers and labels aside: what is done, in which order
                return sorted(x.split()[0].replace('stlxr', 'stxr') for x in o if x != 'dmb ish' and not x.endswith(':'))

            for n in FORMS:
                p, o = ops('plain_' + n), ops('kept_' + n)
                check(n + ', the form before: ldxr / stxr and no barrier', sum(x.startswith('ldxr') for x in p) == 1
                      and sum(x.startswith('stxr') for x in p) == 1 and not any(x.startswith('dmb') for x in p), p)
                at = [i for i, x in enumerate(o) if x == 'dmb ish']
                jumps = [re.search(r'(\.L\w+|\d+b)$', x)[1] for x in o if re.match(r'(b|b\.\w+|cbn?z) ', x)]
                check(n + ', ordered: stlxr, and one dmb ish that every way out passes',
                      sum(x.startswith('stlxr') for x in o) == 1 and not any(x.startswith('stxr') for x in o) and len(at) == 1
                      and at[0] > max(i for i, x in enumerate(o) if x.startswith('stlxr')) and 'ret' not in o[:at[0]]
                      and all(o.index(j.rstrip('b') + ':') <= at[0] for j in jumps), o)
                check(n + ': the same instructions otherwise', without(p) == without(o), (p, o))
            s = ops('seen')
            check('seen: dmb ishld between the two loads', [x.split()[0] for x in s if x.startswith(('ldr', 'dmb'))] == ['ldr', 'dmb', 'ldr'] and 'dmb ishld' in s, s)
else:
    print('no devkitA64 or no generated tree: the instructions are not looked at')

# ---- 3. the tool
sys.path.insert(0, ROOT + '/tools')
import guest_order as G  # noqa: E402

BODY = '''DEFINE_REX_FUNC(sub_%s) {
	REX_FUNC_PROLOGUE();
	reserved.u32 = *(uint32_t*)REX_RAW_ADDR(ea);
	cr0.eq = REX_GUEST_CAS_C(ea, reinterpret_cast<uint32_t*>(REX_RAW_ADDR(ea)), reserved.s32, __builtin_bswap32(l_r4.s32));
#if defined(REX_INTERLOCKED)
	REX_INTERLOCKED_ADD(r11, ctx.r10, reserved, r31.u32, -1, REX_CARD);
#else  // (tools/interlocked.py)
	REX_INTERLOCKED_SET(r11, reserved, r31.u32, r30.u32, REX_CARD);
}
'''
LOOK = '''static inline void inl_sub_823F9E68(PPCContext& __restrict REX_CTX_NAME, uint8_t* base) {
	// ld r11,0(r11)
	r11.u64 = REX_LOAD_D_U64(r11.u32, 0);
	// lwz r10,8(r3)
	ctx.r10.u64 = REX_LOAD_D_U32(ctx.r3.u32, 8);
	// rldicl r11,r11,32,32
	r11.u64 = __builtin_rotateleft64(r11.u64, 32) & 0xFFFFFFFF;
}
'''
text = BODY % '823FA580' + LOOK + BODY % '8240B648' + BODY % '837B59A0'
lines, tally = text.split('\n'), []
n = G.rewrite(lines, 'a sample', tally)
old, new = 'REX_INTERLOCKED_ADD(', 'REX_INTERLOCKED_ADD_ORDERED('
parts = text.split(old)
check("the library's and the ring's sums and looks change on their own lines, the rest does not",
      n == 3 and '\n'.join(lines) == (parts[0] + new + parts[1] + old + parts[2] + new + parts[3]).replace(
          'REX_LOAD_D_U64(r11.u32, 0);', 'REX_LOAD_D_U64(r11.u32, 0); REX_GUEST_SEEN();'), '\n'.join(lines))
check('a second run changes nothing', G.rewrite(list(lines), 'a sample', []) == 0)
NO_LOOP = '\n'.join(l for l in (BODY % '823FA580').split('\n') if 'REX_GUEST_CAS' not in l and 'REX_INTERLOCKED_' not in l)
for what, sample in (('a pair in another form', (BODY % '823FA580').replace('-1, REX_CARD', '-1')),
                     ('a body without its look', LOOK.replace(', 32) & 0xFFFFFFFF', ', 16)')),
                     ('a function of the list without its loop', NO_LOOP),
                     ('a function of the library that is not in the list', BODY % '823FA848')):
    try:
        G.rewrite(sample.split('\n'), 'a sample', [])
        check('stops at ' + what, False)
    except SystemExit:
        check('stops at ' + what, True)
if os.path.exists(PCH):
    r = subprocess.run([sys.executable, '-E', ROOT + '/tools/guest_order.py', '--gen', ROOT + '/app/generated', '--check'], capture_output=True, text=True)
    check('the generated tree is done', r.returncode == 0, r.stdout + r.stderr)
print('FAILED: %d' % len(bad) if bad else 'OK')
sys.exit(1 if bad else 0)
