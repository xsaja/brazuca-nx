#!/usr/bin/env python3
"""wc14-nx (2026-12-22): rex/ppc/half_vec.h (through simde's NEON) against the generator's own text of vupkd3d128 / vpkd3d128
FLOAT16_4, taken from app/generated: every half (65,536) in every lane, every float (2^32) in the pack; and tools/half4_neon.py's
rewrite of that text (found, both forms kept, a second run changes nothing). py -E tools/tests/half4_neon_test.py
"""
import glob, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
sys.path.insert(0, ROOT + '/tools')
import half4_neon as H
CLANG = os.environ.get('CLANGXX') or 'C:/Program Files/LLVM/bin/clang++.exe'
um = pm = None
sites = [0, 0]
for f in glob.glob(ROOT + '/app/generated/renut_recomp.*.cpp') + glob.glob(ROOT + '/app/generated/hot/*.h'):
    raw = open(f, 'rb').read()
    if b'0x1C000) << 13' not in raw and b'&0x7FE000)>>13' not in raw:
        continue
    t = raw.decode('utf-8').replace('\r\n', '\n')
    um, pm = H.UNPACK.search(t) or um, H.PACK.search(t) or pm
    new, u, p = H.rewrite(t)
    sites[0] += u; sites[1] += p
    if '0x1C000) << 13' in re.sub(r'#else  // half4\n.*?#endif  // half4\n', '', new, flags=re.S):
        print('note: other 0x1C000 text left in', os.path.basename(f))
    again = H.rewrite(new)
    assert again == (new, 0, 0), 'a second run changes ' + f
    back = re.sub(r'#if REX_HALF4_NEON  // half4\n.*?#else  // half4\n(.*?)#endif  // half4\n', r'\1', new, flags=re.S)
    assert back == t or '// half4' in t, 'the generator\'s text changed in ' + f
print('sites: %d unpacks, %d packs' % tuple(sites))
assert um and pm
fix = lambda m: re.sub(r'\b%s\b' % re.escape(m['d']), 'D', re.sub(r'\b%s\b' % re.escape(m['s']), 'S', m.group(0).replace(m['t'] + '.', 'temp.').replace(m['v'] + '.', 'vTemp.')))
SRC = r'''
#define SIMDE_ARM_NEON_A32V7_ENABLE_NATIVE_ALIASES
#include <simde/arm/neon.h>
#include <cstdio>
#include <cstring>
#include <thread>
#include <atomic>
#include <vector>
#define REX_HALF4_NEON_TEST
#include "rex/ppc/half_vec.h"
union V { uint8_t u8[16]; uint16_t u16[8]; uint32_t u32[4]; float f32[4]; };
union T { uint32_t u32; uint16_t u16; uint8_t u8; float f32; };
static void U(V& D, const V& S) { T temp; V vTemp; (void)vTemp;
%s}
static void P(V& D, const V& S) { T temp; V vTemp;
%s}
int main() {
  std::atomic<uint64_t> bad{0};
  for (uint32_t h = 0; h < 65536; ++h) {
    V s, a, b; for (int i = 0; i < 8; ++i) s.u16[i] = uint16_t(h * (2 * i + 1) + i * 77);
    U(a, s); REX_UNPACK_HALF4(b, s);
    if (std::memcmp(&a, &b, 16)) if (bad++ < 3) std::printf("unpack %%04X: %%08X %%08X\n", s.u16[0], a.u32[0], b.u32[0]);
  }
  std::vector<std::thread> t;
  for (uint32_t k = 0; k < 8; ++k) t.emplace_back([&, k] {
    for (uint64_t i = uint64_t(k) << 27; i < uint64_t(k + 1) << 27; ++i) {
      V s, a, b; for (int j = 0; j < 4; ++j) s.u32[j] = uint32_t(i * 4 + ((j + i) & 3)), a.u32[j] = b.u32[j] = 0x5A5A5A5A;
      P(a, s); REX_PACK_HALF4_HIGH(b, s);
      if (std::memcmp(&a, &b, 16)) if (bad++ < 6) std::printf("pack %%08X: %%04X %%04X\n", s.u32[0], a.u16[4], b.u16[4]);
    }
  });
  for (auto& x : t) x.join();
  std::printf("%%s (%%llu different)\n", bad ? "FAILED" : "OK", (unsigned long long)bad.load());
  return bad != 0;
}
''' % (fix(um), fix(pm))
with tempfile.TemporaryDirectory() as tmp:
    open(tmp + '/t.cpp', 'w').write(SRC)
    r = subprocess.run([CLANG, '-std=c++20', '-O2', '-w', '-march=haswell', '-fno-strict-aliasing', '-I' + ROOT + '/sdk/include', '-I' + ROOT + '/sdk/thirdparty/simde', tmp + '/t.cpp', '-o', tmp + '/t.exe'], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[:3000])
    r = subprocess.run([tmp + '/t.exe'], capture_output=True, text=True)
    print(r.stdout)
    sys.exit(r.returncode)
