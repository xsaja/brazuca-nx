// wc14-nx (2026-12-24; console run 57, docs/wc14-notes.md): five more calculations of the match's workers, by hand.
//
//   sub_825AFB18  Heading   the angle of a direction on the pitch (atan2 with its own ideas of zero and of pi). Everybody asks for it:
//                 1133 places, 2 points of a core in the workers and 1 in the main thread.
//   sub_8355EDF0  Way       how free the way from one place to another is of a list of players: 2.2 points.
//   sub_8240E788  Squeeze   the replay's compressor (RefPack), 94 KB at a time: 3.2 points.
//   sub_825A0CE0  Changes   what comes before it: which of 64,000 bytes are others than last time, and those bytes: 1 point.
//   sub_83808690  Fades     811 numbers through a curve of 21 points: 1.7 points.
//
// The same bits, those of the memory they leave included (tools/tests/step_natives_test.py, with a real match's calls). A call that
// is not of the usual shape is left to the generated code before anything is written. Not reproduced: the volatile registers (nobody
// reads them: out/t/volat.py looked behind every call), the dead stack below the caller's frame, and what the compressor leaves in
// its work memory, which it clears itself before each use.
// tools/match_natives.py puts the calls in place. Keys: wc14_hand_heading, wc14_hand_lanes, wc14_hand_replay,
// wc14_hand_fades (wc14_match_natives.cpp).
#pragma once
#include <cstdint>
#include <cstring>

