// wc14-nx (2026-12-25; console runs 57 and 59, docs/wc14-notes.md): the matrices a model is drawn with, 3.5 points of a core in the
// match (the frame thread, every model of every picture).
//
//   sub_82FF6B78  r3 = bones, r4 = a second table of parents (FFFF: the bone is joined to its parent), r5 = the parents,
//                 r6 = each bone's matrix against its parent, r7 = out: each against the model.
//   sub_82FF6CA0  r3 = bones, r8 = the skin's own matrices, r9 = the bones' (the above), out (the stack's sixth word): three rows a
//                 bone, r8's times r9's turned on its side, for the vertex shader.
//
// Over half of the second one's time is waiting for r8's matrices: the game asks for them 128 bytes ahead, half a bone's work on the
// Switch, whose memory takes some 250 cycles. Here ten matrices ahead, and the first ten at once. And the turning is done by the
// load (ld4), which leaves nine multiplications a bone for sixteen; the first one copies and joins in one pass for two.
//
// The same bits in every number (tools/tests/bone_natives_test.py): each sum has the original's terms in its order. Where the original
// multiplies without adding, -0 is added here, which changes no number. Any other call (one matrix for all bones, the table of
// levels, the 225 bones and over whose rest is filled) is left to the generated code before anything is written.
// Not reproduced: the volatile registers and the dead stack.
// tools/match_natives.py puts the calls in place. Key: wc14_hand_bones (wc14_match_natives.cpp). On the PC the generated code runs; the
// test compiles this file with simde's NEON. After wc14_pose_natives.h.
#pragma once

namespace wc14::match {

namespace bones {

enum : uint32_t { kOk = 0, kOff, kOther, kAddress, kMeet };

#if WC14_POSE_NEON
using pose::F4;
using pose::Get;
using pose::MaddLane;
using pose::MulLane;
using pose::Put;
using pose::U16;

constexpr uint32_t kAhead = 640;  // bytes: ten matrices

// Row `a` times the matrix p0, p1, p2.
[[gnu::always_inline]] inline F4 Row(F4 a, F4 p0, F4 p1, F4 p2) { return MaddLane<2>(p2, a, MaddLane<1>(p1, a, MulLane<0>(p0, a))); }

[[gnu::always_inline]] inline uint32_t Join(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kBones)) [[unlikely]] return kOff;
  const uint32_t n = ctx.r3.u32, only = ctx.r4.u32, up = ctx.r5.u32, from = ctx.r6.u32, to = ctx.r7.u32;
  if (n < 2 || n > 1024 || !only || !up) [[unlikely]] return kOther;
  const uint32_t size = 64 * n;
  if (((from | to) & 15u) || !Good(from, size) || !Good(to, size) || !Good(only, 2 * n) || !Good(up, 2 * n)) [[unlikely]] return kAddress;
  if (Meet(to, size, from, size) || Meet(to, size, only, 2 * n) || Meet(to, size, up, 2 * n)) [[unlikely]] return kMeet;
  using ::banjo::hot::Raw;
  const uint8_t *const in = Raw(base, from), *const joined = Raw(base, only), *const parents = Raw(base, up);
  uint8_t* const out = Raw(base, to);
  ::banjo::hot::Card(base, to, size);
  ctx.fpscr.enableFlushMode();
  for (uint32_t b = 64; b < kAhead && b < size; b += 64) __builtin_prefetch(in + b);
  std::memcpy(out, in, 64);
  for (uint32_t i = 1; i < n; ++i) {
    const uint8_t* const a = in + 64 * i;
    uint8_t* const o = out + 64 * i;
    __builtin_prefetch(a + kAhead);
    if (U16(joined + 2 * i) != 0xFFFFu) {
      std::memcpy(o, a, 64);
      continue;
    }
    // A parent further on is still as it came when the original gets here.
    const uint32_t j = U16(parents + 2 * i);
    const uint8_t* const p = j >= i && j < n ? in + 64 * j : Raw(base, to + 64 * j);
    const F4 p0 = Get(p), p1 = Get(p + 16), p2 = Get(p + 32), p3 = Get(p + 48), last = Get(a + 48);
    const F4 r0 = Row(Get(a), p0, p1, p2), r1 = Row(Get(a + 16), p0, p1, p2), r2 = Row(Get(a + 32), p0, p1, p2);
    const F4 r3 = MaddLane<2>(p2, last, MaddLane<1>(p1, last, MaddLane<0>(p0, last, p3)));
    Put(o, r0), Put(o + 16, r1), Put(o + 32, r2), Put(o + 48, r3);
  }
  return kOk;
}

