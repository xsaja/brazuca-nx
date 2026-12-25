#!/usr/bin/env python3
"""wc14-nx (2026-12-25): the natives of app/src/cpu/hot/wc14_bone_natives.h (BoneJoin, BoneSkin) against the generated sub_82FF6B78 and
sub_82FF6CA0 and all they call, on the PC, bit for bit (guest_pair.py; the natives through simde's NEON).

Invented skeletons of 1 to 260 bones: chains, branches, parents further on or beyond the last bone, bones without one; matrices like a
player's, of any size, with zeros of both signs, denormals, infinities and NaNs. And the calls the natives leave: one matrix for all, the
table of levels, more than 225 bones to be filled, addresses out of line, blocks that overlap.
Compared: all guest memory but the dead stack (two NaNs are equal), r1, that a declined call wrote nothing, and that the pages the
original marks are marked. Run: py -E tools/tests/bone_natives_test.py [seed]
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261225

MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x40000u, kSp = kAt + 0x3F000u, kDead = kAt + 0x38000u;
constexpr uint32_t kA = kAt + 0x1000, kB = kAt + 0x8000, kOut = kAt + 0x10000, kList = kAt + 0x20000, kUp = kAt + 0x21000;
static std::vector<uint8_t> before(kSize), want(kSize), marks(0x100000);
static void H(uint32_t a, uint32_t v) { M(a)[0] = uint8_t(v >> 8); M(a)[1] = uint8_t(v); }
static float Any(uint32_t kind) {
  if (kind == 0) return (Un() - 0.5f) * 4;
  if (kind == 1) { const uint32_t k = R(8); return k == 0 ? 0.0f : k == 1 ? -0.0f : k == 2 ? 1.0f : k == 3 ? -1.0f : (Un() - 0.5f) * 200; }
  if (kind == 2) { const uint32_t k = R(30); return k == 0 ? 1e-40f : k == 1 ? -1e-40f : k == 2 ? __builtin_inff() : k == 3 ? __builtin_nanf("") : std::ldexp(Un() - 0.5f, int(R(250)) - 125); }
  return std::ldexp(Un() - 0.5f, int(R(40)) - 20);
}
struct Sum { const char* name; uint64_t ran, left, meant, wrong, bad, cards, nans, bones, t0, t1; };
int main() {
  if (!Memory(kAt, kSize)) return 1;
  static PPCContext c0, c1;
  Sum S[2] = {{"join"}, {"skin"}};
  const DWORD t = GetTickCount(); uint8_t* const m = M(kAt);
  for (uint32_t it = 0; GetTickCount() - t < @MS@ / 4 || S[0].ran < 3000 || S[1].ran < 3000; ++it) {
    const uint32_t which = it & 1, n = R(8) == 0 ? 1 + R(260) : 1 + R(100), kind = R(4); Sum& s = S[which];
    for (uint32_t i = 0; i < 16 * 262; ++i) { F(kA + 4 * i, Any(kind)); F(kB + 4 * i, Any(kind)); W(kOut + 4 * i, uint32_t(rng())); }
    if (R(3)) for (uint32_t i = 0; i < n; ++i) for (uint32_t r = 0; r < 4; ++r) F(kA + 64 * i + 16 * r + 12, r == 3), F(kB + 64 * i + 16 * r + 12, r == 3);
    for (uint32_t i = 0; i < 262; ++i) {
      H(kList + 2 * i, R(5) ? 0xFFFF : R(300)); H(kUp + 2 * i, R(3) ? (i ? i - 1 : 0) : R(6) ? R(i + 1) : R(262));
    }
    std::memset(&c0, 0, sizeof(c0)); c0.fpscr.InitHost(); c0.fpscr.enableFlushModeUnconditional();
    c0.r1.u64 = kSp; c0.r13.u64 = kAt;
    bool odd = false;  // a call the native has to leave
    const uint32_t o = R(24);
    if (which == 0) {
      c0.r3.u64 = n; c0.r4.u64 = kList; c0.r5.u64 = kUp; c0.r6.u64 = kA; c0.r7.u64 = kOut;
      if (o == 0) c0.r4.u64 = 0, odd = true;
      if (o == 1) c0.r5.u64 = 0, odd = true;
      if (o == 2) { const uint32_t k = R(4); c0.r7.u64 = kA + 64 * k; odd |= k < n; }
      if (n < 2) odd = true;
    } else {
      c0.r3.u64 = n; c0.r4.u64 = R(2); c0.r7.u64 = R(2); c0.r8.u64 = kA; c0.r9.u64 = kB; W(kSp + 100, kOut); W(kSp + 84, 0); W(kSp + 92, 0);
      if (n > 225 && c0.r7.u32) odd = true;
      if (o == 0) c0.r5.u64 = 1, odd = true;
      if (o == 1) c0.r6.u64 = 1, odd = true;
      if (o == 2) { const uint32_t k = R(8); W(kSp + 100, kB + 16 * k); odd |= k < 4 * n; }
    }
    c1 = c0;
    std::memcpy(before.data(), m, kSize); std::memset(g_base, 1, 0x100000);
    g_who = "original"; uint64_t q = __rdtsc(); (which ? __imp__sub_82FF6CA0 : __imp__sub_82FF6B78)(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    std::memcpy(want.data(), m, kSize); std::memcpy(marks.data(), g_base, 0x100000);
    std::memcpy(m, before.data(), kSize); std::memset(g_base, 1, 0x100000);
    c1.fpscr.disableFlushModeUnconditional();
    g_who = "native"; q = __rdtsc(); const bool ok = which ? ::wc14::match::BoneSkin(c1, g_base) : ::wc14::match::BoneJoin(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    if (!ok) {
      ++(odd ? s.meant : s.left);
      if (std::memcmp(m, before.data(), kSize)) ++s.bad, std::printf("%s: a declined call wrote\n", s.name);
      continue;
    }
    if (odd) ++s.wrong;
    ++s.ran; s.bones += n; s.t0 += q0, s.t1 += q1;
    bool diff = c1.r1.u64 != kSp;
    for (uint32_t i = 0; i < kDead - kAt; i += 4) {
      if (!std::memcmp(m + i, want.data() + i, 4)) continue;
      const uint32_t x = BE(want.data() + i), y = BE(m + i);
      if ((x & 0x7FFFFFFF) > 0x7F800000 && (y & 0x7FFFFFFF) > 0x7F800000) { ++s.nans; continue; }
      if (s.bad < 6) std::printf("%s: call %u, %u bones, kind %u: +%05X original %08X native %08X\n", s.name, it, n, kind, i, x, y);
      diff = true; break;
    }
    s.bad += diff;
    for (uint32_t p = kAt >> 12; p < kDead >> 12; ++p) if (!marks[p] && g_base[p]) { ++s.cards; break; }
  }
  bool fail = false;
  for (const Sum& s : S) {
    std::printf("%s: compared %llu calls, %llu bones; different %llu; left %llu (and %llu meant to be); taken and not meant to be %llu; pages not marked %llu; NaNs with other bits %llu; cycles a bone %llu -> %llu\n",
                s.name, s.ran, s.bones, s.bad, s.left, s.meant, s.wrong, s.cards, s.nans, s.t0 / s.bones, s.t1 / s.bones);
    fail |= s.bad || s.cards || s.left || s.wrong || s.ran < 3000 || s.meant < 50;
  }
  std::puts(fail ? "FAILED" : "OK");
  return fail;
}
'''

if __name__ == '__main__':
    sys.exit(gp.both(MAIN, ['82FF6B78', '82FF6CA0'], SEED, extra=['-DWC14_POSE_NEON_TEST']))
