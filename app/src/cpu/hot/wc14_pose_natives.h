// wc14-nx (2026-12-24; console run 56, docs/wc14-notes.md): a skeleton's pose between two frames of a clip, 8.2 points of a core in
// the match (the frame thread).
//
//   sub_825A5448  r3 = the model, r4 / r5 = the two frames, r9 = the clip, f1 = how far between them, f2 = the scale of the
//                 positions; out: r7 = a matrix a bone, the stack's sixth word = the clip's other numbers.
//
// The original copies the model's bind matrices, turns each bone the clip moves into a matrix (its scale, quaternion and position
// from the frames or, where they do not change, from the clip's constants; 16-bit floats), and then goes over all bones again to
// join each with its parent. Here: four bones at a time, a number of each in a vector's four lanes, and each joined with its parent
// at once, taking its numbers from those lanes; a bone the clip does not move comes straight from the bind matrices. One pass over
// each matrix instead of three, 105 instructions a bone on the Switch instead of 406.
//
// The same bits in every number (tools/tests/pose_natives_test.py, with calls of a real match among them): the operations are the
// original's, in its order; a lane does not know its neighbours, the estimates included. Any call out of the shape below is left to
// the generated code before anything is written: the bones of the clip in ascending order, every parent before its children.
// Not reproduced: the volatile registers and the dead stack.
// tools/match_natives.py puts the calls in place. Key: wc14_hand_pose (wc14_match_natives.cpp). On the PC the generated code runs;
// its test compiles this file with simde's NEON.
#pragma once
#include <cstdint>
#include <cstring>

#if defined(__aarch64__)
#include <arm_neon.h>
#define WC14_POSE_NEON 1
#elif defined(WC14_POSE_NEON_TEST)
#define WC14_POSE_NEON 1
#else
#define WC14_POSE_NEON 0
#endif

