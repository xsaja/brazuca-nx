#!/usr/bin/env python3
"""wc14-nx (2026-12-24): the natives of app/src/cpu/hot/wc14_audio_natives.h against the generated functions, on the PC, bit for
bit: the compressor (sub_8392CDF8), the filters of every channel (sub_83912230, sub_83925248, sub_83911CE8, sub_83911E48,
sub_83912388) with the game's makers of their coefficients, the filter of one channel (sub_8390B710) and the resampler's
interpolation (sub_8390C190). The generated functions and everything they call come from app/generated as they are, in one program
with the natives (clang, the generated pch). Random samples (silence, denormals,
infinities, NaNs, huge values among them), settings, channel counts, strides; several blocks in a row on the same state, as
the game does. Compared: every byte of the guest memory but the dead stack, r1, r3 where it returns something, and that every page
the original marks as stored is marked by the native, and the flush mode (denormals) both leave: the code after a call may count on
it (tools/flush_mode_flow.py). Entered in either mode. Twice: vmaddfp as the PC makes it and as one fused operation (the Switch's).
Two NaNs are equal whatever their payload. Run: py -E tools/tests/audio_natives_test.py [seed]
"""
import concurrent.futures as cf, glob, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/')
CLANG = os.environ.get('CLANGXX') or 'C:/Program Files/LLVM/bin/clang++.exe'
WANT = ('8392CDF8', '83912230', '83925248', '8390B710', '8390C190', '83911CE8', '83911E48', '83912388')
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261224


def originals():
    """The functions of WANT and all they call: (text of the definitions, names without one)."""
    with cf.ThreadPoolExecutor(8) as ex:
        texts = list(ex.map(lambda f: open(f, 'rb').read(), glob.glob(ROOT + '/app/generated/renut_recomp.*.cpp')))
    where = {m[1].decode(): (i, m.start()) for i, t in enumerate(texts) for m in re.finditer(rb'^DEFINE_REX_FUNC\((\w+)\) \{', t, re.M)}
    todo, have, lost = ['sub_' + w for w in WANT], {}, set()
    while todo:
        n = todo.pop()
        if n in have or n in lost:
            continue
        if n not in where:
            lost.add(n)
            continue
        i, at = where[n]
        end = re.compile(rb'^\}\r?\n', re.M).search(texts[i], at).end()
        have[n] = texts[i][at:end].decode('utf-8', 'replace').replace('\r\n', '\n')
        code = re.sub(r'//.*', '', have[n])
        todo += [c.removeprefix('__imp__') for c in re.findall(r'\b(\w+)\(ctx, base\)', code)]
        todo += re.findall(r'\bREX_INL\((\w+)\)', code)
    return have, lost


LOCKS = {'RtlEnterCriticalSection', 'RtlLeaveCriticalSection'}  # written in MAIN

