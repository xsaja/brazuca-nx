#!/usr/bin/env python3
"""wc14-nx (2026-12-23): sub_82950D78 with the early end of tools/newton_exit.py against the generated original, on the PC, bit
for bit: every byte both may touch but the scratch under the stack pointer, and the registers a caller may read. Curves as the
game makes them, and curves of random bits (NaNs, infinities, denormals, flat and vertical ones). Any count from 0 to 40.
Twice: vmaddfp as the PC makes it and as one fused operation (the Switch's). Also prints how many rounds each one runs.
Run: py -E tools/tests/newton_exit_test.py   (needs out/tu1_analysis/tu1_image.bin for the function's constants)
"""
import concurrent.futures as cf, glob, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
sys.path.insert(0, ROOT + '/tools')
import newton_exit

CLANG = os.environ.get('CLANGXX') or 'C:/Program Files/LLVM/bin/clang++.exe'


def original():
    for f in glob.glob(ROOT + '/app/generated/renut_recomp.*.cpp'):
        b = open(f, 'rb').read()
        if b'DEFINE_REX_FUNC(sub_82950D78)' in b:
            s = b.decode('utf-8').replace('\r\n', '\n')
            t = re.search(r'^DEFINE_REX_FUNC\(sub_82950D78\) \{.*?^\}\n', s, re.M | re.S)[0]
            t = t.replace(newton_exit.DECL, '', 1)
            return re.sub(r'if \(newton_x\.Going\((.*?), v63\.f32, .*\)\) goto', r'if (\1) goto', t)
    sys.exit('sub_82950D78 not found')


ORIG = original()
lines = ORIG.split('\n')
assert newton_exit.rewrite(lines, 'test') == (1, 1)
NEW = '\n'.join(lines)
assert newton_exit.rewrite(list(lines), 'test') == (1, 0)
ORIG = ORIG.replace('DEFINE_REX_FUNC(sub_82950D78)', 'static void Original(PPCContext& __restrict REX_CTX_NAME, uint8_t* base)')
NEW = NEW.replace('DEFINE_REX_FUNC(sub_82950D78)', 'static void Early(PPCContext& __restrict REX_CTX_NAME, uint8_t* base)')
ORIG, NEW = (re.sub(r'^(loc_82950DE0:)', r'\1 ++%s;' % n, t, flags=re.M) for t, n in ((ORIG, 'g_rounds0'), (NEW, 'g_rounds1')))