namespace wc14::match {

namespace pose {

enum : uint32_t { kOk = 0, kOff, kOther, kAddress, kShape, kOrder, kMeet, kMask };

#if WC14_POSE_NEON
using F4 = float32x4_t;

#if defined(__aarch64__)
[[gnu::always_inline]] inline F4 N(simde__m128 v) { return simde__m128_to_neon_f32(v); }
[[gnu::always_inline]] inline simde__m128 X(F4 v) { return simde__m128_from_neon_f32(v); }
#else
[[gnu::always_inline]] inline F4 N(simde__m128 v) { return simde_float32x4_from_m128(v); }
[[gnu::always_inline]] inline simde__m128 X(F4 v) { return simde_float32x4_to_m128(v); }
#endif
#if defined(__aarch64__) && defined(REX_VMX_FUSED_MADD)
#define WC14_POSE_FUSED 1
#else
#define WC14_POSE_FUSED 0
#endif

// a * b + c, with the vector unit's rounding on this host.
[[gnu::always_inline]] inline F4 Madd(F4 a, F4 b, F4 c) { return N(REX_VMADDFP(X(a), X(b), X(c))); }
// c - a * b. The original's -(a * b - c) has the other sign when that is nothing at all; `c` is 0.5 with a = b (no float squared is
// 0.5) or 1 with the result added to something: with one rounding the two are the same there.
[[gnu::always_inline]] inline F4 Less(F4 a, F4 b, F4 c) {
#if WC14_POSE_FUSED
  return vfmsq_f32(c, a, b);
#else
  return N(REX_VNMSUBFP(X(a), X(b), X(c)));
#endif
}
template <int K>
[[gnu::always_inline]] inline F4 MulLane(F4 a, F4 v) {
  return vmulq_f32(a, vdupq_laneq_f32(v, K));
}
template <int K>
[[gnu::always_inline]] inline F4 MaddLane(F4 a, F4 v, F4 c) {
#if WC14_POSE_FUSED
  return vfmaq_laneq_f32(c, a, v, K);
#else
  return Madd(a, vdupq_laneq_f32(v, K), c);
#endif
}
[[gnu::always_inline]] inline F4 Get(const uint8_t* p) { return vreinterpretq_f32_u8(vrev32q_u8(vld1q_u8(p))); }
[[gnu::always_inline]] inline void Put(uint8_t* p, F4 v) { vst1q_u8(p, vrev32q_u8(vreinterpretq_u8_f32(v))); }
[[gnu::always_inline]] inline uint32_t U16(const uint8_t* p) {
  uint16_t u;
  std::memcpy(&u, p, 2);
  return __builtin_bswap16(u);
}

// Four of the 360's 16-bit floats (no infinity, no NaN; a denormal is a zero with its sign). Widened by 13 bits the exponent lies in
// a float's, 112 too low, the sign over the four top bits. A denormal is one there too, and the flush mode (on, Pose) takes it as zero.
[[gnu::always_inline]] inline F4 Wide(int16x4_t h) {
  const uint32x4_t u = vbicq_u32(vreinterpretq_u32_s32(vshll_n_s16(h, 13)), vdupq_n_u32(0x70000000u));
  return vmulq_f32(vreinterpretq_f32_u32(u), vdupq_n_f32(0x1p112f));
}
[[gnu::always_inline]] inline int16x8_t Halves(const uint8_t* a, const uint8_t* b) {
  return vreinterpretq_s16_u8(vrev16q_u8(vcombine_u8(vld1_u8(a), vld1_u8(b))));
}
// The four 16-bit floats at each of four places: the first ones, the second ones ...
struct Quad {
  int16x8_t xy, zw;
  [[gnu::always_inline]] Quad(const uint8_t* p0, const uint8_t* p1, const uint8_t* p2, const uint8_t* p3) {
    const int16x8_t u = Halves(p0, p1), v = Halves(p2, p3);
    const int16x8_t even = vuzp1q_s16(u, v), odd = vuzp2q_s16(u, v);
    xy = vuzp1q_s16(even, odd), zw = vuzp2q_s16(even, odd);
  }
  [[gnu::always_inline]] F4 x() const { return Wide(vget_low_s16(xy)); }
  [[gnu::always_inline]] F4 y() const { return Wide(vget_high_s16(xy)); }
  [[gnu::always_inline]] F4 z() const { return Wide(vget_low_s16(zw)); }
  [[gnu::always_inline]] F4 w() const { return Wide(vget_high_s16(zw)); }
};

// The matrices of four bones, a number of each bone in each vector: the rows a, b, c (their fourth number is 0) and the position
// (its fourth is 1).
struct Rows {
  F4 ax, ay, az, bx, by, bz, cx, cy, cz, x, y, z;
};

struct Mix {
  F4 t, none;  // how far between the frames, four times; 0 * t: what a number that does not change gets added
  [[gnu::always_inline]] F4 operator()(F4 a, F4 b) const { return Madd(vsubq_f32(b, a), t, a); }
};

// Four bones. `own`: their constants (20 bytes each: scale, quaternion, position), flags: a byte each (4: the scale is in the
// frames, 1: the quaternion, 2: the position), pa / pb: where the two frames stand. Nothing is read beyond the data: a position's
// three numbers are read with the two bytes before them.
[[gnu::always_inline]] inline Rows Turn(const uint8_t* own, uint32_t flags, const uint8_t*& pa, const uint8_t*& pb, const Mix& mix) {
  using P = const uint8_t*;
  Rows r;
  F4 sx, sy, sz;
  P qa[4], qb[4];
  if (!(flags & 0x06060606u)) [[likely]] {
    const auto place = [&](uint32_t k) __attribute__((always_inline)) {
      const uintptr_t c = uintptr_t(own + 20 * k + 6), in = uintptr_t(0) - (flags >> (8 * k) & 1u);  // all ones: in the frames
      qa[k] = P((uintptr_t(pa) & in) | (c & ~in)), qb[k] = P((uintptr_t(pb) & in) | (c & ~in));
      pa += in & 8, pb += in & 8;
    };
    place(0), place(1), place(2), place(3);
    const Quad c(own, own + 20, own + 40, own + 60), d(own + 12, own + 32, own + 52, own + 72);
    sx = vaddq_f32(c.x(), mix.none), sy = vaddq_f32(c.y(), mix.none), sz = vaddq_f32(c.z(), mix.none);
    r.x = vaddq_f32(d.y(), mix.none), r.y = vaddq_f32(d.z(), mix.none), r.z = vaddq_f32(d.w(), mix.none);
  } else {
    uint8_t big[2][4][8];  // the scales, two bytes more each
    P ta[4], tb[4];
    const auto place = [&](uint32_t k) __attribute__((always_inline)) {
      const uint32_t f = flags >> (8 * k);
      const P c = own + 20 * k;
      std::memcpy(big[0][k], f & 4 ? pa : c, 6), std::memcpy(big[1][k], f & 4 ? pb : c, 6);
      uint32_t step = f & 4 ? 6 : 0;
      qa[k] = f & 1 ? pa + step : c + 6, qb[k] = f & 1 ? pb + step : c + 6;
      step += f & 1 ? 8 : 0;
      ta[k] = f & 2 ? pa + step - 2 : c + 12, tb[k] = f & 2 ? pb + step - 2 : c + 12;
      step += f & 2 ? 6 : 0;
      pa += step, pb += step;
    };
    std::memset(big, 0, sizeof(big));
    place(0), place(1), place(2), place(3);
    const Quad ca(big[0][0], big[0][1], big[0][2], big[0][3]), cb(big[1][0], big[1][1], big[1][2], big[1][3]);
    const Quad da(ta[0], ta[1], ta[2], ta[3]), db(tb[0], tb[1], tb[2], tb[3]);
    sx = mix(ca.x(), cb.x()), sy = mix(ca.y(), cb.y()), sz = mix(ca.z(), cb.z());
    r.x = mix(da.y(), db.y()), r.y = mix(da.z(), db.z()), r.z = mix(da.w(), db.w());
  }
  const Quad a(qa[0], qa[1], qa[2], qa[3]), b(qb[0], qb[1], qb[2], qb[3]);
  const F4 xa = a.x(), ya = a.y(), za = a.z(), wa = a.w(), xb = b.x(), yb = b.y(), zb = b.z(), wb = b.w();
  const auto pairs = [](F4 w0, F4 w1, F4 z0, F4 z1, F4 y0, F4 y1, F4 x0, F4 x1) __attribute__((always_inline)) {
    return vaddq_f32(vaddq_f32(vmulq_f32(w0, w1), vmulq_f32(z0, z1)), vaddq_f32(vmulq_f32(y0, y1), vmulq_f32(x0, x1)));
  };
  // The shorter way round: (b - a) t + a if the two point the same way, else -((b + a) t - a).
  const uint32x4_t top = vdupq_n_u32(0x80000000u);
  const uint32x4_t same = vandq_u32(vcgtq_f32(pairs(wa, wb, za, zb, ya, yb, xa, xb), vdupq_n_f32(0.0f)), top);
  const uint32x4_t other = veorq_u32(same, top);
  const auto flip = [](F4 v, uint32x4_t signs) __attribute__((always_inline)) {
    return vreinterpretq_f32_u32(veorq_u32(vreinterpretq_u32_f32(v), signs));
  };
  const auto between = [&](F4 u, F4 v) __attribute__((always_inline)) {
    return flip(Madd(vaddq_f32(v, flip(u, same)), mix.t, flip(u, other)), other);
  };
  F4 x = between(xa, xb), y = between(ya, yb), z = between(za, zb), w = between(wa, wb);
  // Its length to 1 (the estimate and one more step of the game's own), times the square root of 2.
  const F4 length = pairs(w, w, z, z, y, y, x, x), half = vdupq_n_f32(0.5f), root2 = vdupq_n_f32(0x1.6a09e6p+0f);
  const F4 e = N(REX_VRSQRTEFP(X(length)));
  const F4 by = Madd(vmulq_f32(e, half), Less(length, vmulq_f32(e, e), vdupq_n_f32(1.0f)), e);
  x = vmulq_f32(vmulq_f32(x, by), root2), y = vmulq_f32(vmulq_f32(y, by), root2);
  z = vmulq_f32(vmulq_f32(z, by), root2), w = vmulq_f32(vmulq_f32(w, by), root2);
  const F4 xy = vmulq_f32(x, y), yz = vmulq_f32(y, z), zx = vmulq_f32(z, x);
  const F4 wx = vmulq_f32(w, x), wy = vmulq_f32(w, y), wz = vmulq_f32(w, z);
  const F4 xx = Less(x, x, half), yy = Less(y, y, half), zz = Less(z, z, half);
  r.ax = vmulq_f32(vaddq_f32(yy, zz), sx), r.ay = vmulq_f32(vaddq_f32(xy, wz), sx), r.az = vmulq_f32(vsubq_f32(zx, wy), sx);
  r.bx = vmulq_f32(vsubq_f32(xy, wz), sy), r.by = vmulq_f32(vaddq_f32(zz, xx), sy), r.bz = vmulq_f32(vaddq_f32(yz, wx), sy);
  r.cx = vmulq_f32(vaddq_f32(zx, wy), sz), r.cy = vmulq_f32(vsubq_f32(yz, wx), sz), r.cz = vmulq_f32(vaddq_f32(xx, yy), sz);
  return r;
}

// The matrices' ways in and out. `list`: a second table of parents (FFFF: the bone has none, only its position is scaled); with it
// each position is written scaled and a parent's is taken back (`back`: 1 / scale), without it all are scaled at the end.
struct Walk {
  uint8_t* out;
  const uint8_t *rest, *parents, *list;
  F4 scale, back;
};
struct Parent {
  F4 p0, p1, p2, p3;
  template <bool kList>
  [[gnu::always_inline]] static Parent Of(const Walk& w, uint32_t i) {
    const uint8_t* const p = w.out + 64 * uint64_t(U16(w.parents + 2 * uint64_t(i)));
    const F4 last = Get(p + 48);
    return {Get(p), Get(p + 16), Get(p + 32), kList ? vmulq_f32(last, w.back) : last};
  }
};
template <bool kList>
[[gnu::always_inline]] inline bool Alone(const Walk& w, uint32_t i) {
  return kList && U16(w.list + 2 * uint64_t(i)) == 0xFFFFu;
}

// A bone the clip does not move and that has a parent.
template <bool kList>
[[gnu::noinline, gnu::cold]] inline void Joined(const Walk& w, uint32_t i) {
  const uint8_t* const from = w.rest + 64 * uint64_t(i);
  uint8_t* const to = w.out + 64 * uint64_t(i);
  if (i == 0) {
    std::memmove(to, from, 64);
    return;
  }
  const Parent p = Parent::Of<kList>(w, i);
  F4 v[4];
  for (uint32_t k = 0; k < 4; ++k) {
    const F4 r = Get(from + 16 * k);
    v[k] = MaddLane<3>(p.p3, r, MaddLane<2>(p.p2, r, MaddLane<1>(p.p1, r, MulLane<0>(p.p0, r))));
  }
  if (kList) v[3] = vmulq_f32(v[3], w.scale);
  for (uint32_t k = 0; k < 4; ++k) Put(to + 16 * k, v[k]);
}
// The bones before `i` that the clip does not move.
template <bool kList>
[[gnu::always_inline]] inline void Rest(const Walk& w, uint32_t next, uint32_t i) {
  for (; next < i; ++next) {
    if (!kList || next == 0 || !Alone<kList>(w, next)) [[unlikely]] {
      Joined<kList>(w, next);
      continue;
    }
    const uint8_t* const from = w.rest + 64 * uint64_t(next);
    uint8_t* const to = w.out + 64 * uint64_t(next);
    const uint8x16_t a = vld1q_u8(from), b = vld1q_u8(from + 16), c = vld1q_u8(from + 32);
    const F4 d = vmulq_f32(Get(from + 48), w.scale);
    vst1q_u8(to, a), vst1q_u8(to + 16, b), vst1q_u8(to + 32, c);
    Put(to + 48, d);
  }
}
// The bone in lane K, with no parent.
template <int K>
[[gnu::always_inline]] inline void Single(uint8_t* to, const Rows& r, bool scaled, F4 scale) {
  const auto row = [](F4 x, F4 y, F4 z, F4 v) __attribute__((always_inline)) {
    v = vsetq_lane_f32(vgetq_lane_f32(x, K), v, 0);
    v = vsetq_lane_f32(vgetq_lane_f32(y, K), v, 1);
    return vsetq_lane_f32(vgetq_lane_f32(z, K), v, 2);
  };
  const F4 zero = vdupq_n_f32(0.0f), at = row(r.x, r.y, r.z, vdupq_n_f32(1.0f));
  Put(to, row(r.ax, r.ay, r.az, zero)), Put(to + 16, row(r.bx, r.by, r.bz, zero)), Put(to + 32, row(r.cx, r.cy, r.cz, zero));
  Put(to + 48, scaled ? vmulq_f32(at, scale) : at);
}
// The bone in lane K, joined to its parent.
template <bool kList, int K>
[[gnu::always_inline]] inline void Join(const Walk& w, const Rows& r, uint32_t i) {
  uint8_t* const to = w.out + 64 * uint64_t(i);
  if (Alone<kList>(w, i)) [[unlikely]] {
    Single<K>(to, r, true, w.scale);
    return;
  }
  const Parent p = Parent::Of<kList>(w, i);
  const auto row = [&](F4 x, F4 y, F4 z, F4 last) __attribute__((always_inline)) {
    return Madd(p.p3, last, MaddLane<K>(p.p2, z, MaddLane<K>(p.p1, y, MulLane<K>(p.p0, x))));
  };
  const F4 zero = vdupq_n_f32(0.0f);
  const F4 a = row(r.ax, r.ay, r.az, zero), b = row(r.bx, r.by, r.bz, zero), c = row(r.cx, r.cy, r.cz, zero);
  const F4 d = row(r.x, r.y, r.z, vdupq_n_f32(1.0f));
  Put(to, a), Put(to + 16, b), Put(to + 32, c);
  Put(to + 48, kList ? vmulq_f32(d, w.scale) : d);
}

struct Clip {
  const uint8_t *map, *flags, *own;  // the bone each of the clip's is, their flags and constants
  uint32_t count, total;
};

// Up to four bones with others between them that the clip does not move, or with bone 0 not the first.
template <bool kList>
[[gnu::noinline]] inline void Gaps(const Walk& w, const Rows& r, const uint8_t* map, uint32_t n, uint32_t next) {
  const auto one = [&]<int K>() __attribute__((always_inline)) {
    const uint32_t i = U16(map + 2 * K);
    Rest<kList>(w, next, i);
    if (i == 0) [[unlikely]]
      Single<K>(w.out, r, false, w.scale);
    else
      Join<kList, K>(w, r, i);
    next = i + 1;
  };
  one.template operator()<0>();
  if (n > 1) [[likely]] one.template operator()<1>();
  if (n > 2) [[likely]] one.template operator()<2>();
  if (n > 3) [[likely]] one.template operator()<3>();
}

// `root`: the position of the clip's second bone, with every frame's own numbers.
template <bool kList>
[[gnu::always_inline]] inline void Bones(const Walk& w, const Clip& c, const uint8_t*& pa, const uint8_t*& pb, const Mix& mix, F4 root) {
  uint32_t next = 0;
  for (uint32_t e = 0; e < c.count; e += 4) {
    const uint32_t left = c.count - e, n = left < 4 ? left : 4;
    const uint8_t* own = c.own + 20 * uint64_t(e);
    uint32_t flags = 0;
    uint8_t tail[80];
    if (left >= 4) [[likely]] {
      std::memcpy(&flags, c.flags + e, 4);
    } else {  // the last ones: the lanes left over take the last bone's constants and write nothing
      for (uint32_t k = 0; k < 4; ++k) {
        std::memcpy(tail + 20 * k, own + 20 * (k < left ? k : left - 1), 20);
        if (k < left) flags |= uint32_t(c.flags[e + k]) << (8 * k);
      }
      own = tail;
    }
    __builtin_prefetch(own + 256), __builtin_prefetch(pa + 192), __builtin_prefetch(pb + 192);
    Rows r = Turn(own, flags, pa, pb, mix);
    if (e == 0) [[unlikely]] {
      r.x = vsetq_lane_f32(vgetq_lane_f32(root, 0), r.x, 1);
      r.y = vsetq_lane_f32(vgetq_lane_f32(root, 1), r.y, 1);
      r.z = vsetq_lane_f32(vgetq_lane_f32(root, 2), r.z, 1);
    }
    const uint8_t* const map = c.map + 2 * uint64_t(e);
    const uint32_t last = U16(map + 2 * (n - 1));
    if (last - next == n - 1) [[likely]] {  // one after the other
      if (next == 0) [[unlikely]]
        Single<0>(w.out, r, false, w.scale);
      else
        Join<kList, 0>(w, r, next);
      if (n > 1) [[likely]] Join<kList, 1>(w, r, next + 1);
      if (n > 2) [[likely]] Join<kList, 2>(w, r, next + 2);
      if (n > 3) [[likely]] Join<kList, 3>(w, r, next + 3);
    } else {
      const Rows copy = r;
      const Walk way = w;
      Gaps<kList>(way, copy, map, n, next);
    }
    next = last + 1;
  }
  Rest<kList>(w, next, c.total);
}

// The clip's bones go up, and every bone that is joined to a parent comes after it.
[[gnu::always_inline]] inline bool Ordered(const Clip& c, const uint8_t* parents, const uint8_t* list) {
  if (U16(c.map + 2 * (c.count - 1)) >= c.total) return false;
  uint32_t bad = 0;
  uint32_t i = 1;
  const auto eight = [](const uint8_t* p) { return vreinterpretq_u16_u8(vrev16q_u8(vld1q_u8(p))); };
  static constexpr uint16_t kUp[8] = {0, 1, 2, 3, 4, 5, 6, 7};
  const uint16x8_t up = vld1q_u16(kUp);
  uint16x8_t wrong = vdupq_n_u16(0);
  for (; i + 8 <= c.count; i += 8) wrong = vorrq_u16(wrong, vcgeq_u16(eight(c.map + 2 * i - 2), eight(c.map + 2 * i)));
  for (; i < c.count; ++i) bad |= U16(c.map + 2 * i - 2) >= U16(c.map + 2 * i);
  for (i = 1; i + 8 <= c.total; i += 8) {
    uint16x8_t late = vcgeq_u16(eight(parents + 2 * i), vaddq_u16(vdupq_n_u16(uint16_t(i)), up));
    if (list) late = vbicq_u16(late, vceqq_u16(eight(list + 2 * i), vdupq_n_u16(0xFFFF)));
    wrong = vorrq_u16(wrong, late);
  }
  for (; i < c.total; ++i) bad |= U16(parents + 2 * i) >= i && !(list && U16(list + 2 * i) == 0xFFFFu);
  return !bad && vmaxvq_u16(wrong) == 0;
}

// The clip's other numbers, after the bones' in the frames.
[[gnu::always_inline]] inline void Others(uint8_t* to, uint32_t count, const uint8_t* pa, const uint8_t* pb, const Mix& mix) {
  for (; count >= 8; count -= 8, to += 32, pa += 16, pb += 16) {
    const int16x8_t a = Halves(pa, pa + 8), b = Halves(pb, pb + 8);
    Put(to, mix(Wide(vget_low_s16(a)), Wide(vget_low_s16(b))));
    Put(to + 16, mix(Wide(vget_high_s16(a)), Wide(vget_high_s16(b))));
  }
  for (; count; pa += 8, pb += 8) {
    uint8_t four[16];
    Put(four, mix(Wide(vget_low_s16(Halves(pa, pa))), Wide(vget_low_s16(Halves(pb, pb)))));
    const uint32_t n = count < 4 ? count : 4;
    std::memcpy(to, four, 4 * n);
    to += 4 * n, count -= n;
  }
}

[[gnu::always_inline]] inline uint32_t Pose(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kPose)) [[unlikely]] return kOff;
  const uint32_t self = ctx.r3.u32, a = ctx.r4.u32, b = ctx.r5.u32, out = ctx.r7.u32, clip = ctx.r9.u32, sp = ctx.r1.u32;
  if ((out & 15u) || !Good(self, 24) || !Good(clip, 48) || !Good(sp, 88) || !Good(a, 16) || !Good(b, 16)) [[unlikely]] return kAddress;
  const uint8_t* const me = ::banjo::hot::Raw(base, self);
  const uint32_t own = U32(::banjo::hot::Raw(base, clip) + 44), bind = U32(me + 4), model = U32(me + 8), more = U32(me + 16);
  if (own == 0 || (me[20] && (ctx.r10.u32 & 0xFFu))) [[unlikely]] return kOther;  // the bind pose alone; another decoder
  if (!Good(model, 40) || !Good(more, 64)) [[unlikely]] return kAddress;
  const uint8_t* const md = ::banjo::hot::Raw(base, model);
  const uint32_t count = U32(md + 8), total = U32(md + 12), flags = U32(md + 20), parents = U32(md + 28), map = U32(md + 32),
                 list = U32(md + 36), others = U32(::banjo::hot::Raw(base, more) + 60), to = U32(::banjo::hot::Raw(base, sp) + 84);
  if (count < 2 || total < count || total > 2048 || others > 8192) [[unlikely]] return kShape;
  const uint32_t size = 64 * total, frame = 14 + 20 * count + 2 * others + 16;
  if (!Good(out, size) || !Good(flags, count) || !Good(parents, 2 * total) || !Good(map, 2 * count) || (list && !Good(list, 2 * total)) ||
      (bind && !Good(bind, size)) || !Good(own, 20 * count + 16) || !Good(a, frame) || !Good(b, frame) || (others && !Good(to, 4 * others)))
      [[unlikely]]
    return kAddress;
  if ((bind && Meet(out, size, bind, size)) || Meet(out, size, own, 20 * count + 16) || Meet(out, size, a, frame) || Meet(out, size, b, frame) ||
      Meet(out, size, map, 2 * count) || Meet(out, size, parents, 2 * total) || Meet(out, size, flags, count) ||
      (list && Meet(out, size, list, 2 * total)) ||
      (others && (Meet(to, 4 * others, a, frame) || Meet(to, 4 * others, b, frame) || Meet(to, 4 * others, out, size)))) [[unlikely]]
    return kMeet;
  static constexpr uint32_t kKeep = 0x83C9A190u;  // the game's mask of a row: three numbers, and 0 for the fourth
  const uint8_t* const keep = ::banjo::hot::Raw(base, kKeep);
  if ((U32(keep) & U32(keep + 4) & U32(keep + 8)) != 0xFFFFFFFFu || U32(keep + 12) != 0) [[unlikely]] return kMask;
  const Clip c = {::banjo::hot::Raw(base, map), ::banjo::hot::Raw(base, flags), ::banjo::hot::Raw(base, own), count, total};
  Walk w;
  w.out = ::banjo::hot::Raw(base, out);
  w.rest = bind ? ::banjo::hot::Raw(base, bind) : w.out;
  w.parents = ::banjo::hot::Raw(base, parents);
  w.list = list ? ::banjo::hot::Raw(base, list) : nullptr;
  if (!Ordered(c, w.parents, w.list)) [[unlikely]] return kOrder;

