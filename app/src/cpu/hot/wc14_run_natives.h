// wc14-nx (2026-12-25; docs/wc14-notes.md): sub_8328FE28, how a player gets to a place far off: which way to turn, how much of the
// turn is done and how far he is by then, how long that takes and how fast he is at the end. 3 points of a core in the workers.
//
// The original holds every number four times over in vectors, and of a real match's calls 96 in 100 take one of its two ways: the
// place is farther than the turn needs (4,500 calls, out/t/runpath.py). That way is here with one number for each four; the other
// one, and any call out of the usual shape, is left to the generated code before anything is written.
//
// The same bits (tools/tests/run_native_test.py, with a real match's calls): the original's arithmetic, operation by operation, but
// for 1 / x, a division here (heading::Inverse says why). The plan of the run is sub_82955020's (SpeedPlan), called as before.
// Not reproduced: the volatile registers and the dead stack below the caller's frame.
// tools/match_natives.py puts the call in place. Key: wc14_hand_runs (wc14_match_natives.cpp).
#pragma once
#include <cstdint>
#include <cstring>

REX_EXTERN(sub_82955020);

namespace wc14::match {

namespace runs {

enum : uint32_t { kOk = 0, kOff, kAddress, kInputs, kTable, kAngle, kNear };

constexpr float kPi = heading::kPi, kTurn = 0x1.921fb6p+2f, kHalf = heading::kHalf, kNone = 0x1p-16f;  // 82 17 DE 6C
constexpr float kLow = 0x1.99999ap-6f, kFull = 255.0f, kFar = 1000.0f, kStep = 0x1.555556p-4f;      // 82 0F 8A 1C, 82 05 AE 34

[[gnu::always_inline]] inline float Abs(float f) { return __builtin_fabsf(f); }
// The number all four of the vector are, or false.
[[gnu::always_inline]] inline bool One(const uint8_t* p, float& f) {
  const uint32_t u = U32(p);
  f = FloatOf(u);
  return ((U32(p + 4) ^ u) | (U32(p + 8) ^ u) | (U32(p + 12) ^ u)) == 0;
}
// An angle's way around the circle, once, and cut to it. `top`: the game's own number just below pi.
[[gnu::always_inline]] inline float Wrap(float d, float top) {
  const float less = d - kTurn, more = d + kTurn, a = d >= kPi ? less : d, b = d >= -kPi ? a : more, m = b > -kPi ? b : -kPi;
  return m < top ? m : top;
}

// sub_82D13858: how far he goes until he has turned by `turn`, from a table of bytes (by the turn, the speed, the time).
[[gnu::always_inline]] inline bool Reach(const uint8_t* t, uint32_t bytes, float time, float speed, float turn, float& reach) {
  const float by = F32(t + 8), per = F32(t + 12), most_turn = F32(t + 16), most = F32(t + 20);
  const uint32_t layers = U32(t + 32), side = U32(t + 36);
  if (side - 2u > 62u || layers - 2u > 62u || layers * side * side > bytes) [[unlikely]] return false;
  if (!curves::Plain(by) || !curves::Plain(per) || !(most_turn >= 0.0f && most_turn < float(layers - 1u)) || !(most >= 0.0f && most < float(side - 1u)))
    [[unlikely]] return false;
  const auto least = [](float a, float b) { return a < b ? a : b; };
  const float x = least(time * per, most), y = least(speed * per, most), z = least(turn * by, most_turn);
  const uint32_t ix = uint32_t(int32_t(x)), iy = uint32_t(int32_t(y)), iz = uint32_t(int32_t(z));  // none is below 0
  const float fx = x - float(int32_t(ix)), fy = y - float(int32_t(iy)), fz = z - float(int32_t(iz));
  const uint8_t* const p = t + 40 + (iz * side + iy) * side + ix;
  const uint32_t up = side * side;
  const auto four = [&](uint32_t q) {
    return simde_mm_cvtepi32_ps(simde_mm_setr_epi32(p[q], p[q + side], p[q + up], p[q + up + side]));
  };
  const V a = four(0), v = REX_VMADDFP(simde_mm_sub_ps(four(1), a), Splat(fx), a);
  const V low = simde_mm_movelh_ps(simde_mm_shuffle_ps(v, v, 0x08), v), high = simde_mm_shuffle_ps(v, v, 0x0D);  // [0, 2], [1, 3]
  const V e = REX_VMADDFP(simde_mm_sub_ps(high, low), Splat(fy), low);
  const float e0 = simde_mm_cvtss_f32(e), e1 = simde_mm_cvtss_f32(simde_mm_shuffle_ps(e, e, 0x55));
  const float r = curves::Madd(e1 - e0, fz, e0);
  reach = kNone > turn || kLow > speed ? 0.0f : r >= kFull ? kFar : r * kStep;
  return true;
}

// sub_8241E140: the cosine and the sine of x, side by side. The powers of x as the original makes them.
[[gnu::always_inline]] inline void Circle(float x, float& cosine, float& sine) {
  alignas(16) static constexpr float k[11][4] = {  // 82 00 3E 50 to 82 00 3E AF: the sine's, the cosine's
      {-0x1.555556p-3f, -0x1p-1f},
      {0x1.111112p-7f, 0x1.555556p-5f},
      {-0x1.a01a02p-13f, -0x1.6c16c2p-10f},
      {0x1.71de3ap-19f, 0x1.a01a02p-16f},
      {-0x1.ae6456p-26f, -0x1.27e4fcp-22f},
      {0x1.612462p-33f, 0x1.1eed9p-29f},
      {-0x1.ae7f3ep-41f, -0x1.93974ap-37f},
      {0x1.952c78p-49f, 0x1.ae7f3ep-45f},
      {-0x1.2f49b4p-57f, -0x1.682786p-53f},
      {0x1.71b8fp-66f, 0x1.e542bap-62f},
      {-0x1.761b42p-75f, -0x1.0ce396p-70f}};
  const float n = simde_mm_cvtss_f32(simde_mm_round_ps(simde_mm_set_ss(x * 0x1.45f306p-3f), SIMDE_MM_FROUND_TO_NEAREST_INT | SIMDE_MM_FROUND_NO_EXC));
  const float r = simde_mm_cvtss_f32(REX_VNMSUBFP(simde_mm_set_ss(kTurn), simde_mm_set_ss(n), simde_mm_set_ss(x)));
  const float x2 = r * r, x3 = x2 * r, x4 = x2 * x2, x5 = x3 * x2, x6 = x3 * x3, x7 = x4 * x3, x8 = x4 * x4, x9 = x5 * x4, x10 = x5 * x5;
  const float x11 = x6 * x5, x12 = x6 * x6;
  const float p[11][2] = {{x3, x2}, {x5, x4}, {x7, x6}, {x9, x8}, {x11, x10}, {x7 * x6, x12}, {x8 * x7, x7 * x7}, {x9 * x8, x8 * x8},
                          {x10 * x9, x9 * x9}, {x11 * x10, x10 * x10}, {x12 * x11, x11 * x11}};
  V v = simde_mm_setr_ps(r, 1.0f, 0.0f, 0.0f);
#pragma GCC unroll 11
  for (uint32_t i = 0; i < 11; ++i) v = REX_VMADDFP(simde_mm_load_ps(k[i]), simde_mm_setr_ps(p[i][0], p[i][1], 0.0f, 0.0f), v);
  sine = simde_mm_cvtss_f32(v);
  cosine = simde_mm_cvtss_f32(simde_mm_shuffle_ps(v, v, 0x55));
}

[[gnu::always_inline]] inline uint32_t Go(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kRuns)) [[unlikely]] return kOff;
  using ::banjo::hot::Raw;
  const uint32_t out = ctx.r3.u32, now = ctx.r4.u32, face = ctx.r5.u32, from = ctx.r6.u32, to = ctx.r7.u32, time = ctx.r8.u32, self = ctx.r9.u32;
  const uint32_t place = ctx.r10.u32, r1 = ctx.r1.u32;
  if ((out | now | face | from | to | time | self | place | r1) & 15u) [[unlikely]] return kAddress;
  if (!Good(out, 16) || !Good(now, 16) || !Good(face, 16) || !Good(from, 16) || !Good(to, 16) || !Good(time, 16) || !Good(self, 304) ||
      !Good(place, 16) || !Good(r1 - 800u, 900)) [[unlikely]]
    return kAddress;
  const uint32_t speed = U32(Raw(base, r1 + 84)), table = U32(Raw(base, self + 288));
  if ((speed & 15u) || !Good(speed, 16) || (table & 3u) || !Good(table, 4096)) [[unlikely]] return kAddress;
  // The original writes its first result before it has read everything.
  if (out == face || out == from || out == time || out == place || out == speed || place == speed || place == time || Meet(out, 16, self, 304) ||
      Meet(place, 16, self, 304)) [[unlikely]]
    return kAddress;