MAIN = r'''
#include "renut_pch.h"
#include <cstdio>
#include <random>
#include <windows.h>
#undef REX_RO_U32
#undef REX_RO_V128
#define REX_RO_U32(a, v) uint32_t(v)
#define REX_RO_V128(a, hi, lo) simde_mm_set_epi64x((int64_t)(hi), (int64_t)(lo))
#if defined(TEST_FUSED)
#undef REX_VMADDFP
#define REX_VMADDFP(a, b, c) _mm_fmadd_ps(a, b, c)
#endif
#include "cpu/hot/banjo_hand_natives.h"
#include "cpu/hot/wc14_audio_natives.h"
namespace banjo::hand { uint8_t g_state[kNatives]; uint8_t Init(uint32_t which) { return g_state[which] = 2; } }
namespace wc14::audio { uint8_t g_on[kCount] = {2, 2, 2, 2, 2, 2}; bool Read(uint32_t) { return true; } TallyOf g_tally[kTallies]; void ReportTally(uint32_t) {} }
namespace rex::syscount { void CensusSite(unsigned) {} void Census(unsigned, unsigned long long) {} }
extern "C" { volatile unsigned long long g_rex_flush_flow_checked, g_rex_ro_checked; }
#undef REX_INL
#define REX_INL(name) __imp__##name
static uint64_t g_flow_wrong;
extern "C" void RexFlushFlowMismatch(int) noexcept { ++g_flow_wrong; }
extern "C" void RexRoMismatch(unsigned) noexcept {}
extern "C" bool Wc14AudioFilterCall(unsigned, PPCContext&, uint8_t*) { return false; }  // the originals run as generated
extern "C" unsigned long long Wc14RepeatCall(unsigned, const PPCContext&, const unsigned char*) noexcept { return 0; }
@DECLS@
@LOST@
@FUNCS@
static uint8_t* g_base;
static std::mt19937_64 rng(@SEED@);
static uint32_t R(uint32_t n) { return uint32_t(rng() % n); }
static float Un() { return float(double(rng() >> 11) * 0x1p-53); }
static float g_level = 1.0f; static uint32_t g_odd = 0;   // the block's loudness; one sample in g_odd is anything
static float Sample() {
  if (g_odd && R(g_odd) == 0) {
    const uint32_t k = R(4), u = k == 0 ? uint32_t(rng()) : k == 1 ? (uint32_t(rng()) & 0x807FFFFFu) : k == 2 ? 0x7F800000u | (R(2) << 31) : R(2) << 31;
    float f; std::memcpy(&f, &u, 4); return f;
  }
  return (Un() * 2 - 1) * g_level;
}
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x40000u, kSp = kAt + 0x3F000u, kDead = kAt + 0x3C000u;
static uint8_t* M(uint32_t a) { return g_base + a; }
static void W(uint32_t a, uint32_t v) { v = __builtin_bswap32(v); std::memcpy(M(a), &v, 4); }
static void F(uint32_t a, float f) { uint32_t u; std::memcpy(&u, &f, 4); W(a, u); }
static float G(uint32_t a) { uint32_t u; std::memcpy(&u, M(a), 4); u = __builtin_bswap32(u); float f; std::memcpy(&f, &u, 4); return f; }
static std::vector<uint8_t> before(kSize), want(kSize);
constexpr uint32_t kKinds = 8;
static const char* kName[kKinds] = {"compressor", "filter 1", "filter 2", "one channel", "interpolation", "high pass", "shelf, down", "shelf, up"};
// the mixer's two channel sets
constexpr uint32_t kSelf = kAt + 0x1000, kMixer = kAt + 0x2000, kSetA = kMixer + 0x7A00, kSetB = kSetA + 32, kBufA = kAt + 0x10000, kBufB = kAt + 0x20000, kSide = kAt + 0x1800, kBlockAt = kAt + 0x30000;
static void Fill(uint32_t a, uint32_t n) { for (uint32_t i = 0; i < n; ++i) F(a + 4 * i, Sample()); }
static void Loudness() {
  const uint32_t k = R(10);
  g_level = k == 0 ? 0.0f : k == 1 ? 1e-20f : k == 2 ? 30000.0f : k < 6 ? Un() * 0.2f : Un() * 1.5f;
  g_odd = R(12) == 0 ? 20 + R(3000) : 0;
}
static uint32_t g_which, g_native;
static LONG WINAPI Fault(EXCEPTION_POINTERS* e) {
  if (e->ExceptionRecord->ExceptionCode != EXCEPTION_ACCESS_VIOLATION) return EXCEPTION_CONTINUE_SEARCH;
  std::printf("%s (%s): bad access at guest %llX\n", kName[g_which], g_native ? "native" : "original", (unsigned long long)(e->ExceptionRecord->ExceptionInformation[1] - (uint64_t)g_base));
  std::fflush(stdout); std::_Exit(4);
}
// The lock's calls: which, where, and what the side input held at that moment (its held byte, its first word, the word at its end).
static std::vector<uint32_t> g_locks;
static void Lock(uint32_t kind, uint32_t at) {
  const auto w = [](uint32_t a) { uint32_t u; std::memcpy(&u, M(a), 4); return __builtin_bswap32(u); };
  const uint32_t block = w(kSide + 16), n = M(kSide + 20)[0];
  for (uint32_t v : {kind, at, uint32_t(M(kSide + 21)[0]), w(block), w(block + n * 1024)}) g_locks.push_back(v);
}
extern "C" REX_FUNC(__imp__RtlEnterCriticalSection) { Lock(1, ctx.r3.u32); }
extern "C" REX_FUNC(__imp__RtlLeaveCriticalSection) { Lock(2, ctx.r3.u32); }
int main() {
  AddVectoredExceptionHandler(1, Fault);
  g_base = (uint8_t*)VirtualAlloc(nullptr, 1ull << 32, MEM_RESERVE, PAGE_READWRITE);
  if (!g_base || !VirtualAlloc(g_base, 0x100000, MEM_COMMIT, PAGE_READWRITE) || !VirtualAlloc(g_base + kAt, kSize, MEM_COMMIT, PAGE_READWRITE)
      || !VirtualAlloc(g_base + 0x82000000u, 0x4000000, MEM_COMMIT, PAGE_READWRITE)) { std::printf("no memory\n"); return 2; }
  if (FILE* f = std::fopen("@IMAGE@", "rb")) { std::fread(g_base + 0x82000000u, 1, 0x4000000, f); std::fclose(f); } else { std::printf("no image\n"); return 2; }
  for (auto& b : ::banjo::hand::g_state) b = 2;
  uint8_t* const m = M(kAt);
  uint64_t ran[kKinds] = {}, declined[kKinds] = {}, bad[kKinds] = {}, idle[kKinds] = {}, modes = 0, cards = 0, nans = 0, sides = 0, side_ran = 0, bad_locks = 0;
  static PPCContext c0, c1;
  const DWORD t0 = GetTickCount(); uint64_t tick[kKinds][2] = {}, q0, q1;
  for (uint32_t it = 0; GetTickCount() - t0 < @MS@; ++it) {
    const uint32_t which = it % kKinds;
    const uint32_t n = R(10) == 0 ? 1 + R(9) : R(2) ? 6 : R(2) ? 2 : 4;
    std::memset(m, 0, 0xC000);
    const bool all = which < 3 || which > 4;  // every channel of the block
    const uint32_t blocks = all ? 1 + R(6) : 1;
    // the channel sets
    const uint32_t step = R(20) == 0 ? 256 + 4 * R(64) : 256;
    W(kMixer + 30860, kSetA); W(kMixer + 30864, kSetB);
    W(kSetA + 4, kBufA); W(kSetA + 12, step); W(kSetB + 4, kBufB); W(kSetB + 12, step);
    Loudness();
    if (which == 0) {
      F(kSelf, R(8) == 0 ? Un() : 0.9f + 0.0999f * Un());
      for (uint32_t c = 0; c < 9; ++c) { F(kSelf + 4 + 4 * c, Un() * g_level); F(kSelf + 36 + 4 * c, R(5) ? Un() : 1.0f); }
      F(kSelf + 68, R(9) == 0 ? Un() * 1e-3f : R(2) ? g_level * (0.4f + 0.3f * Un()) + 1e-9f : 0.02f + Un()); F(kSelf + 72, R(9) == 0 ? float(int(R(5)) - 2) : R(9) == 0 ? Un() * 2 : -Un());
      W(kSelf + 76, 1 + R(R(2) ? 500 : 60000)); W(kSelf + 80, 1 + R(60000)); M(kSelf + 92)[0] = R(60) != 0;
    } else if (which == 1) {
      M(kSelf + 46)[0] = uint8_t(n); F(kSelf + 208, 48000.0f);
      F(kSelf + 204, R(4) ? 0.0f : 9.0f);
      Fill(kSelf + 56, 4 * n);
    } else if (which == 5) {
      M(kSelf + 46)[0] = uint8_t(n); F(kSelf + 208, 48000.0f); F(kSelf + 204, R(4) ? 0.0f : 9.0f);
      Fill(kSelf + 56, 4 * n);
    } else if (which > 5) {
      M(kSelf + 46)[0] = uint8_t(n); F(kSelf + 224, 48000.0f); W(kSelf + 192, R(9) != 0);
      Fill(kSelf + 64, 4 * n);
    } else if (which == 2) {
      M(kSelf + 46)[0] = uint8_t(n); F(kSelf + 236, 48000.0f);
      W(kSelf + 200, R(9) != 0);
      Fill(kSelf + 72, 4 * n);
    }
    for (uint32_t b = 0; b < blocks; ++b) {
      if (b) Loudness();
      if (all && which && (b == 0 || R(3) == 0)) {  // new settings
        const uint32_t k = R(9);
        F(kSelf + 52, k == 0 ? 30000.0f : k == 1 ? 1.0f : k == 2 ? 20.0f + 100 * Un() : 20.0f + Un() * 20000.0f);
        if (which != 1 && which != 5) F(kSelf + 60, R(9) ? 0.1f + 3 * Un() : 1.0f);
        if (which == 2) F(kSelf + 68, R(6) == 0 ? 0.3f * Un() : R(6) == 0 ? 15 + 10 * Un() : 0.2f + 5 * Un());
      }
      const uint32_t in = G(kMixer) == 0 ? __builtin_bswap32(*(uint32_t*)M(__builtin_bswap32(*(uint32_t*)M(kMixer + 30860)) + 4)) : 0;
      std::memset(&c0, 0, sizeof(c0));
      c0.fpscr.InitHost();
      R(2) ? c0.fpscr.enableFlushModeUnconditional() : c0.fpscr.disableFlushModeUnconditional();
      c0.r1.u64 = kSp; c0.r3.u64 = kSelf; c0.r4.u64 = kMixer;
      if (all) Fill(in, 256 + step * (n - 1));
      if (which == 0) {
        c0.r5.u64 = n; c0.r8.u64 = R(8) == 0;
        if (R(100) < 94) {  // the side input, as the game has it
          const uint32_t sn = R(8) ? n : n + R(3), odd = R(6) == 0 ? 4 * R(4) : 0;
          std::memset(M(kBlockAt), 0, 0x4000);
          c0.r6.u64 = kSide; W(kSide, R(50) != 0); W(kSide + 16, R(50) ? kBlockAt + odd : R(2) ? 0 : kBlockAt); M(kSide + 20)[0] = uint8_t(sn); M(kSide + 21)[0] = uint8_t(R(4) == 0);
          Fill(kBlockAt + odd, 256 * sn); W(kBlockAt + odd + 1024 * sn, uint32_t(rng())); Fill(kBlockAt + odd + 1024 * sn + 4, sn);
          ++sides;
        }
      }
      if (which == 3) {
        const uint32_t cnt = R(5) ? 256 : 8 * (1 + R(60)); const float w = 0.01f + 3 * Un(), q = 0.5f + Un(), a = std::sin(w) / (2 * q);
        const uint32_t dst = R(4) == 0 ? kBufA : kBufB;
        Fill(kSelf, 4); Fill(kBufA, cnt);
        F(kSelf + 64, -2 * std::cos(w) / (1 + a)); F(kSelf + 68, (1 - a) / (1 + a)); F(kSelf + 72, (1 - std::cos(w)) / 2 / (1 + a)); F(kSelf + 76, (1 - std::cos(w)) / (1 + a)); F(kSelf + 80, (1 - std::cos(w)) / 2 / (1 + a));
        c0.r4.u64 = dst; c0.r5.u64 = kBufA; c0.r6.u64 = kSelf + 64; c0.r7.u64 = cnt;
      }
      if (which == 4) {
        const uint32_t cnt = R(4) ? 256 : R(2) ? 1 + R(300) : 4 * (1 + R(80));
        c0.r3.u64 = cnt; c0.r4.u64 = kBufA + 4 * R(8); c0.r5.u64 = kBufB + 4 * R(8); c0.r6.u64 = kSelf; c0.r7.u64 = kSelf + 4; c0.r8.u64 = R(4) ? R(0x20000) : R(3) ? 0x10000 : R(0x60000);
        W(kSelf, R(20)); W(kSelf + 4, uint32_t(rng())); Fill(kBufA, 2100);
      }
      const bool had_side = which == 0 && c0.r6.u32 != 0;
      c1 = c0; g_which = which; g_native = 0;
      std::memcpy(before.data(), m, kSize);
      std::memset(g_base, 1, 0x100000);
      g_locks.clear(); q0 = __rdtsc();
      switch (which) { case 0: __imp__sub_8392CDF8(c0, g_base); break; case 1: __imp__sub_83912230(c0, g_base); break; case 2: __imp__sub_83925248(c0, g_base); break;
                       case 3: __imp__sub_8390B710(c0, g_base); break; case 4: __imp__sub_8390C190(c0, g_base); break;
                       case 5: __imp__sub_83911CE8(c0, g_base); break; case 6: __imp__sub_83911E48(c0, g_base); break; default: __imp__sub_83912388(c0, g_base); }
      q1 = __rdtsc() - q0;
      const uint32_t mode = c0.fpscr.csr & c0.fpscr.FlushMask;
      if ((c0.fpscr.getcsr() & c0.fpscr.FlushMask) != mode) { std::printf("the host's mode is not the context's\n"); return 5; }
      std::memcpy(want.data(), m, kSize);
      const std::vector<uint32_t> locks = g_locks; g_locks.clear();
      uint8_t marked[0x3C];
      std::memcpy(marked, g_base + (kAt >> 12), 0x3C);
      std::memcpy(m, before.data(), kSize);
      std::memset(g_base, 1, 0x100000);
      bool ok = false; g_native = 1; c1.fpscr.setcsr(c1.fpscr.csr); q0 = __rdtsc();
      const uint32_t idles = wc14::audio::g_tally[wc14::audio::kTFilter1].why[0] + wc14::audio::g_tally[wc14::audio::kTFilter2].why[0] + wc14::audio::g_tally[wc14::audio::kTOther].why[0];
      switch (which) {
        case 0: ok = wc14::audio::Compressor(c1, g_base, [&] { __imp__sub_82434C08(c1, g_base); }, [&](bool on) { on ? __imp__RtlEnterCriticalSection(c1, g_base) : __imp__RtlLeaveCriticalSection(c1, g_base); }); break;
        case 1: ok = wc14::audio::Filter1(c1, g_base, [&] { __imp__sub_8390BC88(c1, g_base); }); break;
        case 2: ok = wc14::audio::Filter2(c1, g_base, [&] { __imp__sub_83914208(c1, g_base); }); break;
        case 3: ok = wc14::audio::Filter(c1, g_base); break;
        case 4: ok = wc14::audio::Interpolate(c1, g_base, c1.r3.u32, c1.r4.u32, c1.r5.u32, c1.r6.u32, c1.r7.u32, c1.r8.u32); break;
        default: ok = wc14::audio::OtherFilter(c1, g_base, which - 5, [&] { which == 5 ? __imp__sub_8390B9A0(c1, g_base) : which == 6 ? __imp__sub_8390BA58(c1, g_base) : __imp__sub_8390BB70(c1, g_base); });
      }
      q0 = __rdtsc() - q0;
      const uint32_t mode1 = c1.fpscr.csr & c1.fpscr.FlushMask;
      if ((c1.fpscr.getcsr() & c1.fpscr.FlushMask) != mode1) { std::printf("the host's mode is not the context's\n"); return 5; }
      idle[which] += wc14::audio::g_tally[wc14::audio::kTFilter1].why[0] + wc14::audio::g_tally[wc14::audio::kTFilter2].why[0] + wc14::audio::g_tally[wc14::audio::kTOther].why[0] - idles;
      c1.fpscr.disableFlushModeUnconditional();
      if (ok && mode != mode1 && modes++ < 8) std::printf("%s: leaves the flush mode %s, the original %s\n", kName[which], mode1 ? "on" : "off", mode ? "on" : "off");
      if (ok) tick[which][0] += q1, tick[which][1] += q0;
      if (!ok) {
        ++declined[which];
        if (std::memcmp(m, before.data(), kSize)) { ++bad[which]; std::printf("%s: a declined call wrote\n", kName[which]); }
        std::memcpy(m, want.data(), kSize);
        continue;
      }
      ++ran[which];
      if (had_side) ++side_ran;
      if (locks != g_locks && bad_locks++ < 4) std::printf("%s: the lock's calls differ (%zu, %zu words)\n", kName[which], locks.size(), g_locks.size());
      bool diff = c1.r1.u64 != kSp || (all && which && c1.r3.u32 != c0.r3.u32);
      for (uint32_t i = 0; i < kDead - kAt; i += 4) {
        uint32_t a, b2; std::memcpy(&a, want.data() + i, 4); std::memcpy(&b2, m + i, 4);
        if (a == b2) continue;
        const auto nan = [](uint32_t v) { v = __builtin_bswap32(v); return (v & 0x7FFFFFFFu) > 0x7F800000u; };
        if (nan(a) && nan(b2)) { ++nans; continue; }
        if (bad[which] < 4) std::printf("%s it %u block %u: +%05X original %08X native %08X (channels %u step %u r7 %u r8 %X)\n", kName[which], it, b, i, __builtin_bswap32(a), __builtin_bswap32(b2), n, step, c0.r7.u32, c1.r8.u32);
        diff = true; break;
      }
      for (uint32_t p = 0; p < 0x3C; ++p) if (!marked[p] && M(kAt >> 12)[p]) { if (cards++ < 4) std::printf("%s: page %X not marked\n", kName[which], p); }
      bad[which] += diff;
      std::memcpy(m, want.data(), kSize);
    }
  }
  bool fail = cards != 0 || bad_locks != 0 || side_ran < 2000 || modes != 0;
  std::printf("compressor calls with a side input: %llu made, %llu done by the native; lock calls different: %llu\n", sides, side_ran, bad_locks);
  for (uint32_t w = 0; w < kKinds; ++w) { std::printf("%-14s %8llu compared, %7llu declined (%llu with nothing to filter), %llu different, on this PC %.2f times as fast\n", kName[w], ran[w], declined[w], idle[w], bad[w], double(tick[w][0]) / double(tick[w][1] | 1)); fail |= bad[w] || ran[w] < 2000; }
  std::printf("calls that leave another flush mode: %llu\n", modes);
  std::printf("pages the original marks and the native does not: %llu; NaNs with other payload bits: %llu; flush modes proved wrongly: %llu\n", cards, nans, g_flow_wrong);
  std::puts(fail ? "FAILED" : "OK");
  return fail;
}
'''