  ::banjo::hot::Card(base, out, size);
  if (others) ::banjo::hot::Card(base, to, 4 * others);
  ctx.fpscr.enableFlushMode();
  const float t = float(ctx.f1.f64), scale = float(ctx.f2.f64);
  const Mix mix = {vdupq_n_f32(t), vdupq_n_f32(0.0f * t)};
  const V one = Splat(1.0f), by = simde_mm_set_ps(1.0f, scale, scale, scale);
  w.scale = N(by);
  const uint8_t *pa = ::banjo::hot::Raw(base, a), *pb = ::banjo::hot::Raw(base, b);
  const F4 root = mix(Get(pa), Get(pb));
  pa += 14, pb += 14;
  if (list) {
    V r = REX_VREFP(by);
    r = REX_VMADDFP(r, REX_VNMSUBFP(r, by, one), r);
#if !defined(WC14_SWITCH_FLOATS)  // the Switch needs one round (tools/newton_once.py)
    r = REX_VMADDFP(r, REX_VNMSUBFP(r, by, one), r);
#endif
    w.back = N(simde_mm_mul_ps(r, one));
    Bones<true>(w, c, pa, pb, mix, root);
  } else {
    w.back = w.scale;
    Bones<false>(w, c, pa, pb, mix, root);
    if (ctx.f2.f64 != 1.0)
      for (uint8_t *p = w.out + 48, *const end = p + size; p != end; p += 64) Put(p, vmulq_f32(Get(p), w.scale));
  }
  if (others) Others(::banjo::hot::Raw(base, to), others, pa, pb, mix);
  ctx.r3.u64 = 0;
  return kOk;
}
#else
[[gnu::always_inline]] inline uint32_t Pose(PPCContext& __restrict, uint8_t*) { return kOff; }
#endif

}  // namespace pose

[[gnu::always_inline]] inline bool SkeletonPose(PPCContext& __restrict ctx, uint8_t* base) {
#if WC14_POSE_NEON
  return Tally(ctx, kPose, pose::Pose(ctx, base));
#else
  return false;
#endif
}

}  // namespace wc14::match