  ctx.fpscr.enableFlushMode();
  const uint8_t* const me = Raw(base, self);
  const float low = F32(me), high = F32(me + 28), top = F32(Raw(base, 0x83D06C20u));
  float v, h, t;
  if (!One(Raw(base, now), v) || !One(Raw(base, face), h) || !One(Raw(base, time), t) || !curves::Plain(low) || !curves::Plain(high) ||
      !curves::Plain(v) || !curves::Plain(t) || !(Abs(h) < 16.0f) || !(top > 3.0f && top < kPi)) [[unlikely]]
    return kInputs;
  const float m = low > v ? low : v, v0 = high < m ? high : m;

  // How far it is, and which way.
  const V at = LoadR(Raw(base, from)), way = simde_mm_sub_ps(LoadR(Raw(base, to)), at);
  const float dx = simde_mm_cvtss_f32(way), dz = simde_mm_cvtss_f32(simde_mm_movehl_ps(way, way)), z = -dz;
  if (!(Abs(dx) < 0x1p40f) || !(Abs(dz) < 0x1p40f)) [[unlikely]] return kInputs;
  const V square = simde_mm_dp_ps(way, way, 0x7F), one = Splat(1.0f), half = Splat(0.5f);
  V root = REX_VRSQRTEFP(square);
  root = REX_VMADDFP(simde_mm_mul_ps(root, half), REX_VNMSUBFP(square, simde_mm_mul_ps(root, root), one), root);
  root = REX_VMADDFP(simde_mm_mul_ps(root, half), REX_VNMSUBFP(square, simde_mm_mul_ps(root, root), one), root);
  const float length2 = simde_mm_cvtss_f32(square), length = length2 == 0.0f ? 0.0f : simde_mm_cvtss_f32(simde_mm_mul_ps(square, root));
  if (!(length < 0x1p20f)) [[unlikely]] return kInputs;
  float aim = h;
  bool odd = false;
  if (Abs(dx) > kNone || Abs(dz) > kNone) [[likely]] {
    const uint32_t sign = BitsOf(z) & 0x80000000u;
    if (dx == 0.0f) {
      aim = FloatOf(BitsOf(kHalf) | sign);
    } else {
      if (Abs(dx) < 0x1p-100f) [[unlikely]] return kAngle;
      const float y = curves::Madd(z, heading::Inverse(dx, odd), 0.0f);
      if (!(Abs(y) < 0x1p100f)) [[unlikely]] return kAngle;
      aim = heading::Arctangent(y, odd);
      if (0.0f > dx) aim = FloatOf(BitsOf(kPi) | sign) + aim;
    }
  }
  if (odd) [[unlikely]] return kAngle;
  aim = aim < top ? aim : top;
  const float turn = Wrap(aim - h, top);

