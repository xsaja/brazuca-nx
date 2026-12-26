#!/usr/bin/env python3
"""wc14-nx (2026-12-25): the native of app/src/cpu/hot/wc14_run_natives.h (Run) against the generated sub_8328FE28 and all it calls, on
the PC, bit for bit (guest_pair.py), with the Switch's floats: the only ones it runs with.

The calls of a real match (out/capt3, out/capt4: run.bin; the table of turns from out/capt5's memory, both git-ignored; without them
only the invented ones), those calls with some of their numbers changed, and invented ones: any place, speed and angle, zeros of both
signs, other tables, vectors that are not one number four times, addresses out of line or on top of each other.
Compared: all guest memory but the dead stack (two NaNs are equal), r1, r3, that a declined call wrote nothing, the pages marked.
Run: py -E tools/tests/run_native_test.py [seed]
"""
import concurrent.futures as cf, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261225


def real():
    calls = []
    for regs, blocks in gp.captured('run', ('out/capt3', 'out/capt4')):
        b = [x[1] for x in blocks]
        calls.append(b''.join(b[:5]) + b[5][:304])
    table = b''
    at = gp.ROOT + '/out/capt5/mem'
    if calls and os.path.exists(at + '.bin'):
        pages = [int(x, 16) for x in open(at + '.txt').read().split()]
        with open(at + '.bin', 'rb') as f:
            f.seek(pages.index(0x431A0000) * 65536 + 0xADC0)
            table = f.read(40 + 1331)
    return {'run.bin': b''.join(calls) if table else b'', 'table.bin': table}


# The plan's own message about an area that is off (invented curves): that call is not compared.
OLD = 'std::printf("an indirect call to %08X\\n", to); std::exit(5);'
assert OLD in gp.PRELUDE
gp.PRELUDE = gp.PRELUDE.replace(OLD, 'std::longjmp(g_skip, 1);')
gp.PRELUDE = gp.PRELUDE.replace('#include <cmath>', '#include <cmath>\n#include <csetjmp>\nstatic jmp_buf g_skip;')
gp.LOST_DOES = 'std::longjmp(g_skip, 1);'

MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x10000u, kSp = kAt + 0xF000u, kDead = kAt + 0xE000u;
constexpr uint32_t kTab = kAt + 0x8000, kSelf = kAt + 0x400, kV = kAt + 0x100;
static std::vector<uint8_t> before(kSize), want(kSize), marks(kSize >> 12);
static void Four(uint32_t a, float f) { for (int i = 0; i < 4; ++i) F(a + 4 * i, f); }
static float Odd() { const uint32_t k = R(12); return k == 0 ? 0.0f : k == 1 ? -0.0f : k == 2 ? 1e-40f : k == 3 ? 1e-6f : k == 4 ? __builtin_inff() : k == 5 ? __builtin_nanf("") : std::ldexp(Un() - 0.5f, int(R(80)) - 40); }
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize) || argc < 3) return 1;
  static const auto run = File(argv[1]), table = File(argv[2]);
  static const uint64_t calls = run.size() / 384;
  static PPCContext c0, c1;
  static uint8_t* const m = M(kAt);
  static uint64_t ran[3] = {}, left[3] = {}, bad = 0, cards = 0, wrote = 0, nans = 0, t0 = 0, t1 = 0, tp = 0, n_time = 0;
  static uint64_t skipped, it;
  static DWORD t; t = GetTickCount();
  for (int i = 0; i < 4; ++i) W(0x83D06C20 + 4 * i, 0x40490FDA);
  // Tables the game fills when it starts (seen in a match's memory): how lanes are moved, which are kept.
  for (uint32_t i = 0; i < 64; ++i) M(0x83CC2470)[i] = uint8_t(i);
  for (uint32_t k = 0; k < 4; ++k) W(0x83C9A170 + 4 * k, 0x0004080C);
  if (std::fabs(G(0x8217DE7C) - 6.2831855f) > 1e-6f) return 7;
  if (setjmp(g_skip)) ++skipped, ++it;
  for (; it < calls * 4 || GetTickCount() - t < @MS@ / 2; ++it) {
    const uint32_t kind = it < calls * 4 ? 0 : calls ? 1 + R(2) : 2;
    for (uint32_t i = 0; i < 0x2000; i += 4) W(kAt + i, uint32_t(rng()));
    if (kind < 2) {
      const uint8_t* const p = run.data() + 384 * (kind ? rng() % calls : it % calls);
      for (int k = 0; k < 5; ++k) std::memcpy(M(kV + 0x20 * k), p + 16 * k, 16);
      std::memcpy(M(kSelf), p + 80, 304);
      std::memcpy(M(kTab), table.data(), table.size());
    } else {
      Four(kV, Un() * (R(4) ? 0.6f : 1.2f)); Four(kV + 0x20, (Un() - 0.5f) * 6.2831f); Four(kV + 0x80, Un() * (R(4) ? 0.6f : 3));
      const float wide = R(3) ? 120.0f : 4.0f;
      for (int k = 0; k < 4; ++k) F(kV + 0x40 + 4 * k, (Un() - 0.5f) * wide), F(kV + 0x60 + 4 * k, (Un() - 0.5f) * wide);
      F(kV + 0x44, 0), F(kV + 0x64, 0);
      const float grow = 1 + Un() * 8, slow = 20 + Un() * 40;
      static const float ys[8] = {0, .15f, .3f, .42f, .51f, .54f, .57f, 1}, yb[8] = {1, .55f, .44f, .25f, .1875f, .125f, .0625f, 0};
      for (int i = 0; i < 76; ++i) W(kSelf + 4 * i, 0);
      for (int i = 0; i < 8; ++i) F(kSelf + 4 * i, ys[i]), F(kSelf + 96 + 4 * i, yb[i]), F(kSelf + 32 + 4 * i, float(i * i) * grow + float(i)), F(kSelf + 128 + 4 * i, slow * i / (1 + .1f * i));
      Four(kSelf + 160, .05f); Four(kSelf + 176, .2f + Un() * .8f); W(kSelf + 192, 8); W(kSelf + 196, 8); W(kSelf + 272, 8);
      for (int i = 0; i < 8; ++i) F(kSelf + 208 + 4 * i, ys[i] * .6f), F(kSelf + 240 + 4 * i, .1745f / (1 + i));
      const uint32_t side = R(4) ? 11 : 2 + R(13), layers = R(4) ? side : 2 + R(13);
      for (int i = 0; i < 10; ++i) W(kTab + 4 * i, 0);
      F(kTab + 8, float(layers - 1) / 3.1415927f), F(kTab + 12, float(side - 1)), F(kTab + 16, (layers - 1) * 0.9999999f), F(kTab + 20, (side - 1) * 0.9999999f);
      W(kTab + 32, layers), W(kTab + 36, side);
      const bool steps = R(2);
      for (uint32_t z = 0; z < layers; ++z) for (uint32_t i = 0; i < side * side; ++i) M(kTab + 40 + z * side * side + i)[0] = uint8_t(steps ? z * i / 4 : R(R(4) ? 60 : 256));
    }
    if (kind) {
      if (kind == 1) W(kSelf + 288, kTab);
      const uint32_t o = R(16);  // one thing out of the ordinary, or the number changed a little
      if (o == 0) F(kV + 0x20 * R(5) + 4 * R(4), Odd());
      if (o == 1) Four(kV + 0x20 * R(5), Odd());
      if (o == 2) F(kV + 0x60, G(kV + 0x40));
      if (o == 3) F(kV + 0x68, G(kV + 0x48));
      if (o == 4) std::memcpy(M(kV + 0x60), M(kV + 0x40), 16);
      if (o == 5) F(kSelf + 28 * R(2), Odd());
      if (o == 6) F(kTab + 8 + 4 * R(4), Odd());
      if (o == 7) for (int k = 0; k < 3; k += 2) F(kV + 0x60 + 4 * k, G(kV + 0x40 + 4 * k) + (Un() - .5f) * .001f);
      if (o == 8) Four(kV + 0x20, float(R(9)) * 0.7853982f - 3.1415927f);
      if (o >= 9) { Four(kV, G(kV) * (.5f + Un())); Four(kV + 0x20, (Un() - .5f) * 6.2831f); F(kV + 0x60, G(kV + 0x60) + (Un() - .5f) * 20); }
    }
    W(kSelf + 288, R(400) || !kind ? kTab : 0);
    std::memset(&c0, 0, sizeof(c0)); c0.fpscr.InitHost(); c0.fpscr.enableFlushModeUnconditional();
    c0.r1.u64 = kSp; c0.r13.u64 = kAt; c0.r3.u64 = kAt + 0x200; c0.r4.u64 = kV; c0.r5.u64 = kV + 0x20; c0.r6.u64 = kV + 0x40; c0.r7.u64 = kV + 0x60;
    c0.r8.u64 = kV + 0x80; c0.r9.u64 = kSelf; c0.r10.u64 = kAt + 0x220; W(kSp + 84, kAt + 0x240);
    if (kind && !R(40)) {  // on top of each other, out of line, or none
      const uint32_t w = R(3), a = R(3) ? kV + 0x20 * R(5) : R(3) ? kSelf + 16 * R(18) : R(2) ? kAt + 0x204 : 0;
      if (w == 0 && a) c0.r3.u64 = a; else if (w == 1) c0.r10.u64 = a; else W(kSp + 84, a);
    }
    c1 = c0;
    std::memcpy(before.data(), m, kSize); std::memset(g_base + (kAt >> 12), 1, kSize >> 12);
    if (R(2)) c1.fpscr.disableFlushModeUnconditional(); else c1.fpscr.enableFlushModeUnconditional();
    // The native first: with some calls it leaves the original would run out of its memory.
    g_who = "native"; uint64_t q = __rdtsc(); const bool ok = ::wc14::match::Run(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    if (!ok) {
      ++left[kind];
      if (std::memcmp(m, before.data(), kSize)) ++wrote;
      continue;
    }
    std::memcpy(want.data(), m, kSize); std::memcpy(marks.data(), g_base + (kAt >> 12), kSize >> 12);
    std::memcpy(m, before.data(), kSize); std::memset(g_base + (kAt >> 12), 1, kSize >> 12);
    c0.fpscr.enableFlushModeUnconditional();  // the processor as c0 says it is
    g_who = "original"; q = __rdtsc(); __imp__sub_8328FE28(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    ++ran[kind];
    bool diff = c1.r1.u64 != kSp || c1.r3.u32 != c0.r3.u32;
    for (uint32_t i = 0; i < kDead - kAt; i += 4) {
      if (!std::memcmp(m + i, want.data() + i, 4)) continue;
      const uint32_t y = BE(want.data() + i), x = BE(m + i);
      if ((x & 0x7FFFFFFF) > 0x7F800000 && (y & 0x7FFFFFFF) > 0x7F800000) { ++nans; continue; }
      if (bad < 8) std::printf("call %llu kind %u: +%05X original %08X native %08X\n", it, kind, i, x, y);
      diff = true; break;
    }
    bad += diff;
    for (uint32_t p = kAt >> 12; p < kDead >> 12; ++p) if (marks[p - (kAt >> 12)] && !g_base[p]) { ++cards; break; }
    if (kind == 0) {
      PPCContext c2 = c0; const uint32_t sp = kSp - 800;
      c2.r1.u64 = sp; c2.r3.u64 = kSelf; c2.r4.u64 = sp + 112; c2.r5.u64 = sp + 144; c2.r6.u64 = kV + 0x80; c2.r7.u64 = sp + 400;
      q = __rdtsc(); __imp__sub_82955020(c2, g_base); tp += __rdtsc() - q; t0 += q0, t1 += q1, ++n_time;
    }
  }
  if (n_time) std::printf("real calls: original %llu cycles, native %llu, of both the plan's %llu\n", t0 / n_time, t1 / n_time, tp / n_time);
  std::printf("compared: real %llu (left %llu), real changed %llu (left %llu), invented %llu (left %llu)\n", ran[0], left[0], ran[1], left[1], ran[2], left[2]);
  std::printf("different %llu; declined and wrote %llu; pages not marked %llu; NaNs with other bits %llu; the plan gave up in %llu\nleft for:", bad, wrote, cards, nans, skipped);
  static const char* const why[] = {"off", "address", "inputs", "table", "angle", "near"};
  for (uint32_t k = 0; k < 6; ++k) { uint64_t n = 0; for (auto& s : ::wc14::match::g_tally[::wc14::match::kRuns]) n += s.why[k]; std::printf(" %s %llu", why[k], n); }
  const bool fail = bad || wrote || cards || skipped * 20 > ran[1] + ran[2] || ran[2] < 100000 || (calls && (left[0] * 20 > calls * 4 || ran[1] < 100000));
  std::printf("\n%s\n", fail ? "FAILED" : "OK");
  return fail;
}
'''

if __name__ == '__main__':
    files = real()
    print(len(files['run.bin']) // 384, 'calls of a real match')
    have, lost = gp.originals(['8328FE28', '82955020'])
    with cf.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda s: gp.run(MAIN, have, lost, s, ['-DTEST_SWITCH'], files), (SEED, SEED + 1, SEED + 2)))
    for rc, text in res:
        print(text)
    sys.exit(int(any(rc for rc, _ in res)))