[[gnu::always_inline]] inline uint32_t Skin(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kBones)) [[unlikely]] return kOff;
  const uint32_t n = ctx.r3.u32, own = ctx.r8.u32, by = ctx.r9.u32, sp = ctx.r1.u32;
  if (n < 1 || n > 1024 || ((ctx.r5.u32 | ctx.r6.u32) & 0xFFu) || (n > 225 && (ctx.r7.u32 & 0xFFu))) [[unlikely]] return kOther;
  if (!Good(sp, 104)) [[unlikely]] return kAddress;
  using ::banjo::hot::Raw;
  const uint32_t to = U32(Raw(base, sp) + 100), size = 64 * n, rows = 48 * n;
  if (((own | by | to) & 15u) || !Good(own, size) || !Good(by, size) || !Good(to, rows)) [[unlikely]] return kAddress;
  if (Meet(to, rows, own, size) || Meet(to, rows, by, size) || Meet(to, rows, sp, 104)) [[unlikely]] return kMeet;
  const uint8_t *a = Raw(base, own), *b = Raw(base, by);
  uint8_t* o = Raw(base, to);
  ::banjo::hot::Card(base, to, rows);
  ctx.fpscr.enableFlushMode();
  for (uint32_t at = 64; at < kAhead && at < size; at += 64) __builtin_prefetch(a + at);
  const F4 none = vdupq_n_f32(-0.0f);
  for (const uint8_t* const end = a + size; a != end; a += 64, b += 64, o += 48) {
    __builtin_prefetch(a + kAhead);
    __builtin_prefetch(o + 384, 1);
    const uint8x16x4_t turned = [&]() __attribute__((always_inline)) {
      const uint32x4x4_t w = vld4q_u32(reinterpret_cast<const uint32_t*>(a));
      return uint8x16x4_t{{vreinterpretq_u8_u32(w.val[0]), vreinterpretq_u8_u32(w.val[1]), vreinterpretq_u8_u32(w.val[2]), vreinterpretq_u8_u32(w.val[3])}};
    }();
    const auto column = [&](uint32_t k) __attribute__((always_inline)) { return vreinterpretq_f32_u8(vrev32q_u8(turned.val[k])); };
    const F4 x = column(0), y = column(1), z = column(2);  // of the four rows
    const F4 b0 = Get(b), b1 = Get(b + 16), b2 = Get(b + 32), b3 = Get(b + 48);
    Put(o, MaddLane<0>(z, b2, MaddLane<0>(y, b1, MaddLane<0>(x, b0, vcopyq_laneq_f32(none, 3, b3, 0)))));
    Put(o + 16, MaddLane<1>(z, b2, MaddLane<1>(y, b1, MaddLane<1>(x, b0, vcopyq_laneq_f32(none, 3, b3, 1)))));
    Put(o + 32, MaddLane<2>(z, b2, MaddLane<2>(y, b1, MaddLane<2>(x, b0, vcopyq_laneq_f32(none, 3, b3, 2)))));
  }
  return kOk;
}
#endif

}  // namespace bones

[[gnu::always_inline]] inline bool BoneJoin(PPCContext& __restrict ctx, uint8_t* base) {
#if WC14_POSE_NEON
  return Tally(ctx, kBones, bones::Join(ctx, base));
#else
  return false;
#endif
}
[[gnu::always_inline]] inline bool BoneSkin(PPCContext& __restrict ctx, uint8_t* base) {
#if WC14_POSE_NEON
  return Tally(ctx, kBones, bones::Skin(ctx, base));
#else
  return false;
#endif
}

}  // namespace wc14::match
