#!/usr/bin/env python3
"""wc14-nx (2026-12-22): the hand natives of the game's audio thread against the generated originals, on the PC, bit for bit:
sub_8390C550 and sub_8390C6A8 (channel mix with a gain, with a ramped gain) and sub_83905F60 (the 65-tap resampling filter),
app/src/cpu/hot/banjo_hand_natives.h. The generated functions are taken from app/generated as they are and compiled with the
native in one program (clang, the generated pch); random samples (denormals, infinities, NaNs and huge values among them),
gains, counts, alignments and overlaps. Compared: every byte of the guest memory both may touch, r1, the flush mode, and that
every page the original marks as stored is marked by the native. Twice: vmaddfp as the PC makes it and as one fused operation
(the Switch's). The memory is at A1000000, where the store cards are read (elsewhere the natives leave them). Two NaNs are
taken as equal whatever their payload. Run: py -E tools/tests/audio_mix_native_test.py
"""
import concurrent.futures as cf, glob, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
CLANG = os.environ.get('CLANGXX') or 'C:/Program Files/LLVM/bin/clang++.exe'
WANT = ('8390C550', '8390C6A8', '83905F60')


def originals():
    out = {}
    def one(f):
        b = open(f, 'rb').read()
        if not any(b'DEFINE_REX_FUNC(sub_%s)' % w.encode() in b for w in WANT):
            return {}
        s = b.decode('utf-8', 'replace').replace('\r\n', '\n')
        return {w: m[0] for w in WANT for m in [re.search(r'^DEFINE_REX_FUNC\(sub_%s\) \{\n.*?^\}\n' % w, s, re.M | re.S)] if m}
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, glob.glob(ROOT + '/app/generated/renut_recomp.*.cpp')):
            out.update(r)
    return out