MAIN = r'''
#include "renut_pch.h"
#include <rex/ppc/fixed_point.h>
#include <cstdio>
#include <random>
#include <windows.h>
#if defined(TEST_FUSED)
#undef REX_VMADDFP
#define REX_VMADDFP(a, b, c) _mm_fmadd_ps(a, b, c)
#undef REX_VNMSUBFP
#define REX_VNMSUBFP(a, b, c) _mm_fnmadd_ps(a, b, c)
#endif
#ifndef REX_CTX_NAME
#define REX_CTX_NAME ctx
#endif
namespace rex::syscount { void CensusSite(unsigned) {} void Census(unsigned, unsigned long long) {} }
extern "C" { volatile unsigned long long g_rex_flush_flow_checked, g_rex_ro_checked; }
extern "C" void RexFlushFlowMismatch(int) noexcept {}
extern "C" void RexRoMismatch(unsigned) noexcept {}
static uint64_t g_rounds0, g_rounds1;
@ORIG@
@NEW@
static std::mt19937_64 rng(20261223);
static uint32_t R(uint32_t n) { return uint32_t(rng() % n); }
static float U(float a, float b) { return a + (b - a) * float(double(rng() >> 11) * 0x1p-53); }
static uint32_t B(float f) { uint32_t u; std::memcpy(&u, &f, 4); return u; }
constexpr uint32_t kAt = 0xA1000000u, kSp = kAt + 0x8000u, kP = kAt + 0x100, kGuess = kAt + 0x200, kOut = kAt + 0x300, kX = kAt + 0x400;
int main() {
  uint8_t* base = (uint8_t*)VirtualAlloc(nullptr, 1ull << 32, MEM_RESERVE, PAGE_READWRITE);
  if (!base || !VirtualAlloc(base, 0x100000, MEM_COMMIT, PAGE_READWRITE) || !VirtualAlloc(base + kAt, 0x10000, MEM_COMMIT, PAGE_READWRITE)
      || !VirtualAlloc(base + 0x82000000u, 0x4000000, MEM_COMMIT, PAGE_READWRITE)) { std::puts("no memory"); return 2; }
  FILE* f = std::fopen("@IMAGE@", "rb");
  if (!f) { std::puts("no image"); return 2; }
  std::fread(base + 0x82000000u, 1, 0x4000000, f);
  std::fclose(f);
  static uint8_t before[0x10000], want[0x10000];
  uint8_t* const m = base + kAt;
  const auto put = [&](uint32_t a, uint32_t v) { v = __builtin_bswap32(v); std::memcpy(base + a, &v, 4); };
  uint64_t bad = 0, hist[42] = {}, game = 0, rounds0 = 0, rounds1 = 0, ends[2] = {};
  static PPCContext c0, c1;
  for (uint32_t it = 0; it < 3000000; ++it) {
    const uint32_t kind = R(10);            // 0-6 the game's curves; 7 odd curves; 8 any bits; 9 any lanes
    uint32_t count = 20;
    if (R(8) == 0) count = R(41);
    const float x0 = U(0, 6), x1 = x0 + (R(4) ? U(0.001f, 1.0f) : U(0.001f, 8.0f)), y0 = U(0, 9), y1 = R(6) ? U(0, 9) : y0;
    float a0 = x0, a1 = x1, b0 = y0, b1 = y1, area = (x1 - x0) * (y0 + y1) * 0.5f * U(0, 1), guess = 0.5f * (x0 + x1);
    if (kind == 7) { a0 = U(-50, 50); a1 = R(3) ? U(-50, 50) : a0; b0 = U(-20, 20); b1 = R(3) ? U(-20, 20) : -b0; area = U(-300, 300); guess = U(-60, 60); }
    for (uint32_t k = 0; k < 4; ++k) {
      put(kP + 4 * k, B(k == 1 ? b0 : a0)); put(kP + 16 + 4 * k, B(k == 1 ? b1 : a1));
      put(kP + 32 + 4 * k, B(area)); put(kGuess + 4 * k, B(guess));
    }
    if (kind == 8) for (uint32_t k = 0; k < 16; ++k) if (R(3) == 0) put(k < 12 ? kP + 4 * k : kGuess + 4 * (k - 12), uint32_t(rng()) & (R(4) ? ~0u : 0x807FFFFFu));
    if (kind == 9) for (uint32_t k = 0; k < 16; ++k) put(k < 12 ? kP + 4 * k : kGuess + 4 * (k - 12), B(U(-9, 9)));
    std::memset(&c0, 0, sizeof(c0));
    c0.fpscr.InitHost();
    c0.r1.u64 = kSp; c0.r3.u64 = kOut; c0.r4.u64 = kP; c0.r5.u64 = kGuess; c0.r6.u64 = count; c0.r7.u64 = kX;
    c0.r30.u64 = rng(); c0.r31.u64 = rng();
    c1 = c0;
    std::memcpy(before, m, sizeof(before));
    const uint64_t r0 = g_rounds0, r1 = g_rounds1;
    Original(c0, base);
    c0.fpscr.disableFlushModeUnconditional();
    std::memcpy(want, m, sizeof(want));
    std::memcpy(m, before, sizeof(before));
    Early(c1, base);
    c1.fpscr.disableFlushModeUnconditional();
    const uint64_t n0 = g_rounds0 - r0, n1 = g_rounds1 - r1;
    // The scratch under the stack pointer dies with the function.
    const bool same = !std::memcmp(m, want, 0x7F00) && !std::memcmp(m + 0x8000, want + 0x8000, 0x8000) && c0.r1.u64 == c1.r1.u64
                      && c0.r30.u64 == c1.r30.u64 && c0.r31.u64 == c1.r31.u64 && c0.r3.u64 == c1.r3.u64 && c0.r4.u64 == c1.r4.u64 && n1 <= n0;
    if (!same && ++bad < 6) std::printf("different: kind %u count %u rounds %llu %llu\n", kind, count, n0, n1);
    if (kind < 7 && count == 20) { ++game; ++hist[n1]; rounds0 += n0; rounds1 += n1; }
    ends[n1 < n0]++;
  }
  std::printf("3000000 calls, %llu different; ended early in %llu\n", bad, ends[1]);
  std::printf("the game's curves, count 20: rounds a call %.2f before, %.2f now\n  rounds now:", double(rounds0) / game, double(rounds1) / game);
  for (uint32_t k = 0; k < 42; ++k) if (hist[k]) std::printf(" %u:%.1f%%", k, 100.0 * hist[k] / game);
  std::puts(bad ? "\nFAILED" : "\nOK");
  return bad != 0;
}
'''.replace('@ORIG@', ORIG).replace('@NEW@', NEW).replace('@IMAGE@', ROOT + '/out/tu1_analysis/tu1_image.bin')


def run(extra):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 't.cpp')
        open(src, 'w', encoding='utf-8').write(MAIN)
        inc = ['app', 'app/src', 'app/generated', 'sdk/include', 'app/out/pc/rexglue-sdk/include', 'sdk/thirdparty/simde', 'sdk/thirdparty/simde/simde',
               'sdk/thirdparty/fmt/include', 'sdk/thirdparty/spdlog/include', 'sdk/thirdparty/tomlplusplus/include']
        exe = os.path.join(tmp, 't.exe')
        r = subprocess.run([CLANG, '-std=c++23', '-O2', '-w', '-march=haswell', '-ffp-contract=off', '-fno-strict-aliasing', '-DREX_GUEST_TU=1',
                            '-DFMT_HEADER_ONLY', '-DNOMINMAX', '-DWIN32_LEAN_AND_MEAN', *extra, *['-I%s/%s' % (ROOT, i) for i in inc], src, '-o', exe],
                           capture_output=True, text=True, errors='replace')
        if r.returncode:
            return extra, 1, r.stderr[:3500]
        r = subprocess.run([exe], capture_output=True, text=True, errors='replace', timeout=300)
        return extra, r.returncode, r.stdout + r.stderr


if __name__ == '__main__':
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(run, ([], ['-DTEST_FUSED'])))
    for e, rc, t in res:
        print('==', 'fused' if e else 'unfused', 'exit', rc)
        print(t)
    sys.exit(any(rc for _, rc, _ in res))
