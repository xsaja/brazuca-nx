#!/usr/bin/env python3
"""rex/ppc/list_pop.h (wc14-nx, 2026-12-23): the Switch code of the pop, and on the PC why a compare is not enough.

1. With devkitA64: ListPop is ldaxr; ...; ldr; stxr, the next read once in between with the head's value in its address, and
   nothing else touches memory.
2. With clang on the PC: threads that pop a node, write into it and push it back. With the compare the head becomes garbage;
   with a store that fails after any write to the head (a count beside it: what the exclusives do) it never does.
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
bad = []


def check(name, ok, more=''):
    print(('ok    ' if ok else 'WRONG ') + name + ('' if ok else '  %s' % (more,)))
    if not ok:
        bad.append(name)


GXX = 'C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe'
CLANG = 'C:/Program Files/LLVM/bin/clang++.exe'
SWITCH = '''#include <rex/ppc/list_pop.h>
extern "C" bool pop(uint32_t* h, uint32_t e, const uint32_t* n, uint32_t* x) { return rex::ppc::ListPop(h, e, n, x); }
'''
PC = r'''
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <thread>
#include <vector>
// Eight nodes; index 1..8, 0 = empty. A node's first word is its link while it is on the list and data while it is out.
static std::atomic<uint32_t> link_[9];
static std::atomic<uint64_t> head;  // low half: the index; high half: writes so far (only looked at with kReserve)
static std::atomic<bool> broken, stop;
template <bool kReserve> static uint32_t Pop() {
  for (;;) {
    uint64_t h = head.load();
    const uint32_t i = (uint32_t)h;
    if (!i) return 0;
    if (i > 8) { broken = true; stop = true; return 0; }
    const uint32_t next = link_[i].load();
    uint64_t want = kReserve ? h : ((head.load() >> 32 << 32) | i);
    if (head.compare_exchange_strong(want, ((want >> 32) + 1) << 32 | next)) return i;
  }
}
static void Push(uint32_t i) {
  uint64_t h = head.load();
  do link_[i] = (uint32_t)h; while (!head.compare_exchange_weak(h, ((h >> 32) + 1) << 32 | i));
}
template <bool kReserve> static bool Run(int ms) {
  broken = false; stop = false; head = 0;
  for (uint32_t i = 1; i <= 8; ++i) Push(i);
  std::vector<std::thread> t;
  for (int k = 0; k < 4; ++k) t.emplace_back([] {
    while (!stop) if (uint32_t i = Pop<kReserve>()) { link_[i] = 0x00740800; Push(i); }
  });
  const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);
  while (!stop && std::chrono::steady_clock::now() < end) std::this_thread::sleep_for(std::chrono::milliseconds(1));
  stop = true;
  for (auto& x : t) x.join();
  return broken;
}
int main() { const bool a = Run<false>(5000), b = Run<true>(5000); printf("%d %d\n", a, b); }
'''
with tempfile.TemporaryDirectory() as d:
    if os.path.exists(GXX):
        src, out = os.path.join(d, 'a.cpp'), os.path.join(d, 'a.s')
        open(src, 'w').write(SWITCH)
        r = subprocess.run([GXX, '-O2', '-std=c++20', '-march=armv8-a+crc', '-S', '-I', os.path.join(ROOT, 'sdk', 'include'), src, '-o', out],
                           capture_output=True, text=True)
        check('devkitA64 compiles it', r.returncode == 0, r.stderr[:600])
        if r.returncode == 0:
            code = [re.sub(r'\s+', ' ', l.strip()) for l in open(out) if re.match(r'^\t(?!\.)', l) and not l.strip().startswith('//')]
            ops = [c.split()[0] for c in code]
            i, j = ops.index('ldaxr'), ops.index('stxr')
            print('      ' + '; '.join(code[i:j + 1]))
            check('one read between the exclusives', ops[i:j + 1] == ['ldaxr', 'eor', 'mov', 'mov', 'cbnz', 'ldr', 'stxr'], ops)
            check('its address takes the head in', bool(re.match(r'ldr w\d+, \[x\d+, w\d+, uxtw\]', code[j - 1])) and
                  re.findall(r'w\d+', code[i])[0] in code[j - 1], code[j - 1])
    if os.path.exists(CLANG):
        src, exe = os.path.join(d, 'b.cpp'), os.path.join(d, 'b.exe')
        open(src, 'w').write(PC)
        r = subprocess.run([CLANG, '-O2', '-std=c++20', src, '-o', exe], capture_output=True, text=True)
        check('clang compiles the model', r.returncode == 0, r.stderr[:600])
        if r.returncode == 0:
            a, b = subprocess.run([exe], capture_output=True, text=True).stdout.split()
            check('with the compare the list breaks', a == '1')
            check('with the reservation it does not', b == '0')
print('FAIL: ' + ', '.join(bad) if bad else 'PASS')
sys.exit(bool(bad))
