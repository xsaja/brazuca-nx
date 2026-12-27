// wc14-nx (2026-12-24; console run 56, docs/wc14-notes.md): the match loses a fifth of its 30 steps a second because the game's
// cores are full. The dearest thing its workers do is a player's plan of a run: 14 points of a core, 57,000 calls a second.
//
//   sub_82955020  from the player's limits (how the speed grows with time, how it falls), the speed now, a distance and the speed
//                 wanted there: the speed over time until the distance is run, as straight pieces of a curve of up to 16 points.
//
// The original copies the curve, looks for both speeds in it, adds up the area under its pieces one by one, cuts the curve there
// (or solves for the time the distance ends at), drops repeated points, and at the end adds up the whole area again only to write
// a message nobody reads if it is off. Every number goes through memory as a vector of four. Here: the piece a speed falls in is
// counted with one compare, the pieces between the two are done side by side, and the check at the end is left out.
//
// The same bits in every point of the result (tools/tests/curve_natives_test.py, with calls of a real match among them). It is the
// original's own arithmetic, operation by operation, so any call out of the shape below is left to the generated code before
// anything is written: eight points a curve, times from 0 up and at least 0.001 apart, speeds that always grow (or always fall).
// Within it no value is a NaN, an infinity or a denormal, so the flush mode does not matter.
// Not reproduced: the volatile registers, the dead stack below the caller's frame, the result's entries after its last group of four
// (the original leaves there what its stack had) and four counters at 83CC24F0 that nothing reads and two workers fight over.
// tools/match_natives.py puts the calls in place. Key: wc14_hand_curves (wc14_match_natives.cpp).
#pragma once
#include <cstdint>
#include <cstring>

// The Switch's arithmetic: fused multiply-adds, and a vrefp after which one round of Newton is enough (tools/newton_once.py).
#if (defined(__aarch64__) && defined(REX_VMX_FUSED_MADD) && defined(REX_VMX_FAST_ESTIMATES) && !defined(REX_VMX_ESTIMATE_ONE_STEP)) || \
    defined(TEST_SWITCH)
#define WC14_SWITCH_FLOATS 1
#endif