def run(extra):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 't.cpp')
        text = MAIN.replace('@DECLS@', ''.join('REX_EXTERN(__imp__%s);\nREX_EXTERN(%s);\n' % (n, n) for n in [*HAVE, *LOST]))
        text = text.replace('@LOST@', ''.join('extern "C" REX_FUNC(__imp__%s) { std::printf("called %s\\n"); std::exit(3); }\n' % (n, n) for n in LOST - LOCKS))
        text = text.replace('@FUNCS@', '\n'.join(HAVE.values())).replace('@SEED@', str(SEED)).replace('@MS@', os.environ.get('TEST_MS', '40000')).replace('@IMAGE@', ROOT + '/out/tu1_analysis/tu1_image.bin')
        open(src, 'w', encoding='utf-8').write(text)
        inc = [*([os.environ['TEST_INC']] if 'TEST_INC' in os.environ else []), 'app', 'app/src', 'app/generated', 'sdk/include', 'app/out/pc/rexglue-sdk/include', 'sdk/thirdparty/simde', 'sdk/thirdparty/simde/simde',
               'sdk/thirdparty/fmt/include', 'sdk/thirdparty/spdlog/include', 'sdk/thirdparty/tomlplusplus/include']
        exe = os.path.join(tmp, 't.exe')
        r = subprocess.run([CLANG, '-std=c++23', '-O2', '-w', '-march=haswell', '-ffp-contract=off', '-fno-strict-aliasing', '-DREX_GUEST_TU=1',
                            '-DFMT_HEADER_ONLY', '-DNOMINMAX', '-DWIN32_LEAN_AND_MEAN', *extra, *['-I' + (i if ':' in i else ROOT + '/' + i) for i in inc], src, '-o', exe],
                           capture_output=True, text=True, errors='replace')
        if r.returncode:
            return extra, 1, r.stderr[:3500] + '\n...\n' + r.stderr[-1500:]
        r = subprocess.run([exe], capture_output=True, text=True, errors='replace', timeout=300)
        return extra, r.returncode, r.stdout + r.stderr


HAVE, LOST = originals()
print(len(HAVE), 'functions; without a definition:', sorted(LOST))
with cf.ThreadPoolExecutor(2) as ex:
    res = list(ex.map(run, ([], ['-DTEST_FUSED'])))
for e, rc, t in res:
    print('==', 'fused' if e else 'unfused', 'exit', rc)
    print(t)
sys.exit(any(rc for _, rc, _ in res))