namespace wc14::match {

using audio::U16;

[[gnu::always_inline]] inline uint32_t BitsOf(float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  return u;
}
[[gnu::always_inline]] inline float FloatOf(uint32_t u) {
  float f;
  std::memcpy(&f, &u, 4);
  return f;
}

// ---- the angle of a direction ----------------------------------------------------------------------------------------------------

namespace heading {

// The game's 1 / x (an estimate and its rounds of Newton, some 50 cycles in a row) for 2^-126 <= |x| < 2^126: the division, 17 at
// most, but for a significand of all ones, where the game's is one step lower (tools/tests/newton_once_test.cpp: all of them). `odd`
// remembers those: one direction in two million is left to the generated code, and nothing waits for the question.
[[gnu::always_inline]] inline float Inverse(float x, bool& odd) {
  odd |= (~BitsOf(x) & 0x007FFFFFu) == 0;
  return 1.0f / x;
}

constexpr float kPi = 0x1.921fb6p+1f, kHalf = 0x1.921fb6p+0f, kThird = 0x1.0c1524p+0f, kSixth = 0x1.0c1524p-1f;  // 82 01 51 00
constexpr float kRoot = 0x1.bb67aep+0f, kRootLess = 0x1.76cf5ep-1f, kFold = 0x1.126146p-2f, kFlat = 0x1p-12f;     // 82 01 50 F0
constexpr float kQ0 = 0x1.4887ccp+5f, kQ1 = 0x1.58a12p+6f, kQ2 = 0x1.dca0a4p+5f, kQ3 = 0x1.e0c49ep+3f;           // 82 01 50 E0
constexpr float kP0 = -0x1.b60a66p+3f, kP1 = -0x1.4817fcp+4f, kP2 = -0x1.0fd3f6p+3f, kP3 = -0x1.acd7aep-1f;      // 82 01 50 D0

// sub_8241E5B8's arctangent for |y| < 2^126: the lane of a vector that held one number four times.
[[gnu::always_inline]] inline float Arctangent(float y, bool& odd) {
  using curves::Madd;
  const float a = FloatOf(BitsOf(y) & 0x7FFFFFFFu);
  const bool beyond = a > 1.0f;
  const float over = Inverse(beyond ? a : 1.0f, odd), t = beyond ? over : a;
  const bool fold = t > kFold;
  const float turned = (Madd(t, kRootLess, t) + -1.0f) * Inverse(t + kRoot, odd);
  const float w = fold ? turned : t, z = w * w;
  const float q = Madd(z, Madd(z, Madd(z, z + kQ3, kQ2), kQ1), kQ0);
  const float p = Madd(z, Madd(z, Madd(z, kP3, kP2), kP1), kP0) * z;
  const float bent = Madd(w, p * Inverse(q, odd), w);
  const float least = FloatOf(BitsOf(w) & 0x7FFFFFFFu);
  float r = kFlat > least ? w : bent;
  r = beyond ? -r : r;
  r = r + (fold ? (beyond ? kThird : kSixth) : (beyond ? kHalf : 0.0f));
  return 0.0f > y ? -r : r;
}

// The angle of (x, z), or false: for the generated code. The flush mode is on.
[[gnu::always_inline]] inline bool Angle(float x, float z, float& angle) {
  z = -z;
  const uint32_t ux = BitsOf(x) & 0x7FFFFFFFu, uz = BitsOf(z) & 0x7FFFFFFFu;
  if (ux - 0x00800000u >= 0x7E000000u && ux != 0) [[unlikely]] return false;
  if (uz - 0x00800000u >= 0x7E000000u && uz != 0) [[unlikely]] return false;
  const uint32_t sign = BitsOf(z) & 0x80000000u;
  bool odd = false;
  float r;
  if (ux == 0) {
    r = FloatOf(BitsOf(kHalf) | sign);
  } else {
    const float y = curves::Madd(z, Inverse(x, odd), 0.0f);
    if ((BitsOf(y) & 0x7FFFFFFFu) >= 0x7E800000u) [[unlikely]] return false;
    r = Arctangent(y, odd);
    if (odd) [[unlikely]] return false;
    if (0.0f > x) r = FloatOf(BitsOf(kPi) | sign) + r;
  }
  angle = r - kPi >= 0.0f ? -kPi : r;
  return true;
}
[[gnu::always_inline]] inline bool Find(PPCContext& ctx) {
  const double in1 = ctx.f1.f64, in2 = ctx.f2.f64;
  const float x = float(in1), z = float(in2);
  if (double(x) != in1 || double(z) != in2) [[unlikely]] return false;  // not a float, or a NaN
  ctx.fpscr.enableFlushMode();
  float angle;
  if (!Angle(x, z, angle)) [[unlikely]] return false;
  ctx.f1.f64 = double(angle);
  return true;
}

// The same angle for the numbers Find leaves (denormals, infinities, NaNs, a significand of all ones, not a float): the original's
// own operations in its own order, with nothing in memory. sub_825AFB18 and sub_8241E5B8, one after the other.
[[gnu::always_inline]] inline double Whole(double in1, double in2) {
  const auto sel = [](I m, V a, V b) { return simde_mm_castsi128_ps(REX_VSEL(m, simde_mm_castps_si128(a), simde_mm_castps_si128(b))); };
  const auto gt = [](V a, V b) { return simde_mm_castps_si128(simde_mm_cmpgt_ps(a, b)); };
  const auto eq = [](V a, V b) { return simde_mm_castps_si128(simde_mm_cmpeq_ps(a, b)); };
  const auto turn = [](V a) { return simde_mm_xor_ps(a, SplatU(0x80000000u)); };
  // 1 / x as the arctangent has it: two rounds, and the estimate where they made a NaN.
  const auto under = [&](V x) {
    const V one = Splat(1.0f), r0 = REX_VREFP(x);
    const V r1 = REX_VMADDFP(r0, REX_VNMSUBFP(x, r0, one), r0), e = REX_VNMSUBFP(x, r1, one);
    return sel(eq(r1, r1), r0, REX_NEWTON_LAST(r1, e));
  };
  const V x = Splat(float(in1)), z = Splat(float(-in2)), one = Splat(1.0f), none = Splat(0.0f);
  const V sign = SplatU(0x80000000u);
  const V r = REX_VREFP(x);
  const V y = REX_VMADDFP(z, REX_VMADDFP(r, REX_VNMSUBFP(r, x, one), r), none);
  const V a = simde_mm_andnot_ps(sign, y);
  const I beyond = gt(a, one);
  const V t = sel(beyond, a, under(a));
  const I fold = gt(t, Splat(kFold));
  const V turned = simde_mm_mul_ps(simde_mm_add_ps(REX_VMADDFP(t, Splat(kRootLess), t), Splat(-1.0f)), under(simde_mm_add_ps(t, Splat(kRoot))));
  const V w = sel(fold, t, turned), s = simde_mm_mul_ps(w, w);
  const V p = REX_VMADDFP(s, REX_VMADDFP(s, REX_VMADDFP(s, Splat(kP3), Splat(kP2)), Splat(kP1)), Splat(kP0));
  const V q = REX_VMADDFP(s, REX_VMADDFP(s, REX_VMADDFP(s, simde_mm_add_ps(s, Splat(kQ3)), Splat(kQ2)), Splat(kQ1)), Splat(kQ0));
  const V bent = REX_VMADDFP(w, simde_mm_mul_ps(simde_mm_mul_ps(p, s), under(q)), w);
  const V flat = sel(gt(Splat(kFlat), simde_mm_andnot_ps(sign, w)), bent, w);
  const V base = sel(fold, sel(beyond, none, Splat(kHalf)), sel(beyond, Splat(kSixth), Splat(kThird)));
  V o = simde_mm_add_ps(sel(beyond, flat, turn(flat)), base);
  o = sel(gt(none, y), o, turn(o));
  o = sel(gt(y, Splat(0x1p+126f)), o, Splat(kHalf));
  o = sel(gt(Splat(-0x1p+126f), y), o, Splat(-kHalf));
  const V its = simde_mm_and_ps(z, sign);
  o = sel(gt(none, x), o, simde_mm_add_ps(simde_mm_or_ps(Splat(kPi), its), o));
  o = sel(eq(none, x), o, simde_mm_or_ps(Splat(kHalf), its));
  const double angle = double(simde_mm_cvtss_f32(o));
  return rex::ppc::GeZeroAnyMode(double(float(angle - double(kPi)))) ? double(-kPi) : angle;
}

}  // namespace heading

// Called a hundred times a player and step: only what it leaves is counted.
[[gnu::always_inline]] inline bool Heading(PPCContext& ctx) {
#if defined(WC14_SWITCH_FLOATS)
  if (On(kHeading) && heading::Find(ctx)) [[likely]] return true;
  if (g_on[kHeading] == 2) Tally(ctx, kHeading, 1);
#endif
  return false;
}

// The angle as a function of its two numbers and nothing else, for the copies that held the original whole inside them (106 of the
// localized copies, 2,835 angles a step in a match: tools/match_natives.py). Being [[gnu::const]] it costs the caller no more than a
// call, and an angle the game works out and does not look at is not worked out. In wc14_match_calls.cpp.
[[gnu::const]] double AngleOf(double x, double z) noexcept;
// At the head of such a body in a copy: the call and the return, in the product's build only (the PC's guard compares the originals).
#if defined(WC14_SWITCH_FLOATS) && defined(__SWITCH__)
#define WC14_INNER(...) { __VA_ARGS__; return; }
#else
#define WC14_INNER(...)
#endif
// vrsqrtefp with its two steps, for the copies that keep them (tools/match_natives.py, TWO_STEPS).
#if defined(REX_RSQRT_ONE_STEP) && defined(__aarch64__)
[[gnu::always_inline]] inline simde__m128 RsqrtTwo(simde__m128 a) {
  const float32x4_t v = simde__m128_to_neon_f32(a);
  float32x4_t x2 = vrsqrteq_f32(v);
  x2 = vmulxq_f32(x2, vrsqrtsq_f32(vmulxq_f32(v, x2), x2));
  x2 = vmulxq_f32(x2, vrsqrtsq_f32(vmulxq_f32(v, x2), x2));
  return simde__m128_from_neon_f32(x2);
}
#define WC14_RSQRT_TWO(v) ::wc14::match::RsqrtTwo(v)
#else
#define WC14_RSQRT_TWO(v) REX_VRSQRTEFP(v)
#endif

// ---- how free a way is ----------------------------------------------------------------------------------------------------------

namespace lanes {

enum : uint32_t { kOk = 0, kOff, kAddress, kInputs, kAngle };

[[gnu::always_inline]] inline float Pick(float a, float b, float c) { return a >= 0.0f ? b : c; }  // fsel
[[gnu::always_inline]] inline float Lane0(V v) { return simde_mm_cvtss_f32(v); }
[[gnu::always_inline]] inline float Lane2(V v) { return simde_mm_cvtss_f32(simde_mm_movehl_ps(v, v)); }
// The length of v on the ground (its x and z), as the original: the root's estimate and two rounds of Newton.
[[gnu::always_inline]] inline float Length(V v) {
  v = simde_mm_blend_ps(v, simde_mm_setzero_ps(), 2);
  const V d = simde_mm_dp_ps(v, v, 0x7F), one = Splat(1.0f), half = Splat(0.5f);
  V r = REX_VRSQRTEFP(d);
  r = REX_VMADDFP(simde_mm_mul_ps(r, half), REX_VNMSUBFP(d, simde_mm_mul_ps(r, r), one), r);
  r = REX_VMADDFP(simde_mm_mul_ps(r, half), REX_VNMSUBFP(d, simde_mm_mul_ps(r, r), one), r);
  return Lane0(simde_mm_andnot_ps(simde_mm_cmpeq_ps(d, simde_mm_setzero_ps()), simde_mm_mul_ps(d, r)));
}

// sub_8355EDF0(from, to, time, latest, -, players, count, near): over the players, the least of how free the way from `from` to `to`
// is, by their places `time` ahead. The original measures each one's distance before it asks for the angle, which leaves out most.
[[gnu::always_inline]] inline uint32_t Way(PPCContext& ctx, uint8_t* base) {
  if (!On(kLanes)) return kOff;
  using ::banjo::hot::Raw;
  const uint32_t from = ctx.r3.u32 & ~15u, to = ctx.r4.u32 & ~15u, list = ctx.r6.u32;
  const int32_t count = ctx.r7.s32;
  if (!Good(from, 16) || !Good(to, 16) || count > 64 || (count > 0 && !Good(list, 4 * uint32_t(count)))) return kAddress;
  const float in1 = float(ctx.f1.f64), in2 = float(ctx.f2.f64);
  if (double(in1) != ctx.f1.f64 || double(in2) != ctx.f2.f64) return kInputs;
  ctx.fpscr.enableFlushMode();
  const float zero = F32(Raw(base, 0x82006D54u)), one = F32(Raw(base, 0x82006D58u));
  const float shut = F32(Raw(base, 0x83C452E0u)), open = F32(Raw(base, 0x83C452E4u)), best = F32(Raw(base, 0x83C452E8u));
  const float early = F32(Raw(base, 0x8201DA0Cu)), wide = F32(Raw(base, 0x82199738u)), turn = F32(Raw(base, 0x82199734u));
  const float half = F32(Raw(base, 0x82199730u)), most = F32(Raw(base, 0x82199764u));
  const bool close = ctx.r8.u8 != 0;
  const float low = close ? zero : F32(Raw(base, 0x8205C638u)), high = F32(Raw(base, close ? 0x8201D998u : 0x821732A8u));
  const V a = LoadR(Raw(base, from)), way = simde_mm_sub_ps(LoadR(Raw(base, to)), a);
  float ahead;
  if (!heading::Angle(Lane0(way), Lane2(way), ahead)) return kAngle;
  const float length = Length(way);
  const float later = Pick(in1 - early, in1, early), time = Pick(in2 - later, later, in2);
  const V when = Splat(time);
  // The difference of two angles, turned and cut as the original does.
  const auto off = [&](float angle) {
    const float d = FloatOf(BitsOf(angle - ahead) & 0x7FFFFFFFu), m = -(d - turn);
    const float n = Pick(d - half, m, d);
    return Pick(-n, zero, n);
  };
  const auto cut = [&](float d) { return Pick(most - d, d, most); };
  float free = best;
  for (int32_t i = 0; i < count; ++i) {
    const uint32_t who = U32(Raw(base, list + 4 * uint32_t(i))) & ~15u;
    if (!Good(who, 368)) return kAddress;
    const uint8_t* const p = Raw(base, who);
    const V speed = LoadR(p + 352), there = simde_mm_sub_ps(REX_VMADDFP(speed, when, LoadR(p + 16)), a);
    float angle;
    if (!heading::Angle(Lane0(there), Lane2(there), angle)) return kAngle;
    const float middle = cut(off(angle));
    if (middle > wide) continue;
    const float far_off = Length(there), beyond = far_off - length;
    if (beyond > open) continue;
    const V left = simde_mm_sub_ps(REX_VMADDFP(speed, when, LoadR(p + 32)), a);
    const V right = simde_mm_sub_ps(REX_VMADDFP(speed, when, LoadR(p + 48)), a);
    float one_side, other_side;
    if (!heading::Angle(Lane0(left), Lane2(left), one_side) || !heading::Angle(Lane0(right), Lane2(right), other_side)) return kAngle;
    const float side = cut(off(one_side)), last = cut(off(other_side));
    const float nearest = Pick(middle - side, side, middle), least = Pick(last - nearest, nearest, last);
    const float x = (beyond - shut) / (open - shut), y = (far_off - low) / (high - low);
    const float x0 = Pick(-x, zero, x), y0 = Pick(-y, zero, y);
    const float x1 = Pick(one - x0, x0, one), y1 = Pick(one - y0, y0, one);
    const float so = curves::Fmadds(y1, zero, one) * curves::Fmadds(best - least, x1, least);
    free = Pick(so - free, free, so);
  }
  ctx.f1.f64 = double(free);
  return kOk;
}

}  // namespace lanes

[[gnu::always_inline]] inline bool Way(PPCContext& ctx, uint8_t* base) {
#if defined(WC14_SWITCH_FLOATS)
  return Tally(ctx, kLanes, lanes::Way(ctx, base));
#else
  return false;
#endif
}

// ---- the replay's compressor -----------------------------------------------------------------------------------------------------

namespace replay {

enum : uint32_t { kOk = 0, kOff, kAddress, kLevel, kLength, kOverlap };

[[gnu::always_inline]] inline uint32_t Load32(const uint8_t* p) {
  uint32_t v;
  std::memcpy(&v, p, 4);
  return v;
}
[[gnu::always_inline]] inline uint64_t Load64(const uint8_t* p) {
  uint64_t v;
  std::memcpy(&v, p, 8);
  return v;
}
// Of 4 to 112 bytes, 4 at a time: nothing past them is written.
[[gnu::always_inline]] inline void Copy4(uint8_t* to, const uint8_t* from, uint32_t n) {
  for (; n >= 16; n -= 16, to += 16, from += 16) std::memcpy(to, from, 16);
  for (; n >= 4; n -= 4, to += 4, from += 4) std::memcpy(to, from, 4);
}
[[gnu::always_inline]] inline void Copy3(uint8_t* to, const uint8_t* from, uint32_t n) {
  for (uint32_t i = 0; i < n; ++i) to[i] = from[i];
}
// Whole groups of four of what stood between two repetitions; up to three bytes are left for what follows.
[[gnu::always_inline]] inline uint8_t* Between(uint8_t* o, const uint8_t*& from, uint32_t& run) {
  while (run > 3) {
    const uint32_t n = (run & ~3u) < 112 ? run & ~3u : 112;
    *o = uint8_t((n >> 2) - 33);
    Copy4(o + 1, from, n);
    o += n + 1, from += n, run -= n;
  }
  return o;
}
[[gnu::always_inline]] inline uint32_t Same(const uint8_t* a, const uint8_t* b, uint32_t most) {
  uint32_t n = 0;
  for (; n + 8 <= most; n += 8)
    if (const uint64_t x = Load64(a + n) ^ Load64(b + n)) return n + (uint32_t(__builtin_ctzll(x)) >> 3);
  while (n < most && a[n] == b[n]) ++n;
  return n;
}
// The hash of three bytes, as the original's: ((a * 33 + b) * 33 + c) mod 2^14.
[[gnu::always_inline]] inline uint32_t Hash(uint32_t four) {
  return ((four & 255) * 1089 + (four >> 8 & 255) * 33 + (four >> 16 & 255)) & 0x3FFFu;
}

constexpr uint32_t kHeads = 0x4000, kWindow = 0x3FFF;

// Level 2, the replay's: a window of 16 KB, and after a repetition only its first place is remembered, without its past.
// The original keeps places as 32-bit numbers in two tables of 64 KB. Here they are 16 bits, from a base that moves on by 32 KB
// each time they run out: what falls off is far out of the window. 0 is no place, as in the original (which never looks at place 0).
inline uint32_t Level2(const uint8_t* s, uint32_t size, uint8_t* out, uint8_t* work) {
  uint16_t* const head = reinterpret_cast<uint16_t*>(work);
  uint16_t* const past = head + kHeads;
  std::memset(work, 0, kHeads * 2);
  uint8_t* o = out;
  *o++ = 0x10, *o++ = 0xFB;
  *o++ = uint8_t(size >> 16), *o++ = uint8_t(size >> 8), *o++ = uint8_t(size);
  uint32_t run = 0;
  const uint8_t *from = s, *base = s, *p = s;  // the bytes not written yet, place 0 of the tables, now
  int32_t left = int32_t(size) - 4;
  while (left >= 0) {
    uint32_t at = uint32_t(p - base);
    if (at > 0xFFFFu) [[unlikely]] {
      const I by = simde_mm_set1_epi16(int16_t(0x8000));
      for (uint32_t i = 0; i < kHeads + kWindow + 1; i += 8) {
        I* const q = reinterpret_cast<I*>(head + i);
        simde_mm_storeu_si128(q, simde_mm_subs_epu16(simde_mm_loadu_si128(q), by));
      }
      base += 0x8000, at -= 0x8000;
    }
    const uint32_t now = Load32(p), h = Hash(now), first = head[h];
    if (left >= 8) __builtin_prefetch(head + Hash(Load32(p + 5)), 1);
    head[h] = uint16_t(at);
    const uint32_t least = at > kWindow + 1 ? at - kWindow : 1;
    uint32_t length = 2, cost = 2, back = 0;
    if (first >= least) {
      const uint32_t most = left < 67 ? uint32_t(left) : 67;
      uint32_t c = first;
      do {
        const uint8_t* const q = base + c;
        if (q[length] == p[length]) {
          const uint32_t n = Same(p, q, most), off = at - c - 1;
          const uint32_t k = off < 1024 && n <= 10 ? 2 : off < 16384 && n <= 67 ? 3 : 4;
          if (n - k + 4 > length - cost + 4) length = n, cost = k, back = off;
        }
        c = past[c & kWindow];
      } while (c >= least);
    }
    if (cost >= length || left < 4) {
      past[at & kWindow] = uint16_t(first);
      ++p, --left, ++run;
      continue;
    }
    past[at & kWindow] = 0;
    o = Between(o, from, run);
    if (cost == 2) {
      o[0] = uint8_t((back >> 3 & 0xE0) + ((length - 3) << 2) + run);
      o[1] = uint8_t(back);
      o += 2;
    } else if (cost == 3) {
      o[0] = uint8_t(length + 124);
      o[1] = uint8_t((back >> 8) + (run << 6 & 0xC0));
      o[2] = uint8_t(back);
      o += 3;
    } else {
      o[0] = uint8_t(((length - 5) >> 6 & 0xFC) + (back >> 12 & 0xF0) + run - 64);
      o[1] = uint8_t(back >> 8);
      o[2] = uint8_t(back);
      o[3] = uint8_t(length - 5);
      o += 4;
    }
    Copy3(o, from, run);
    o += run, run = 0;
    p += length, left -= int32_t(length), from = p;
  }
  run += uint32_t(left + 4);
  o = Between(o, from, run);
  *o++ = uint8_t(run - 4);
  Copy3(o, from, run);
  return uint32_t(o + run - out);
}

[[gnu::always_inline]] inline uint32_t Squeeze(PPCContext& ctx, uint8_t* base) {
  if (!On(kReplay)) return kOff;
  const uint32_t self = ctx.r3.u32, work = ctx.r4.u32;
  if (!Good(self, 60)) return kAddress;
  uint8_t* const me = ::banjo::hot::Raw(base, self);
  const uint32_t level = U32(me + 16), size = U32(me + 20), src = U32(me + 40), out = U32(me + 44);
  if (level != 2) return kLevel;
  if (size < 16 || size >= 0x1000000u) return kLength;
  const uint32_t room = size + size / 64 + 64, tables = 0x20000;  // the most it can write; what the original has of work memory
  if (!Good(src, size) || !Good(out, room) || !Good(work, tables) || (work & 15u)) return kAddress;
  if (Meet(src, size, out, room) || Meet(src, size, work, tables) || Meet(out, room, work, tables) || Meet(self, 60, out, room) ||
      Meet(self, 60, work, tables))
    return kOverlap;
  const uint32_t n = Level2(::banjo::hot::Raw(base, src), size, ::banjo::hot::Raw(base, out), ::banjo::hot::Raw(base, work));
  ::banjo::hot::Card(base, out, n);
  ::banjo::hot::Card(base, self, 60);
  PutU32(me + 20, 0);
  PutU32(me + 24, n);
  PutU32(me + 32, 0);
  PutU32(me + 36, n);
  PutU32(me + 40, src + size);
  PutU32(me + 44, out + n);
  return kOk;
}

// ---- which bytes are others than last time ---------------------------------------------------------------------------------------

// Eight bytes that differ or not: a bit each, the first byte's on top.
[[gnu::always_inline]] inline uint32_t Differ(uint64_t x) {
  const uint64_t low = 0x7F7F7F7F7F7F7F7Full;
  const uint64_t t = (((x & low) + low) | x) & ~low;
  return uint32_t((t >> 7) * 0x8040201008040201ull >> 56);
}

[[gnu::always_inline]] inline uint32_t Changes(PPCContext& ctx, uint8_t* base) {
  if (!On(kReplay)) return kOff;
  const uint32_t was = ctx.r3.u32, now = ctx.r4.u32, size = ctx.r5.u32, out = ctx.r6.u32;
  if (size < 64 || size >= 0x1000000u) return kLength;
  const uint32_t masks = (size + 7) >> 3, room = masks + size + 1;
  if (!Good(was, size) || !Good(now, size) || !Good(out, room)) return kAddress;
  if (Meet(was, size, out, room) || Meet(now, size, out, room)) return kOverlap;
  const uint8_t *const a = ::banjo::hot::Raw(base, was), *const b = ::banjo::hot::Raw(base, now);
  uint8_t* const o = ::banjo::hot::Raw(base, out);
  uint8_t* to = o + masks;
  uint32_t i = 0;
  const auto group = [&](uint32_t at) {
    const uint64_t y = Load64(b + at);
    uint32_t m = Differ(Load64(a + at) ^ y);
    o[at >> 3] = uint8_t(m);
    for (; m; m &= ~(0x80u >> (__builtin_clz(m) - 24))) *to++ = uint8_t(y >> ((__builtin_clz(m) - 24) * 8));
  };
  // Nineteen of twenty groups of eight are as they were.
  for (; i + 64 <= size; i += 64) {
    I any = simde_mm_setzero_si128();
    for (uint32_t k = 0; k < 64; k += 16)
      any = simde_mm_or_si128(any, simde_mm_xor_si128(simde_mm_loadu_si128(reinterpret_cast<const I*>(a + i + k)),
                                                      simde_mm_loadu_si128(reinterpret_cast<const I*>(b + i + k))));
    if ((uint64_t(simde_mm_cvtsi128_si64(any)) | uint64_t(simde_mm_cvtsi128_si64(simde_mm_unpackhi_epi64(any, any)))) == 0) {
      std::memset(o + (i >> 3), 0, 8);
      continue;
    }
    for (uint32_t k = 0; k < 64; k += 8) group(i + k);
  }
  for (; i + 8 <= size; i += 8) group(i);
  if (i < size) {
    uint32_t m = 0;
    for (uint32_t k = i; k < size; ++k)
      if (a[k] != b[k]) m |= 0x80u >> (k - i), *to++ = b[k];
    o[i >> 3] = uint8_t(m);
  }
  // The original writes each byte and moves on only if it differs: the last one stays behind the end when it does not.
  if (a[size - 1] == b[size - 1]) *to = b[size - 1];
  const uint32_t n = uint32_t(to - o);
  ::banjo::hot::Card(base, out, n + 1 < room ? n + 1 : room);
  ctx.r3.u64 = n;
  return kOk;
}

}  // namespace replay

[[gnu::always_inline]] inline bool Squeeze(PPCContext& ctx, uint8_t* base) { return Tally(ctx, kReplay, replay::Squeeze(ctx, base)); }
[[gnu::always_inline]] inline bool Changes(PPCContext& ctx, uint8_t* base) { return Tally(ctx, kReplay, replay::Changes(ctx, base)); }

// ---- numbers through a curve -----------------------------------------------------------------------------------------------------

namespace fades {

// Four words of the game's, each turned round.
[[gnu::always_inline]] inline V Turn(V v) {
#if defined(__aarch64__)
  return simde__m128_from_neon_f32(vreinterpretq_f32_u8(vrev32q_u8(vreinterpretq_u8_f32(simde__m128_to_neon_f32(v)))));
#else
  return Floats(simde_mm_shuffle_epi8(Bits(v), simde_mm_set_epi8(12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3)));
#endif
}

enum : uint32_t { kOk = 0, kOff, kAddress, kNotReady, kKind, kOverlap };

constexpr uint32_t kCurves21 = 0x83C60118u;  // four curves of 21 points
constexpr uint32_t kSteps = 0x8201DA04u;     // 20.0

[[gnu::always_inline]] inline uint32_t Fades(PPCContext& ctx, uint8_t* base) {
  if (!On(kFades)) return kOff;
  using ::banjo::hot::Raw;
  const uint32_t self = ctx.r3.u32;
  if (!Good(self, 36)) return kAddress;
  const uint8_t* const me = Raw(base, self);
  const uint32_t result = U32(me), a = U32(me + 4), b = U32(me + 8), place = U32(me + 32);
  if (!Good(result, 8) || !Good(a, 12) || !Good(b, 4)) return kAddress;
  const uint32_t owner = U32(Raw(base, a) + 8), what = U32(Raw(base, b)) + place;
  if (!Good(owner, 4) || !Good(what, 16)) return kAddress;
  const uint32_t from = U32(Raw(base, what)), to = U32(Raw(base, result)), kind = U32(Raw(base, what) + 8);
  const uint32_t sizes = owner - (U32(Raw(base, owner)) << 5);
  if (!Good(from, 32) || !Good(to, 32) || !Good(sizes, 50)) return kAddress;
  if (kind > 3) return kKind;
  const uint32_t skip_in = U16(Raw(base, from) + 28), skip_out = U16(Raw(base, to) + 28), n = U16(Raw(base, sizes) + 48);
  const uint32_t in = from + skip_in, out = to + skip_out;
  if (skip_in == 0 || skip_out == 0 || n == 0 || ((in | out) & 15u)) return kAddress;
  if (!Good(in, 4 * n) || !Good(out, 4 * n)) return kAddress;
  // A result's first use (four of five calls, console run 58): the original fills the pose with 0.0 (sub_837BEEE0, as many as the pose's
  // own shape has) and notes it. Of that fill only what lies behind this call's own numbers is left in the end.
  const bool first = *(Raw(base, result) + 4) == 0;
  uint32_t all = n;
  if (first) {
    const uint32_t shape = U32(Raw(base, to) + 20);
    if (!Good(shape, 4)) return kNotReady;
    const uint32_t own = shape - (U32(Raw(base, shape)) << 5);
    if (!Good(own, 50) || skip_out < 32) return kNotReady;
    all = U16(Raw(base, own) + 48);
    if (all < n) all = n;
    if (!Good(out, 4 * all) || Meet(out, 4 * all, result, 8)) return kNotReady;
  }
  if (Meet(in, 4 * n, out, 4 * all) || Meet(out, 4 * all, what, 16) || Meet(out, 4 * all, kCurves21, 85 * 4)) return kOverlap;
  const uint8_t *const p = Raw(base, in), *const w = Raw(base, what);
  uint8_t* const o = Raw(base, out);
  const uint8_t* const curve = Raw(base, kCurves21 + 84 * kind);
  const float whole = F32(w + 4), steps = F32(Raw(base, kSteps));
  const V scale = Splat(F32(w + 12)), top = Splat(whole), one = Splat(1.0f), zero = simde_mm_setzero_ps(), many = Splat(steps);
  ctx.fpscr.enableFlushMode();
  uint32_t i = 0;
  for (; i + 4 <= n; i += 4) {
    const V v = simde_mm_mul_ps(LoadR(p + 4 * i), scale);
    V r = REX_VREFP(v);
    r = REX_VMADDFP(r, REX_VNMSUBFP(r, v, one), r);
#if !defined(WC14_SWITCH_FLOATS)
    r = REX_VMADDFP(r, REX_VNMSUBFP(r, v, one), r);
#endif
    V t = rex::ppc::VMinFp(rex::ppc::VMaxFp(simde_mm_mul_ps(r, top), zero), one);
    t = simde_mm_andnot_ps(simde_mm_cmpge_ps(zero, v), t);
    if (kind == 3) {
      StoreR(o + 4 * i, simde_mm_sub_ps(one, t));
      continue;
    }
    const V x = simde_mm_mul_ps(t, many), low = simde_mm_floor_ps(x);
    const V part = rex::ppc::VMinFp(rex::ppc::VMaxFp(simde_mm_sub_ps(x, low), zero), one);
    const I k = simde_mm_slli_epi32(simde_mm_cvttps_epi32(low), 2);
    const uint64_t k01 = uint64_t(simde_mm_cvtsi128_si64(k)), k23 = uint64_t(simde_mm_cvtsi128_si64(simde_mm_unpackhi_epi64(k, k)));
    const auto pair = [&](uint32_t by) { return simde_mm_loadl_epi64(reinterpret_cast<const I*>(curve + (by & 0xFFu))); };
    const V y01 = Floats(simde_mm_unpacklo_epi32(pair(uint32_t(k01)), pair(uint32_t(k01 >> 32))));  // both first points, both second
    const V y23 = Floats(simde_mm_unpacklo_epi32(pair(uint32_t(k23)), pair(uint32_t(k23 >> 32))));
    const V y0 = Turn(simde_mm_movelh_ps(y01, y23)), y1 = Turn(simde_mm_movehl_ps(y23, y01));
    const V y = REX_VMADDFP(y0, simde_mm_sub_ps(one, part), simde_mm_mul_ps(y1, part));
    StoreR(o + 4 * i, simde_mm_and_ps(simde_mm_cmpgt_ps(many, low), y));
  }
  if (i < n) ctx.fpscr.disableFlushMode();
  for (; i < n; ++i) {  // the original's last ones, without the scale
    const float v = F32(p + 4 * i);
    if (BitsOf(v) - 1 >= 0x7F800000u) {  // zero, less, or no number; the tiny ones are more than zero in any mode
      PutU32(o + 4 * i, 0);
      continue;
    }
    float t = whole / v;
    t = -t >= 0.0f ? 0.0f : t;
    t = 1.0f - t >= 0.0f ? t : 1.0f;
    if (kind == 3) {
      PutF32(o + 4 * i, 1.0f - t);
      continue;
    }
    t = t * steps;
    const int32_t k = int32_t(t);
    const float part = t - float(k);
    PutF32(o + 4 * i, curves::Fmadds(1.0f - part, F32(curve + 4 * k), F32(curve + 4 * k + 4) * part));
  }
  if (first) {
    if (all > n) std::memset(o + 4 * n, 0, 4 * (all - n));
    *(Raw(base, result) + 4) = 1;
    ::banjo::hot::Card(base, result + 4, 1);
  }
  ::banjo::hot::Card(base, out, 4 * all);
  return kOk;
}

}  // namespace fades

[[gnu::always_inline]] inline bool Fades(PPCContext& ctx, uint8_t* base) { return Tally(ctx, kFades, fades::Fades(ctx, base)); }

}  // namespace wc14::match