MAIN = r'''
#include "renut_pch.h"
#include <cstdio>
#include <random>
#include <windows.h>
// The game's read-only data is not here: the generated constants, as the Switch build has them.
#undef REX_RO_U32
#undef REX_RO_V128
#define REX_RO_U32(a, v) uint32_t(v)
#define REX_RO_V128(a, hi, lo) simde_mm_set_epi64x((int64_t)(hi), (int64_t)(lo))
#if defined(TEST_FUSED)
#undef REX_VMADDFP
#define REX_VMADDFP(a, b, c) _mm_fmadd_ps(a, b, c)
#endif
#include "cpu/hot/banjo_hand_natives.h"
namespace banjo::hand { uint8_t g_state[kNatives]; uint8_t Init(uint32_t which) { return g_state[which] = 2; } }
namespace rex::syscount { void CensusSite(unsigned) {} void Census(unsigned, unsigned long long) {} }
extern "C" { volatile unsigned long long g_rex_flush_flow_checked, g_rex_ro_checked; }
static uint64_t g_flow_wrong;
extern "C" void RexFlushFlowMismatch(int) noexcept { ++g_flow_wrong; }
extern "C" void RexRoMismatch(unsigned) noexcept {}
%s
static uint8_t* g_base;
static std::mt19937_64 rng(20261222);
static uint32_t R(uint32_t n) { return uint32_t(rng() %% n); }
static uint32_t Bits() {
  const uint32_t k = R(40);
  if (k == 0) return uint32_t(rng());                                  // anything: NaNs, infinities
  if (k == 1) return (uint32_t(rng()) & 0x807FFFFFu);                  // denormals and zeros
  if (k == 2) return R(2) ? 0 : 0x80000000u;
  const float f = float(double(int64_t(rng())) * 0x1p-63 * (R(4) ? 1.0 : 32768.0));
  uint32_t u; std::memcpy(&u, &f, 4); return u;
}
static double Gain() { const uint32_t k = R(12); return k == 0 ? 0.0 : k == 1 ? 1.0 : k == 2 ? 1e-42f : double(float(double(int64_t(rng())) * 0x1p-62)); }
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x20000u, kSp = kAt + 0x1F000u;
static std::vector<uint8_t> before(kSize), want(kSize);
int main() {
  g_base = (uint8_t*)VirtualAlloc(nullptr, 1ull << 32, MEM_RESERVE, PAGE_READWRITE);
  if (!g_base || !VirtualAlloc(g_base, 0x100000, MEM_COMMIT, PAGE_READWRITE) || !VirtualAlloc(g_base + kAt, kSize, MEM_COMMIT, PAGE_READWRITE)
      || !VirtualAlloc(g_base + 0x82000000u, 0x300000, MEM_COMMIT, PAGE_READWRITE)) { std::printf("no memory\n"); return 2; }
  for (auto& b : ::banjo::hand::g_state) b = 2;
  uint8_t* const m = g_base + kAt;
  uint64_t ran[3] = {}, declined[3] = {}, bad[3] = {}, cards = 0, nans = 0;
  static PPCContext c0, c1;
  for (uint32_t it = 0; it < 60000; ++it) {
    const uint32_t which = it %% 3;
    for (uint32_t i = 0; i < kSize; i += 4) if (it < 3 || R(16) == 0) { const uint32_t u = __builtin_bswap32(Bits()); std::memcpy(m + i, &u, 4); }
    std::memset(&c0, 0, sizeof(c0));
    c0.fpscr.InitHost();
    c0.r1.u64 = kSp;
    const uint32_t al = R(8) == 0 ? 16 : 128;
    uint32_t dst = kAt + 0x1000 + R(64) * al, src = kAt + 0x8000 + R(64) * al;
    if (R(6) == 0) src = dst + (int(R(40)) - 20) * 16;                  // overlapping channels
    if (R(40) == 0) src += 4;
    uint32_t n = R(5) == 0 ? R(700) : 64 * R(11);
    if (R(3)) n = 256;
    if (which == 0 && n == 0) n = 64;                                   // the original does not end on 0
    if (which == 0) { c0.r3.u64 = dst; c0.r4.u64 = src; c0.r6.u64 = n; c0.f1.f64 = Gain(); }
    if (which == 1) {
      n = R(8) ? 32 * (3 + R(20)) : 256;                                // the original does not end on other counts
      dst &= ~15u; src &= ~15u;
      c0.r3.u64 = dst; c0.r4.u64 = src; c0.r7.u64 = n; c0.f1.f64 = Gain(); c0.f2.f64 = Gain() / 64;  c0.f2.f64 = float(c0.f2.f64);
    }
    if (which == 2 && R(2)) src = dst + 16 * (10 + R(20));                // in its own buffer: out about where the oldest input is
    if (which == 2) { c0.r4.u64 = dst; c0.r5.u64 = src & ~15u; c0.r6.u64 = kAt + 0x10000 + 4 * R(64); c0.r7.u64 = R(300); }
    c1 = c0;
    std::memcpy(before.data(), m, kSize);
    std::memset(g_base, 1, 0x100000);
    which == 0 ? __imp__sub_8390C550(c0, g_base) : which == 1 ? __imp__sub_8390C6A8(c0, g_base) : __imp__sub_83905F60(c0, g_base);
    c0.fpscr.disableFlushModeUnconditional();
    std::memcpy(want.data(), m, kSize);
    uint8_t marked[0x20];
    std::memcpy(marked, g_base + (kAt >> 12), 0x20);
    std::memcpy(m, before.data(), kSize);
    std::memset(g_base, 1, 0x100000);
    ::banjo::hot::Fast s;
    const bool ok = which == 0 ? ::banjo::hand::n_8390C3F8::Native(c1, g_base, s) : which == 1 ? ::banjo::hand::n_8390C550::Native(c1, g_base, s) : ::banjo::hand::n_83905E08::Native(c1, g_base, s);
    c1.fpscr.disableFlushModeUnconditional();
    if (!ok) { ++declined[which]; if (std::memcmp(m, before.data(), kSize)) { ++bad[which]; std::printf("a declined call wrote\n"); } continue; }
    ++ran[which];
    bool diff = c1.r1.u64 != c0.r1.u64;
    for (uint32_t i = 0; i < kSize; i += 4) {
      uint32_t a, b; std::memcpy(&a, want.data() + i, 4); std::memcpy(&b, m + i, 4);
      const auto nan = [](uint32_t v) { v = __builtin_bswap32(v); return (v & 0x7FFFFFFFu) > 0x7F800000u; };
      if (a != b && nan(a) && nan(b)) { ++nans; continue; }  // which NaN: the compiler's operand order, not the native
      if (a != b) { if (bad[which] < 3) std::printf("%%u it %%u: +%%05X original %%08X native %%08X (dst %%X src %%X n %%u)\n", which, it, i, __builtin_bswap32(a), __builtin_bswap32(b), dst - kAt, src - kAt, n); diff = true; break; }
    }
    for (uint32_t p = 0; p < 0x20; ++p) if (!marked[p] && g_base[(kAt >> 12) + p]) { ++cards; if (cards < 4) std::printf("%%u: page %%X not marked\n", which, p); }
    bad[which] += diff;
  }
  for (uint32_t w = 0; w < 3; ++w) std::printf("native %%u: %%llu compared, %%llu declined, %%llu different\n", w, ran[w], declined[w], bad[w]);
  std::printf("pages the original marks and the native does not: %%llu\n", cards);
  const bool fail = bad[0] | bad[1] | bad[2] | cards || ran[0] < 5000 || ran[1] < 5000 || ran[2] < 5000;
  std::printf("NaNs with other payload bits: %%llu\n", nans);
  std::printf("flush modes the generator proved wrongly: %%llu\n", g_flow_wrong);
  std::puts(fail ? "FAILED" : "OK");
  return fail;
}
'''


def run(extra):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 't.cpp')
        open(src, 'w', encoding='utf-8').write(MAIN % ''.join(FN[w] for w in WANT))
        inc = ['app', 'app/src', 'app/generated', 'sdk/include', 'app/out/pc/rexglue-sdk/include', 'sdk/thirdparty/simde', 'sdk/thirdparty/simde/simde',
               'sdk/thirdparty/fmt/include', 'sdk/thirdparty/spdlog/include', 'sdk/thirdparty/tomlplusplus/include']
        exe = os.path.join(tmp, 't.exe')
        r = subprocess.run([CLANG, '-std=c++23', '-O2', '-w', '-march=haswell', '-ffp-contract=off', '-fno-strict-aliasing', '-DREX_GUEST_TU=1',
                            '-DFMT_HEADER_ONLY', '-DNOMINMAX', '-DWIN32_LEAN_AND_MEAN', *extra, *['-I%s/%s' % (ROOT, i) for i in inc], src, '-o', exe],
                           capture_output=True, text=True, errors='replace')
        if r.returncode:
            return extra, 1, r.stderr[:3500] + '\n...\n' + r.stderr[-1500:]
        r = subprocess.run([exe], capture_output=True, text=True, errors='replace', timeout=300)
        return extra, r.returncode, r.stdout + r.stderr


FN = originals()
assert len(FN) == 3, sorted(FN)
with cf.ThreadPoolExecutor(2) as ex:
    res = list(ex.map(run, ([], ['-DTEST_FUSED'])))
for e, rc, t in res:
    print('==', 'fused' if e else 'unfused', 'exit', rc)
    print(t)
sys.exit(any(rc for _, rc, _ in res))
