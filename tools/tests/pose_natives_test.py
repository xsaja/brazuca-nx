#!/usr/bin/env python3
"""wc14-nx (2026-12-24): the native of a skeleton's pose (app/src/cpu/hot/wc14_pose_natives.h: SkeletonPose) against the generated
sub_825A5448 and all it calls, on the PC, bit for bit (guest_pair.py; the native through simde's NEON).

Skeletons: 2 to 100 bones in the clip, up to 255 in the model, with and without the second table of parents and the bind matrices,
branches and chains. Frames: quaternions like a clip's, any 16 bits, zeros, the two frames pointing apart; every combination of what
moves; between the frames from 0 to 1 and beyond. Shapes the native leaves to the generated code: bones out of order, twice, without a
place, children before their parents, another decoder, the bind pose alone. If the captured calls are there (out/capt*/pose.bin),
all of them as they were.
Compared: every byte of the guest memory but the dead stack (two NaNs are equal), r3, r1, that a declined call wrote nothing, and that
the pages the original marks are marked. Run: py -E tools/tests/pose_natives_test.py [seed]
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261224

MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x60000u, kSp = kAt + 0x5F000u, kDead = kAt + 0x58000u;
constexpr uint32_t kSelf = kAt + 0x100, kModel = kAt + 0x200, kMore = kAt + 0x300, kClip = kAt + 0x400, kOut = kAt + 0x20000, kTo = kAt + 0x30000;
constexpr uint32_t kPlace[8] = {kAt + 0x1000, kAt + 0x2000, kAt + 0x3000, kAt + 0x5000, kAt + 0x8000, kAt + 0xC000, kAt + 0x4000, kAt + 0x10000};
static uint32_t kFlags, kMap, kParents, kOwn, kA, kB, kList, kBind;  // these blocks can stand anywhere; most frames at 8 bytes
static uint32_t* const kBlock[8] = {&kFlags, &kMap, &kParents, &kOwn, &kA, &kB, &kList, &kBind};
static void H(uint32_t a, uint32_t v) { M(a)[0] = uint8_t(v >> 8); M(a)[1] = uint8_t(v); }
static uint32_t Half(float f) {  // near enough: a value of the frames
  uint32_t u; std::memcpy(&u, &f, 4); const int e = int(u >> 23 & 255) - 112; if (e <= 0) return u >> 16 & 0x8000; return (u >> 16 & 0x8000) | std::min(e, 31) << 10 | (u >> 13 & 0x3FF);
}
static uint32_t g_wild;
static uint32_t AnyHalf(float f) { const uint32_t k = g_wild ? R(g_wild) : 99; return k == 0 ? uint32_t(rng()) & 0xFFFF : k == 1 ? R(2) << 15 : k == 2 ? (R(2) << 15) | R(1024) : Half(f); }
static void Quat(uint32_t a, uint32_t b, bool two) {
  float q[4], n = 0; for (float& v : q) v = Un() * 2 - 1, n += v * v; n = std::sqrt(n) + 1e-6f;
  if (R(6) == 0) q[R(4)] *= 40;
  for (int i = 0; i < 4; ++i) H(a + 2 * i, AnyHalf(q[i] / n));
  if (!two) return;
  const float turn = R(3) ? 1.0f : -1.0f, far_ = R(4) ? 0.1f : 2.0f;
  for (int i = 0; i < 4; ++i) H(b + 2 * i, AnyHalf(turn * (q[i] / n + far_ * (Un() - 0.5f))));
}
static uint32_t g_odd;  // the shape was spoilt on purpose
struct Made { uint32_t count, total; double t, scale; uint32_t others; };
static Made Skeleton() {
  for (int i = 0; i < 8; ++i) *kBlock[i] = kPlace[i] + (i == 0 ? R(16) : i == 4 || i == 5 ? @ALIGN@ : i == 7 ? 4 * R(4) : 2 * R(8));
  Made s; g_odd = 0; g_wild = R(5) == 0 ? 8 + R(60) : 0;
  s.count = R(3) == 0 ? 2 + R(12) : 2 + R(99); s.total = R(2) ? s.count : s.count + R(256 - s.count);
  const bool list = R(2), bind = s.total != s.count || R(2), all_have = R(4) == 0;
  // the clip's bones: some of the model's, going up
  std::vector<uint32_t> place(s.total); for (uint32_t i = 0; i < s.total; ++i) place[i] = i;
  while (place.size() > s.count) place.erase(place.begin() + (R(5) ? 1 + R(uint32_t(place.size()) - 1) : R(uint32_t(place.size()))));
  std::vector<bool> moved(s.total); for (uint32_t i = 0; i < s.count; ++i) H(kMap + 2 * i, place[i]), moved[place[i]] = true;
  H(kParents, 0xFFFF); H(kList, R(2) ? 0 : 0xFFFF);
  for (uint32_t i = 1; i < s.total; ++i) {
    H(kParents + 2 * i, R(3) ? i - 1 : R(i));
    H(kList + 2 * i, moved[i] || all_have ? (R(30) ? R(300) : 0xFFFF) : (R(30) ? 0xFFFF : R(300)));
    if (list && M(kList + 2 * i)[0] == 0xFF && R(2)) H(kParents + 2 * i, uint32_t(rng()) & 0xFFFF);  // nobody looks at it
  }
  // the frames
  uint32_t a = kA + 14, b = kB + 14; const uint32_t moves = R(4);
  for (int i = 0; i < 3; ++i) { const float v = (Un() - 0.5f) * 40; F(kA + 4 * i, v); F(kB + 4 * i, R(4) ? v + Un() : (Un() - 0.5f) * 40); }
  for (uint32_t i = 0; i < s.count; ++i) {
    const uint32_t f = moves == 0 ? R(8) : moves == 1 ? 1 : R(12) == 0 ? R(8) : R(3) ? 1 : 0, c = kOwn + 20 * i;
    M(kFlags + i)[0] = uint8_t(f | (R(9) == 0 ? R(32) << 3 : 0));
    const float size = R(4) ? 1.0f : 0.2f + Un() * 2;
    for (int k = 0; k < 3; ++k) H(c + 2 * k, AnyHalf(size)), H(c + 14 + 2 * k, AnyHalf(R(3) ? (Un() - 0.5f) : 0.0f));
    Quat(c + 6, 0, false);
    if (f & 4) for (int k = 0; k < 3; ++k, a += 2, b += 2) H(a, AnyHalf(size + Un() * 0.1f)), H(b, AnyHalf(size + Un() * 0.1f));
    if (f & 1) Quat(a, b, true), a += 8, b += 8;
    if (f & 2) for (int k = 0; k < 3; ++k, a += 2, b += 2) H(a, AnyHalf(Un() - 0.5f)), H(b, AnyHalf(Un() - 0.5f));
  }
  s.others = R(3) ? 0 : R(2) ? 216 : R(230);
  for (uint32_t i = 0; i < s.others + 8; ++i, a += 2, b += 2) H(a, AnyHalf(Un() * 2 - 1)), H(b, AnyHalf(Un() * 2 - 1));
  for (uint32_t i = 0; i < 16 * s.total; ++i) { const float v = (i & 3) == 3 ? ((i & 15) == 15 ? 1.0f : 0.0f) : (Un() - 0.5f) * 2; F(kBind + 4 * i, v); F(kOut + 4 * i, v * 1.5f); }
  const uint32_t k = R(10);
  s.t = k == 0 ? 0.0 : k == 1 ? 1.0 : k == 2 ? 1.0 + Un() * 0.1 : k == 3 ? -0.1 * Un() : k == 4 ? double(rng() >> 11) * 0x1p-53 : double(Un());
  s.scale = R(3) ? 30.479999542236328 : R(2) ? 1.0 : R(2) ? 1.0 + 1e-9 : 0.1 + 50 * double(rng() >> 11) * 0x1p-53;
  W(kSelf + 4, bind ? kBind : 0); W(kSelf + 8, kModel); W(kSelf + 16, kMore); M(kSelf + 20)[0] = uint8_t(R(3) == 0);
  W(kModel + 8, s.count); W(kModel + 12, s.total); W(kModel + 20, kFlags); W(kModel + 28, kParents); W(kModel + 32, kMap); W(kModel + 36, list ? kList : 0);
  W(kMore + 60, s.others); W(kClip + 44, kOwn);
  if (R(25) == 0) {
    g_odd = 1 + R(5);
    const uint32_t e = R(s.count);
    if (g_odd == 1) { const uint32_t o = R(s.count), v = L(kMap + 2 * e) >> 16; H(kMap + 2 * e, L(kMap + 2 * o) >> 16); H(kMap + 2 * o, v); if (e == o) g_odd = 0; }
    else if (g_odd == 2 && e) H(kMap + 2 * e, L(kMap + 2 * e - 2) >> 16);
    else if (g_odd == 3 && e > 1) H(kMap + 2 * e, 0x8000 | R(0x8000));
    else if (g_odd == 4) { const uint32_t i = 1 + R(s.total - 1); H(kParents + 2 * i, i + R(s.total - i)); }
    else if (g_odd == 5) W(kClip + 44, 0);
    else g_odd = 0;
  }
  return s;
}
static std::vector<uint8_t> before(kSize), want(kSize);
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize)) return 2;
  for (int i = 0; i < 4; ++i) W(0x83C9A190u + 4 * i, i < 3 ? 0xFFFFFFFFu : 0);  // the game writes it at its start
  const std::vector<uint8_t> calls = argc > 1 ? File(argv[1]) : std::vector<uint8_t>(), image(M(kImage), M(kImage) + kImageSize);
  uint8_t* const m = M(kAt); uint64_t ran = 0, left[2] = {}, bad = 0, cards = 0, nans = 0, r_ran = 0, r_left = 0, bones = 0, why[8] = {}, tick[2] = {}, tb = 0, q; static PPCContext c0, c1;
  size_t at = 0; DWORD t0 = GetTickCount();
  for (uint32_t it = 0; at < calls.size() || GetTickCount() - t0 < @MS@; ++it) {
    if (at < calls.size()) t0 = GetTickCount();
    const bool real = at < calls.size(); Made s;
    std::memset(m, 0, 0x34000);
    if (real) {  // count, total, others, list?, bind?, sizes of the blocks; the two numbers; the blocks
      uint32_t h[22]; std::memcpy(h, calls.data() + at, 88); at += 88; double d[2]; std::memcpy(d, calls.data() + at, 16); at += 16;
      s = {h[0], h[1], d[0], d[1], h[2]}; g_odd = 0;
      for (int i = 0; i < 8; ++i) { std::memcpy(M(*kBlock[i] = kPlace[i] + h[14 + i]), calls.data() + at, h[5 + i]); at += h[5 + i]; }
      if (!h[4]) std::memcpy(M(kOut), M(kBind), h[12]);
      W(kSelf + 4, h[4] ? kBind : 0); W(kSelf + 8, kModel); W(kSelf + 16, kMore); M(kSelf + 20)[0] = uint8_t(h[13]);
      W(kModel + 8, s.count); W(kModel + 12, s.total); W(kModel + 20, kFlags); W(kModel + 28, kParents); W(kModel + 32, kMap); W(kModel + 36, h[3] ? kList : 0);
      W(kMore + 60, s.others); W(kClip + 44, kOwn);
    } else {
      s = Skeleton();
    }
    std::memset(&c0, 0, sizeof(c0));
    c0.fpscr.InitHost(); if (R(2)) c0.fpscr.enableFlushMode(); else c0.fpscr.disableFlushMode();
    c0.r1.u64 = kSp; c0.r3.u64 = kSelf; c0.r4.u64 = kA; c0.r5.u64 = kB; c0.r7.u64 = kOut; c0.r9.u64 = kClip; c0.r10.u64 = M(kSelf + 20)[0] ? 0 : R(2); c0.r13.u64 = kAt; W(kSp + 84, s.others ? kTo : 0);
    c0.f1.f64 = s.t; c0.f2.f64 = s.scale; c1 = c0;
    std::memcpy(before.data(), m, kSize); std::memset(g_base, 1, 0x100000);
    g_who = "original"; q = __rdtsc(); __imp__sub_825A5448(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    c0.fpscr.disableFlushModeUnconditional();
    std::memcpy(want.data(), m, kSize);
    uint8_t marked[kSize >> 12]; std::memcpy(marked, g_base + (kAt >> 12), sizeof(marked));
    std::memcpy(m, before.data(), kSize); std::memset(g_base, 1, 0x100000);
    std::memset(::wc14::match::g_tally, 0, sizeof(::wc14::match::g_tally));
    if (c1.fpscr.csr & 0x8040) c1.fpscr.enableFlushModeUnconditional();
    g_who = "native"; q = __rdtsc(); const bool ok = ::wc14::match::SkeletonPose(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    c1.fpscr.disableFlushModeUnconditional();
    if (!ok) {
      ++left[g_odd != 0]; r_left += real;
      if (!g_odd) for (auto& t : ::wc14::match::g_tally[1]) for (int i = 0; i < 8; ++i) why[i] += t.why[i];
      if (std::memcmp(m, before.data(), kSize)) { ++bad; std::printf("a declined call wrote\n"); }
      continue;
    }
    ++ran; r_ran += real; bones += s.total; if (q0 < 3000000 && q1 < 3000000) tick[0] += q0, tick[1] += q1, tb += s.total;
    bool diff = c1.r1.u64 != kSp || c1.r3.u64 != c0.r3.u64;
    for (uint32_t i = 0; i < kDead - kAt; i += 4) {
      if (!std::memcmp(m + i, want.data() + i, 4)) continue;
      const uint32_t x = BE(want.data() + i), y = BE(m + i);
      if ((x & 0x7FFFFFFF) > 0x7F800000 && (y & 0x7FFFFFFF) > 0x7F800000) { ++nans; continue; }
      if (bad < 8) std::printf("call %u%s: +%05X (bone %d, number %u) original %08X native %08X; %u of %u bones, others %u, list %d, t %a, scale %a, spoilt %u\n", it, real ? " (a match's)" : "", i,
                               i >= kOut - kAt && i < kTo - kAt ? int(i - (kOut - kAt)) / 64 : -1, i / 4 % 16, x, y, s.count, s.total, s.others, L(kModel + 36) != 0, s.t, s.scale, g_odd);
      diff = true; break;
    }
    bad += diff;
    for (uint32_t p = 0; p < sizeof(marked) - 9; ++p) if (!marked[p] && M(kAt >> 12)[p]) if (cards++ < 4) std::printf("page %X not marked\n", p);
  }
  uint64_t image_bad = 0;
  for (uint32_t i = 0; i < kImageSize; i += 4) if (std::memcmp(image.data() + i, M(kImage) + i, 4) && image_bad++ < 4) std::printf("the original wrote %08X\n", kImage + i);
  std::printf("compared %llu calls, %llu bones; different %llu; left to the generated code: %llu spoilt, %llu others\n", ran, bones, bad, left[1], left[0]);
  std::printf("  of these, a match's own calls: %llu compared, %llu left\n  reasons (others):", r_ran, r_left);
  for (int i = 0; i < 8; ++i) std::printf(" %llu", why[i]);
  std::printf("  (off, other, address, shape, order, overlap, mask)\n  NaNs with other bits %llu; pages not marked %llu; writes in the image %llu; flush modes proved wrongly %llu\n", nans, cards, image_bad, g_flow_wrong);
  std::printf("  on this PC (simde's NEON), cycles a bone: %llu -> %llu\n", tick[0] / (tb | 1), tick[1] / (tb | 1));
  const bool fail = bad || cards || image_bad || ran - r_ran < 1000 || r_left || left[0] * 10 > ran;
  std::puts(fail ? "FAILED" : "OK");
  return fail;
}
'''


def record(regs, blocks):
    u = lambda b, o: struct.unpack_from('>I', b, o)[0]
    b = [x[1] for x in blocks]
    me, model, more = b[1], b[2], b[3]
    n, total, lst, bind = u(model, 8), u(model, 12), u(model, 36), u(me, 4)
    parts = [b[5][:n], b[6][:2 * n], b[7][:2 * total], b[8][:20 * n + 32], b[9], b[10], b[11][:2 * total] if lst else b'', b[-1][:64 * total]]
    if len(parts[7]) != 64 * total or len(b[9]) > 0x4000:
        return b''
    where = [blocks[i][0] & 15 for i in (5, 6, 7, 8, 9, 10, 11, -1)]
    return struct.pack('<5I8II8I', n, total, u(more, 60), bool(lst), bool(bind), *map(len, parts), me[20], *where) + regs[344:360] + b''.join(parts)


calls = [record(*c) for c in gp.captured('pose')]
print(sum(map(bool, calls)), 'calls of a match')
if __name__ == '__main__':
    sys.exit(gp.both(MAIN.replace('@ALIGN@', os.environ.get('TEST_ALIGN', '(R(2) ? 8 * R(2) : 2 * R(8))')), ['825A5448'], SEED, {'calls.bin': b''.join(calls)}, extra=['-DWC14_POSE_NEON_TEST']))