  float reach;
  if (!Reach(Raw(base, table), 4096 - 40, t, v0, Abs(turn), reach)) [[unlikely]] return kTable;
  if (!(length >= reach)) [[unlikely]] return kNear;  // he turns on the spot: the generated code

  // The part of the turn he does on the way there, and where he is after it.
  float part = 0.5f;
  if (length > 0.0f) [[likely]] {
    part = heading::Inverse(length, odd) * reach;
    if (odd) [[unlikely]] return kAngle;
  }
  const float then = Wrap(curves::Madd((h + turn) - h, part, h), top);
  float cosine, sine;
  Circle(then, cosine, sine);
  const V there = REX_VMADDFP(Splat(reach), simde_mm_setr_ps(cosine, 0.0f, -sine, cosine), at);

  // The run until there: sub_82955020, in the original's frame.
  const uint32_t sp = r1 - 800u, plan = sp + 400u;
  uint8_t* const frame = Raw(base, sp);
  PutU32(frame, r1);
  StoreR(frame + 112, Splat(v0));
  StoreR(frame + 144, Splat(reach));
  ctx.r1.u64 = sp;
  ctx.r3.u64 = self;
  ctx.r4.u64 = sp + 112u;
  ctx.r5.u64 = sp + 144u;
  ctx.r6.u64 = time;
  ctx.r7.u64 = plan;
  ::sub_82955020(ctx, base);
  ctx.r1.u64 = r1;
  const int32_t points = int32_t(U32(frame + 528));
  const uint8_t* const last = frame + 400 + 16 * ((points + 3) / 4) - 4;
  const float took = F32(last), fast = F32(last + 64);
  ::banjo::hot::Card(base, out, 16);
  ::banjo::hot::Card(base, place, 16);
  ::banjo::hot::Card(base, speed, 16);
  StoreR(Raw(base, out), Splat(took));
  StoreR(Raw(base, place), there);
  StoreR(Raw(base, speed), Splat(fast));
  ctx.r3.u64 = out;
  return kOk;
}

}  // namespace runs

// r3 = where the time goes, r4 = the speed now, r5 = the angle now, r6 = from, r7 = to, r8 = the time ahead, r9 = the player's limits,
// r10 = where the place goes, on the stack where the speed at the end goes; vectors all.
[[gnu::always_inline]] inline bool Run(PPCContext& __restrict ctx, uint8_t* base) {
#if defined(WC14_SWITCH_FLOATS)
  return Tally(ctx, kRuns, runs::Go(ctx, base));
#else
  return false;
#endif
}

}  // namespace wc14::match
