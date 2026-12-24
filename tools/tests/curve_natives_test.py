#!/usr/bin/env python3
"""wc14-nx (2026-12-24): the native of a player's speed plan (app/src/cpu/hot/wc14_curve_natives.h: SpeedPlan) against the generated
sub_82955020 and all it calls, on the PC, bit for bit (guest_pair.py).

The limits are the five sets of a real match (out/t/capt.py), those with their numbers moved, and some out of the shape the native
takes. Speeds, distances and targets: over their real ranges, on and next to the curves' own points, on and next to the distances
where a piece ends, none, tiny, huge. If the captured calls are there (out/capt*/curve.bin), all of them as they were.
Compared: the count, every point and the copies of the last one that fill its group of four, r3, r1, all other guest memory but the
dead stack, that a declined call wrote nothing, and that the pages the original marks are marked. Not: the result's entries after
that (the original leaves there what its stack had) and the four counters nobody reads. Run: py -E tools/tests/curve_natives_test.py [seed]
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261224

MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x40000u, kSp = kAt + 0x3F000u, kDead = kAt + 0x30000u;
constexpr uint32_t kSelf = kAt + 0x1000, kNow = kAt + 0x2000, kFar = kAt + 0x2100, kThen = kAt + 0x2200, kOut = kAt + 0x3000;
// A match's limits: speeds and times of the way up, (8 not used,) of the way down, the least and the most speed wanted.
static const uint32_t kReal[5][34] = {
  {0x00000000,0x3E19999A,0x3E99999A,0x3ED31982,0x3F02DADB,0x3F0A6FC6,0x3F1204AF,0x3F800000,0x00000000,0x40F61E50,0x41D5D2F0,0x4284AC0A,0x43205E36,0x4363CD7C,0x43939E62,0x449F7C26,
   0x3F800000,0x3F0CCCCD,0x3EE147AE,0x3E800000,0x3E400000,0x3E000000,0x3D800000,0x00000000,0x00000000,0x41F80000,0x422BAFB8,0x42775F70,0x428325AF,0x428A9BA6,0x4292119D,0x42998794,0x3D4CCCCD,0x3EEF2C72},
  {0x00000000,0x3DCCCCCD,0x3E2E147B,0x3E800000,0x3E99999A,0x3ECCCCCD,0x3F000000,0x3F800000,0x00000000,0x410EBEE0,0x41E182AC,0x42884B5E,0x42FA5E34,0x437DF672,0x43BF5EE4,0x4480544E,
   0x3F800000,0x3F0CCCCD,0x3EE147AE,0x3E800000,0x3E400000,0x3E000000,0x3D800000,0x00000000,0x00000000,0x42080000,0x4237AFB8,0x4289EAB4,0x429325AF,0x429C60AB,0x42A59BA6,0x42AED6A2,0x3D4CCCCD,0x3E8F8112},
  {0x00000000,0x3DE147AE,0x3E2E147B,0x3E800000,0x3EACCCCD,0x3ED9999A,0x3F033334,0x3F800000,0x00000000,0x40B26E98,0x41A3FB18,0x427B8520,0x4314999A,0x436A51EC,0x43A0051F,0x444767E0,
   0x3F800000,0x3F0CCCCD,0x3EE147AE,0x3E800000,0x3E400000,0x3E000000,0x3D800000,0x00000000,0x00000000,0x42080000,0x4237AFB8,0x4289EAB4,0x428F51EC,0x4294B924,0x429A205C,0x429F8794,0x3D4CCCCD,0x3E8F8112},
  {0x00000000,0x3E191D5C,0x3E9843F2,0x3ED074E3,0x3EFF3ABE,0x3F063A7F,0x3F0CD79D,0x3F800000,0x00000000,0x4148472A,0x4235337C,0x42CC1144,0x43509172,0x4389E105,0x43AB7952,0x44DEF2E1,
   0x3F800000,0x3F0CCCCD,0x3EE147AE,0x3E800000,0x3E400000,0x3E000000,0x3D800000,0x00000000,0x00000000,0x41FCCCCD,0x4233BFC6,0x42828C93,0x428AB7BF,0x4292E2EB,0x429B0E17,0x42A33943,0x3D4CCCCD,0x3EEF2C72},
  {0x00000000,0x3DE147AE,0x3E2E147B,0x3E800000,0x3EACCCCD,0x3ED9999A,0x3F033334,0x3F800000,0x00000000,0x40B26E98,0x41A3FB18,0x427B8520,0x4314999A,0x436A51EC,0x43A0051F,0x444767E0,
   0x3F800000,0x3F0CCCCD,0x3EE147AE,0x3E800000,0x3E400000,0x3E000000,0x3D800000,0x00000000,0x00000000,0x42080000,0x4237AFB8,0x4289EAB4,0x428F51EC,0x4294B924,0x429A205C,0x429F8794,0x3CCCCCCD,0x3E8F8112}};
static float AsF(uint32_t u) { float f; std::memcpy(&f, &u, 4); return f; }
static float Near(float f, int by) { uint32_t u; std::memcpy(&u, &f, 4); return f == 0 || by == 0 ? f : AsF(u + uint32_t(R(2 * by + 1)) - by); }
static void Four(uint32_t a, float f) { for (int i = 0; i < 4; ++i) F(a + 4 * i, f); }
static bool g_odd;  // the limits were made out of shape on purpose
static void Limits() {
  float v[34]; const uint32_t which = R(5);
  for (int i = 0; i < 34; ++i) v[i] = AsF(kReal[which][i]);
  if (R(2)) {  // other numbers, the same shape
    const float sy = 0.3f + 3 * Un(), sx = R(4) ? 0.2f + 4 * Un() : std::exp2(Un() * 16 - 12);
    for (int c = 0; c < 2; ++c) {
      float *y = v + 16 * c, *x = y + 8;
      for (int i = 1; i < 8; ++i) x[i] = x[i - 1] + 0.0011f + (AsF(kReal[which][16 * c + 8 + i]) - AsF(kReal[which][16 * c + 7 + i])) * sx * (R(8) ? 0.3f + Un() : 0.0f);
      if (c == 0) for (int i = 1; i < 8; ++i) y[i] = y[i - 1] + sy * (0.001f + 0.3f * Un());
      else { y[7] = R(3) ? 0.0f : 0.1f * Un() + 1e-6f; for (int i = 6; i >= 0; --i) y[i] = y[i + 1] + sy * (0.001f + 0.3f * Un()); }
      if (c == 0 && R(4) == 0) y[0] = 0.001f * Un() + 1e-8f;
    }
    v[32] = 0.2f * Un(); v[33] = v[32] + 2 * Un();
  }
  g_odd = R(40) == 0;
  for (uint32_t i = 0; i < 52; ++i) W(kSelf + 4 * i, uint32_t(rng()));
  W(kSelf + 192, 8); W(kSelf + 196, 8);
  if (g_odd) {
    static const uint32_t bad[] = {0x7F800000, 0xFF800000, 0x7FC00000, 0x80000000, 0x00000001, 0x80400000, 0xBF000000, 0x7F7FFFFF, 0x3F000000, 0};
    const uint32_t k = R(4);
    if (k == 0) W(kSelf + 192 + 4 * R(2), 2 + R(6));
    else if (k == 1) std::swap(v[R(32)], v[R(32)]);
    else if (k == 2) { const uint32_t i = R(31); v[i + 1] = v[i]; }
    else v[R(34)] = AsF(bad[R(10)]);
  }
  for (int i = 0; i < 8; ++i) F(kSelf + 4 * i, v[i]), F(kSelf + 32 + 4 * i, v[8 + i]), F(kSelf + 96 + 4 * i, v[16 + i]), F(kSelf + 128 + 4 * i, v[24 + i]);
  Four(kSelf + 160, v[32]); Four(kSelf + 176, v[33]);
}
// A speed: anywhere, or one of the curves' own, or next to it.
static float Speed() {
  const uint32_t at = kSelf + (R(2) ? 0 : 96), k = R(20);
  return k == 0 ? 0.0f : k < 5 ? Near(G(at + 4 * R(8)), R(3)) : k == 5 ? Near(G(kSelf + 176), R(2)) : k == 6 ? Un() * 5 : k == 7 ? 1e-6f * Un() : Un() * G(kSelf + 176) * 1.1f;
}
// The distance run between two speeds, in plain arithmetic: where the original compares.
static double Run(double from, double to) {
  const bool up = from < to; const uint32_t p = kSelf + (up ? 0 : 96); double sum = 0;
  for (int i = 0; i < 7; ++i) {
    double y0 = G(p + 4 * i), y1 = G(p + 4 * i + 4), x0 = G(p + 32 + 4 * i), x1 = G(p + 36 + 4 * i);
    if (!up) std::swap(y0, y1), std::swap(x0, x1);
    const double lo = up ? from : to, hi = up ? to : from; if (y1 <= lo || y0 >= hi) continue;
    const double a = std::max(y0, lo), b = std::min(y1, hi); sum += std::abs((a + b) / 2 * (b - a) / (y1 - y0) * (x1 - x0));
  }
  return sum;
}
static std::vector<uint8_t> before(kSize), want(kSize);
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize)) return 2;
  const std::vector<uint8_t> calls = argc > 1 ? File(argv[1]) : std::vector<uint8_t>(), image(M(kImage), M(kImage) + kImageSize);
  constexpr uint32_t kCall = 208 + 48; const uint32_t real = uint32_t(calls.size() / kCall);
  uint8_t* const m = M(kAt); uint64_t ran = 0, left[2] = {}, bad = 0, cards = 0, r_ran = 0, r_left = 0, points[17] = {}, why[8] = {}; uint64_t tick[2][2] = {}, tn[2] = {}, q;
  static PPCContext c0, c1;
  DWORD t0 = GetTickCount();
  for (uint32_t it = 0; it < real || GetTickCount() - t0 < @MS@; ++it) {
    if (it < real) t0 = GetTickCount();
    const bool is_real = it < real;
    std::memset(m, 0, 0x4000);
    if (is_real) {
      const uint8_t* p = calls.data() + it * kCall; g_odd = false;
      std::memcpy(M(kSelf), p, 208); std::memcpy(M(kNow), p + 208, 16); std::memcpy(M(kFar), p + 224, 16); std::memcpy(M(kThen), p + 240, 16);
    } else {
      Limits();
      const float a = Speed(), b = R(16) == 0 ? a : Speed(); const uint32_t k = R(12); float d;
      const float ca = std::min(std::max(a, G(kSelf)), G(kSelf + 28)), cb = std::min(std::max(b, G(kSelf + 160)), G(kSelf + 176));
      if (k == 0) d = 0; else if (k == 1) d = Un() * 1e-6f; else if (k == 2) d = std::exp2(Un() * 40 - 22);
      else if (k < 5) d = Near(float(Run(ca, cb)), 3);
      else if (k < 7) { const uint32_t p = kSelf + (ca < cb ? 0 : 96); d = Near(float(Run(ca, std::clamp(G(p + 4 * R(8)), std::min(ca, cb), std::max(ca, cb)))), 3); }
      else if (k < 10) d = float(Run(ca, cb)) * Un(); else d = Un() * 200;
      Four(kNow, a); F(kFar, d); Four(kThen, b);
      if (R(60) == 0) W(R(2) ? kNow : R(2) ? kFar : kThen, R(3) ? uint32_t(rng()) : 0x80000000u);
    }
    std::memset(&c0, 0, sizeof(c0));
    c0.fpscr.InitHost(); if (R(2)) c0.fpscr.enableFlushMode(); else c0.fpscr.disableFlushMode();
    c0.r1.u64 = kSp; c0.r3.u64 = kSelf; c0.r4.u64 = kNow; c0.r5.u64 = kFar; c0.r6.u64 = kThen; c0.r7.u64 = kOut; c0.r13.u64 = kAt; c1 = c0;
    std::memcpy(before.data(), m, kSize); std::memset(g_base, 1, 0x100000);
    g_who = "original"; q = __rdtsc(); __imp__sub_82955020(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    c0.fpscr.disableFlushModeUnconditional();
    std::memcpy(want.data(), m, kSize);
    const bool marked = g_base[kOut >> 12] == 0;
    std::memcpy(m, before.data(), kSize); std::memset(g_base, 1, 0x100000);
    std::memset(::wc14::match::g_tally, 0, sizeof(::wc14::match::g_tally));
    if (c1.fpscr.csr & 0x8040) c1.fpscr.enableFlushModeUnconditional();
    g_who = "native"; q = __rdtsc(); const bool ok = ::wc14::match::SpeedPlan(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    c1.fpscr.disableFlushModeUnconditional();
    if (!ok) {
      ++left[g_odd]; r_left += is_real;
      if (!g_odd) for (auto& t : ::wc14::match::g_tally[0]) for (int i = 0; i < 8; ++i) why[i] += t.why[i];
      if (std::memcmp(m, before.data(), kSize)) { ++bad; std::printf("a declined call wrote\n"); }
      continue;
    }
    ++ran; r_ran += is_real;
    const uint32_t none = !(G(kFar) > 0x1p-23f); if (q0 < 100000 && q1 < 100000) tick[none][0] += q0, tick[none][1] += q1, ++tn[none];
    const uint32_t o = kOut - kAt, n = BE(want.data() + o + 128), full = (n + 3) & ~3u;
    bool same = n >= 1 && n <= 16 && BE(m + o + 128) == n && c1.r3.u64 == c0.r3.u64 && c1.r1.u64 == kSp;
    if (same) same = !std::memcmp(m + o, want.data() + o, 4 * full) && !std::memcmp(m + o + 64, want.data() + o + 64, 4 * full);
    if (n <= 16) ++points[n];
    const bool rest = !std::memcmp(m, want.data(), o) && !std::memcmp(m + o + 144, want.data() + o + 144, kDead - kAt - o - 144);
    if (!same || !rest) if (++bad < 6) {
      std::printf("call %u: %s; now %a far %a then %a; points %u, native %u\n", it, same ? "other memory" : "the plan", G(kNow), G(kFar), G(kThen), n, BE(m + o + 128));
      for (uint32_t i = 0; i < full && i < 16; ++i) std::printf("   %2u  %08X %08X   %08X %08X\n", i, BE(want.data() + o + 4 * i), BE(m + o + 4 * i), BE(want.data() + o + 64 + 4 * i), BE(m + o + 64 + 4 * i));
    }
    if (marked && g_base[kOut >> 12] != 0) ++cards;
  }
  uint64_t image_bad = 0;
  for (uint32_t i = 0; i < kImageSize; i += 4) if (std::memcmp(image.data() + i, M(kImage) + i, 4)) { const uint32_t a = kImage + i; if ((a < 0x83CC24F0u || a >= 0x83CC2510u) && image_bad++ < 4) std::printf("the original wrote %08X\n", a); }
  std::printf("compared %llu, different %llu; left to the generated code: %llu of the odd limits, %llu others\n", ran, bad, left[1], left[0]);
  std::printf("  of these, a match's own calls: %llu compared, %llu left\n  reasons (others):", r_ran, r_left);
  for (int i = 0; i < 8; ++i) std::printf(" %llu", why[i]);
  std::printf("  (off, address, points, shape, inputs, outside, tie, lost)\n  points in the plan:");
  for (int i = 1; i < 17; ++i) if (points[i]) std::printf(" %d:%llu", i, points[i]);
  std::printf("\n  on this PC, cycles a call: %llu -> %llu; with no distance %llu -> %llu\n", tick[0][0] / (tn[0] | 1), tick[0][1] / (tn[0] | 1), tick[1][0] / (tn[1] | 1), tick[1][1] / (tn[1] | 1));
  std::printf("  the original's messages to nobody: %llu\n", g_cut);
  std::printf("  the result's page not marked: %llu; other writes of the original in the image: %llu; flush modes proved wrongly: %llu\n", cards, image_bad, g_flow_wrong);
  const bool fail = bad || cards || image_bad || ran - r_ran < 10000 || (real && r_left * 1000 > real);
  std::puts(fail ? "FAILED" : "OK");
  return fail;
}
'''

calls = b''.join(b[0][1][:208].ljust(208, b'\0') + b[1][1][:16] + b[2][1][:16] + b[3][1][:16] for _, b in gp.captured('curve'))
print(len(calls) // 256, 'calls of a match')
# 8294E4A0 prints a message into the original's own stack when its last check (of an area nobody uses) is off.
sys.exit(gp.both(MAIN, ['82955020'], SEED, {'calls.bin': calls}, cut=['8294E4A0']))