namespace wc14::match {

using audio::Bits;
using audio::F32;
using audio::Floats;
using audio::Good;
using audio::I;
using audio::LoadR;
using audio::Meet;
using audio::PutF32;
using audio::PutU32;
using audio::Splat;
using audio::SplatU;
using audio::StoreR;
using audio::U32;
using audio::V;

enum : uint32_t { kCurves = 0, kPose, kHeading, kReplay, kFades, kLanes, kBones, kRuns, kMoves, kCount };
extern uint8_t g_on[kCount];  // 0 not read yet, 1 off, 2 on
bool Read(uint32_t which);
[[gnu::always_inline]] inline bool On(uint32_t which) {
  const uint8_t v = g_on[which];
  return v ? v == 2 : Read(which);
}

// Calls and declines with their reasons, in the log at 4096 calls and at each doubling. Two workers and the main thread come here
// at once: a line of counters for each (by the guest's r13, a thread's own block), so they do not fight over one.
constexpr uint32_t kReasons = 8, kSlots = 8;
struct alignas(64) TallyOf {
  uint32_t calls, declined, why[kReasons];
};
extern TallyOf g_tally[kCount][kSlots];
void ReportTally(uint32_t which, uint32_t slot);
[[gnu::always_inline]] inline void Bump(uint32_t& n) { __atomic_store_n(&n, __atomic_load_n(&n, __ATOMIC_RELAXED) + 1, __ATOMIC_RELAXED); }
// done: 0, or 1 + the reason it was left to the generated code.
[[gnu::always_inline]] inline bool Tally(const PPCContext& ctx, uint32_t which, uint32_t left) {
  const uint32_t slot = (ctx.r13.u32 >> 6 ^ ctx.r13.u32 >> 12) % kSlots;
  TallyOf& t = g_tally[which][slot];
  const uint32_t n = __atomic_load_n(&t.calls, __ATOMIC_RELAXED) + 1;
  __atomic_store_n(&t.calls, n, __ATOMIC_RELAXED);
  if (left) [[unlikely]] Bump(t.declined), Bump(t.why[left - 1]);
  if (n >= 4096u && (n & (n - 1u)) == 0) [[unlikely]] ReportTally(which, slot);
  return left == 0;
}

// ---- the speed curves ----------------------------------------------------------------------------------------------------------

namespace curves {

enum : uint32_t { kOk = 0, kOff, kAddress, kPoints, kShape, kInputs, kOutside, kTie, kLost };

constexpr float kNothing = 0x1p-23f;            // 82 08 CA 90: a distance up to this is none; the solver's flat speed
constexpr float kApart = 0x1.0624de0000000p-10f;  // 82 1A 65 E8: 0.001
constexpr float kSame = 0x1.a36e2e0000000p-14f;   // 82 15 CF 3C: 0.0001, two points closer in time are one
constexpr uint32_t kTiny = 0x30800000u, kHuge = 0x49800000u;  // 2^-30, 2^20: the values the shape allows, 0 besides

// 1 / x as the game has it: the estimate and two rounds of Newton, of which the Switch needs one (tools/newton_once.py).
[[gnu::always_inline]] inline V Inverse(V x) {
  const V one = Splat(1.0f);
  V r = REX_VREFP(x);
  r = REX_VMADDFP(r, REX_VNMSUBFP(r, x, one), r);
#if !defined(WC14_SWITCH_FLOATS)
  r = REX_VMADDFP(r, REX_VNMSUBFP(r, x, one), r);
#endif
  return r;
}
// The vector unit's a * b + c for one number, with its rounding.
[[gnu::always_inline]] inline float Madd(float a, float b, float c) {
#if defined(__aarch64__) && defined(REX_VMX_FUSED_MADD)
  return __builtin_fmaf(a, b, c);
#else
  return simde_mm_cvtss_f32(REX_VMADDFP(simde_mm_set_ss(a), simde_mm_set_ss(b), simde_mm_set_ss(c)));
#endif
}
[[gnu::always_inline]] inline float Fmadds(float a, float b, float c) {  // fmadds: one rounding on every host
#if defined(__aarch64__) || defined(__FMA__)
  return __builtin_fmaf(a, b, c);
#else
  return std::fmaf(a, b, c);
#endif
}
[[gnu::always_inline]] inline bool All(I mask) {
#if defined(__aarch64__)
  return vminvq_u32(simde__m128i_to_neon_u32(mask)) != 0;
#else
  return simde_mm_movemask_epi8(mask) == 0xFFFF;
#endif
}
// How many of the eight are below v.
[[gnu::always_inline]] inline int32_t Below(V a, V b, V v) {
#if defined(__aarch64__)
  const float32x4_t n = simde__m128_to_neon_f32(v);
  return -vaddvq_s32(vreinterpretq_s32_u32(vaddq_u32(vcltq_f32(simde__m128_to_neon_f32(a), n), vcltq_f32(simde__m128_to_neon_f32(b), n))));
#else
  return __builtin_popcount(simde_mm_movemask_ps(simde_mm_cmplt_ps(a, v)) | simde_mm_movemask_ps(simde_mm_cmplt_ps(b, v)) << 4);
#endif
}
// 0, or 2^-30 to 2^20.
[[gnu::always_inline]] inline I Plain(V v) {
  const I u = Bits(v);
#if defined(__aarch64__)
  const uint32x4_t n = simde__m128i_to_neon_u32(u);
  return simde__m128i_from_neon_u32(vorrq_u32(vcltq_u32(vsubq_u32(n, vdupq_n_u32(kTiny)), vdupq_n_u32(kHuge - kTiny)), vceqzq_u32(n)));
#else
  const I top = simde_mm_set1_epi32(int32_t(0x80000000u));  // an unsigned compare by a signed one
  const I d = simde_mm_xor_si128(simde_mm_sub_epi32(u, simde_mm_set1_epi32(int32_t(kTiny))), top);
  return simde_mm_or_si128(simde_mm_cmpgt_epi32(simde_mm_xor_si128(simde_mm_set1_epi32(int32_t(kHuge - kTiny)), top), d),
                           simde_mm_cmpeq_epi32(u, simde_mm_setzero_si128()));
#endif
}
[[gnu::always_inline]] inline bool Plain(float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  return u - kTiny < kHuge - kTiny || u == 0;
}
[[gnu::always_inline]] inline float NotBelowZero(float y) { return y < 0.0f ? 0.0f : y; }

// The last point, and up to three more of it: the original fills the last group of four with it.
[[gnu::always_inline]] inline void Last(uint8_t* o, uint32_t at, float x, float y) {
  StoreR(o + 4 * at, Splat(x));
  StoreR(o + 64 + 4 * at, Splat(y));
}

// sub_8294C410's second half: a point less than 0.0001 after the one before it goes. x: 16 times, 16 speeds, the count.
[[gnu::noinline, gnu::cold]] inline uint32_t Thin(uint8_t* o, uint32_t n) {
  float before = F32(o);
  uint32_t k = 1;
  for (uint32_t i = 1; i < n; ++i) {
    const float x = F32(o + 4 * i), y = F32(o + 64 + 4 * i), step = x - before;
    before = x;
    if (__builtin_fabsf(step) < kSame) continue;
    PutF32(o + 4 * k, x);
    PutF32(o + 64 + 4 * k, y);
    ++k;
  }
  Last(o, k - 1, F32(o + 4 * (k - 1)), F32(o + 64 + 4 * (k - 1)));
  return k;
}

// sub_82950D78: the time x at which the area from (qx, qy) along the line to (px, py) is `area`; Newton's method, 20 rounds at
// most, from the middle. A round gives nothing but x to the next, so it ends when x repeats, and when x alternates between two
// values the rounds left tell which one is last (rex/ppc/fixed_point.h).
[[gnu::always_inline]] inline float Solve(float qx, float qy, float px, float py, float area) {
  const float dx = px - qx, dy = py - qy, r = simde_mm_cvtss_f32(Inverse(Splat(dx))), slope = r * dy;
  float x = 0.5f * (px + qx), one = 0.0f;
  for (int32_t left = 19; left >= 0; --left) {
    const float e = x - qx, y = Madd(slope, e, qy);
    if (!(__builtin_fabsf(y) > kNothing)) [[unlikely]] break;
    const float inverse = 1.0f / y;
    const float at_x = Madd(dy, r * e, qy);
    const float now = x - inverse * (0.5f * ((qy + at_x) * e) - area);
    const bool same = now == x, alternates = left < 19 && now == one && (left & 1) == 0;
    one = x, x = now;
    if (same || alternates) break;
  }
  return x;
}

[[gnu::always_inline]] inline uint32_t Plan(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kCurves)) [[unlikely]] return kOff;
  const uint32_t self = ctx.r3.u32, at_now = ctx.r4.u32 & ~15u, at_far = ctx.r5.u32, at_then = ctx.r6.u32 & ~15u, at_out = ctx.r7.u32;
  if (((self | at_out) & 15u) || !Good(self, 200) || !Good(at_now, 4) || !Good(at_far, 4) || !Good(at_then, 4) || !Good(at_out, 144) ||
      Meet(self, 200, at_out, 144)) [[unlikely]]
    return kAddress;
  const uint8_t* const me = ::banjo::hot::Raw(base, self);
  const float low = F32(me), top = F32(me + 28), least = F32(me + 160), most = F32(me + 176);
  const float now = F32(::banjo::hot::Raw(base, at_now)), dist = F32(::banjo::hot::Raw(base, at_far)), then = F32(::banjo::hot::Raw(base, at_then));
  if (!Plain(low) || !Plain(top) || !Plain(least) || !Plain(most) || !Plain(now) || !Plain(then) || !(dist >= -kNothing && dist < 0x1p20f)) [[unlikely]]
    return kInputs;
  const float m0 = low > now ? low : now, m1 = least > then ? least : then;
  const float v0 = top < m0 ? top : m0, v1 = most < m1 ? most : m1;
  uint8_t* const o = ::banjo::hot::Raw(base, at_out);
  uint32_t n = 2;
  if (!(dist > kNothing)) {  // nowhere to go: two points at 0, of the speed now
    ::banjo::hot::Card(base, at_out, 132);
    Last(o, 0, 0.0f, v0);
  } else if (v0 == v1) {
    if (!(v0 > 0.0f)) [[unlikely]] return kOutside;
    ::banjo::hot::Card(base, at_out, 132);
    const float x = dist / v1;
    Last(o, 0, 0.0f, v0);
    Last(o, 1, x, v1);
    if (x < kSame) [[unlikely]] n = Thin(o, n);
  } else {
    const bool rise = v0 < v1;  // which curve: the one it speeds up by, the one it brakes by
    const uint8_t *const px = me + (rise ? 32 : 128), *const py = me + (rise ? 0 : 96);
    if (U32(me + (rise ? 192 : 196)) != 8) [[unlikely]] return kPoints;
    const V sign = SplatU(rise ? 0u : 0x80000000u);  // turned over, the falling speeds grow too
    const V xa = LoadR(px), xb = LoadR(px + 16), ya = LoadR(py), yb = LoadR(py + 16), xa1 = LoadR(px + 4), xb0 = LoadR(px + 12);
    const V ya1 = LoadR(py + 4), yb0 = LoadR(py + 12), apart = Splat(kApart);
    const auto up = [&](V v) { return simde_mm_xor_ps(v, sign); };
    I good = simde_mm_and_si128(Bits(simde_mm_cmpge_ps(simde_mm_sub_ps(xa1, xa), apart)), Bits(simde_mm_cmpge_ps(simde_mm_sub_ps(xb, xb0), apart)));
    good = simde_mm_and_si128(good, simde_mm_and_si128(Bits(simde_mm_cmpgt_ps(up(ya1), up(ya))), Bits(simde_mm_cmpgt_ps(up(yb), up(yb0)))));
    good = simde_mm_and_si128(good, simde_mm_and_si128(Plain(ya), Plain(yb)));
    if (!All(good) || U32(px) != 0 || !(F32(px + 28) <= 4096.0f)) [[unlikely]] return kShape;
    const float turn = rise ? 1.0f : -1.0f;
    if (!(v0 * turn >= F32(py) * turn) || !(v1 * turn <= F32(py + 28) * turn) || !(v1 > 0.0f)) [[unlikely]] return kOutside;

    // The piece each speed is in, and its time there (sub_8294BB58, sub_8294BAC0).
    const int32_t i0 = Below(up(ya), up(yb), Splat(v0 * turn)) - 1, i1 = Below(up(ya), up(yb), Splat(v1 * turn)) - 1;
    const auto when = [&](uint32_t i, float v) {
      const float x0 = F32(px + 4 * i), x1 = F32(px + 4 * i + 4), y0 = F32(py + 4 * i), y1 = F32(py + 4 * i + 4);
      const float x = Fmadds((v - y0) / (y1 - y0), x1 - x0, x0), above = x < x0 ? x0 : x;
      return above > x1 ? x1 : above;
    };
    const uint32_t ia = i0 < 0 ? 0u : uint32_t(i0), ib = uint32_t(i1);
    const float a = when(ia, v0), b = when(ib, v1), off = -a;
    if (!(b > a) || !(b > F32(px + 4 * ib))) [[unlikely]] return kTie;
    const uint32_t first = a < F32(px + 4 * ia + 4) ? ia : ia + 1;  // the first piece with something after a

    // The pieces from a to b, four at a time: the speed at both ends (sub_8294F8C0) and the area (sub_82951ED8).
    alignas(16) float area[8], start[8], end[8], inverse[8];
    const uint32_t pieces = ib - first + 1;
    uint32_t h = 0;
    do {
      const uint32_t at = 4 * (first + h);
      const V x0 = LoadR(px + at), x1 = LoadR(px + at + 4), y0 = LoadR(py + at), y1 = LoadR(py + at + 4);
      const V from = simde_mm_max_ps(x0, Splat(a)), to = simde_mm_min_ps(x1, Splat(b)), dy = simde_mm_sub_ps(y1, y0);
      const V r = Inverse(simde_mm_sub_ps(x1, x0));
      const V s = REX_VMADDFP(r, simde_mm_mul_ps(dy, simde_mm_sub_ps(from, x0)), y0);
      const V e = REX_VMADDFP(r, simde_mm_mul_ps(dy, simde_mm_sub_ps(to, x0)), y0);
      simde_mm_store_ps(area + h, simde_mm_mul_ps(simde_mm_mul_ps(simde_mm_add_ps(s, e), simde_mm_sub_ps(to, from)), Splat(0.5f)));
      simde_mm_store_ps(start + h, s);
      simde_mm_store_ps(end + h, e);
      simde_mm_store_ps(inverse + h, r);
      h += 4;
    } while (h < pieces);
    float before[8], sum = 0.0f;
    for (uint32_t k = 0; k < pieces; ++k) before[k] = sum, sum = area[k] + sum;

    // The last piece of the plan, the time in the curve it ends at and the speed there.
    uint32_t k = pieces - 1;
    float x = b, y = end[k];
    const bool rest = !(dist < sum);
    if (!rest) {
      // The distance ends before the speed is reached: where (sub_829536A0). The original looks again from a, each piece whole.
      const auto line = [&](uint32_t q, float& x0, float& x1, float& y0, float& y1) {
        const uint32_t at = 4 * (first + q);
        x0 = F32(px + at), x1 = F32(px + at + 4), y0 = F32(py + at), y1 = F32(py + at + 4);
      };
      float x0, x1, y0, y1;
      for (k = 0; k + 1 < pieces && !(before[k + 1] >= dist); ++k) {}
      line(k, x0, x1, y0, y1);
      const float from = k ? x0 : a;
      if (k + 1 == pieces) {
        const float whole = Madd(inverse[k], (y1 - y0) * (x1 - x0), y0);
        if (!(((start[k] + whole) * (x1 - from)) * 0.5f + before[k] >= dist)) [[unlikely]] return kLost;
      }
      const float t = Solve(from, start[k], x1, y1, dist - before[k]);
      x = t < x1 ? t : x1;
      if (!(x > from)) [[unlikely]] return kLost;
      y = Madd(inverse[k], (y1 - y0) * (x - x0), y0);
    }

    // The plan: (0, the speed now), the curve's own points until there, the end, and the rest of the distance at that speed.
    ::banjo::hot::Card(base, at_out, 132);
    const V offset = Splat(off);
    const uint8_t *const kx = px + 4 * first + 4, *const ky = py + 4 * first + 4;
    StoreR(o + 4, simde_mm_add_ps(offset, LoadR(kx)));
    std::memcpy(o + 68, ky, 16);
    if (k > 4) [[unlikely]] {
      StoreR(o + 20, simde_mm_add_ps(offset, LoadR(kx + 16)));
      std::memcpy(o + 84, ky + 16, 16);
    }
    PutU32(o, 0);
    PutF32(o + 64, NotBelowZero(start[0]));
    const float xe = x + off, ye = NotBelowZero(y);
    const float gap = k ? F32(o + 4) : xe, gap2 = k ? xe - F32(o + 4 * k) : xe;
    n = k + 2;
    bool close_by = gap < kSame || gap2 < kSame;
    if (rest) {
      const float xr = (dist - sum) / v1 + (b - a);
      PutF32(o + 4 * (k + 1), xe);
      PutF32(o + 64 + 4 * (k + 1), ye);
      Last(o, k + 2, xr, v1);
      ++n;
      close_by |= xr - xe < kSame;
    } else {
      Last(o, k + 1, xe, ye);
    }
    if (close_by) [[unlikely]] n = Thin(o, n);
  }
  PutU32(o + 128, n);
  ctx.r3.u64 = at_out;
  return kOk;
}

}  // namespace curves

// r3 = the limits, r4 = the speed now (a vector), r5 = the distance, r6 = the speed wanted (a vector), r7 = the plan's curve.
[[gnu::always_inline]] inline bool SpeedPlan(PPCContext& __restrict ctx, uint8_t* base) {
  return Tally(ctx, kCurves, curves::Plan(ctx, base));
}

}  // namespace wc14::match
