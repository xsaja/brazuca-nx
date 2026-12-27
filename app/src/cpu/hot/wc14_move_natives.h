// wc14-nx (2026-12-26; docs/wc14-notes.md): sub_82F63E40, which of the game's animations fit what a player wants to do. 1.4 points of a
// core, more than half of it the match's main thread.
//
// A player's wish is a list of rows of 16 bytes, one byte sixteen times (r4); the animations are a table of the same rows, sixteen
// animations side by side, block after block (+128 of the search; +52 rows a block). A block's answer is a byte an animation: 0 it does
// not fit, else how well, 255 at best. The rows come in groups, whose ends are at +60 .. +112:
//   60 64 68 72  one, two, three or four rows of flags: at least one in common;
//   76           two rows, from and to: the two stretches meet;
//   80           two rows, a direction (a byte is a turn) and a width: nearer than both widths together;
//   84 88 92     two rows, from and to: what lies between the stretches is taken off, half of it, all of it, twice it;
//   96 100 104   a direction and a width: what is over the widths is taken off, in the same three ways;
//   108          one row of the wish, two of the table: equal where the second says so;
//   112          directions in space (sub_82F5F790): no search of a match has them; left to the generated code.
//
// The answer only goes down. Once it is 0 for the sixteen, the rest of the block changes nothing and is not read (one block in five after
// the flags alone). Four comparisons, four differences and their signs become one maximum of two saturated differences: the same bytes.
// Not reproduced: the volatile registers and the dead stack below the caller's frame.
// tools/match_natives.py puts the call in place; tools/tests/move_native_test.py. Key: wc14_hand_moves (wc14_match_natives.cpp).
#pragma once
#include <cstdint>
#include <cstring>

namespace wc14::match {

namespace moves {

enum : uint32_t { kOk = 0, kOff, kAddress, kShape, kSpace, kTable, kOverlap };

using B = simde__m128i;  // sixteen animations, in the order of memory
[[gnu::always_inline]] inline B Row(const uint8_t* p, uint32_t k) { return simde_mm_loadu_si128(reinterpret_cast<const B*>(p + 16u * k)); }
[[gnu::always_inline]] inline B Less(B a, B b) { return simde_mm_subs_epu8(a, b); }  // a - b, not under 0
[[gnu::always_inline]] inline B Low(B a, B b) { return simde_mm_min_epu8(a, b); }
[[gnu::always_inline]] inline B High(B a, B b) { return simde_mm_max_epu8(a, b); }
// The answers whose byte of x is 0 (or, IfSome, is not).
[[gnu::always_inline]] inline B IfNone(B x, B answer) { return simde_mm_and_si128(simde_mm_cmpeq_epi8(x, simde_mm_setzero_si128()), answer); }
[[gnu::always_inline]] inline B IfSome(B x, B answer) { return simde_mm_andnot_si128(simde_mm_cmpeq_epi8(x, simde_mm_setzero_si128()), answer); }
[[gnu::always_inline]] inline bool Nothing(B x) {
#if defined(__aarch64__)
  const uint64x2_t v = simde__m128i_to_neon_u64(x);
  return (vgetq_lane_u64(v, 0) | vgetq_lane_u64(v, 1)) == 0;
#else
  return simde_mm_movemask_epi8(simde_mm_cmpeq_epi8(x, simde_mm_setzero_si128())) == 0xFFFF;
#endif
}
// What lies between two stretches (0 when they meet), whichever way each was written.
[[gnu::always_inline]] inline B Between(const uint8_t* q, const uint8_t* t, uint32_t k) {
  const B q0 = Row(q, k), q1 = Row(q, k + 1), t0 = Row(t, k), t1 = Row(t, k + 1);
  return High(Less(Low(q0, q1), High(t0, t1)), Less(Low(t0, t1), High(q0, q1)));
}
// How far two directions are from each other, the short way round, and what the two widths make together.
[[gnu::always_inline]] inline B Apart(const uint8_t* q, const uint8_t* t, uint32_t k) {
  const B a = Row(q, k), b = Row(t, k);
  return Low(simde_mm_sub_epi8(a, b), simde_mm_sub_epi8(b, a));
}
[[gnu::always_inline]] inline B Width(const uint8_t* q, const uint8_t* t, uint32_t k) { return simde_mm_adds_epu8(Row(q, k + 1), Row(t, k + 1)); }
// Half of it, it, twice it (255 at most).
[[gnu::always_inline]] inline B Weighed(B x, uint32_t way) {
  if (way == 0) return simde_mm_and_si128(simde_mm_srli_epi16(x, 1), simde_mm_set1_epi8(0x7F));
  return way == 1 ? x : simde_mm_adds_epu8(x, x);
}
// Where a group that starts at row k and takes `rows` at a time leaves off.
[[gnu::always_inline]] inline uint32_t After(uint32_t k, uint32_t end, uint32_t rows) { return k >= end ? k : k + (end - k + rows - 1u) / rows * rows; }

[[gnu::always_inline]] inline uint32_t Go(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kMoves)) [[unlikely]] return kOff;
  using ::banjo::hot::Raw;
  const uint32_t search = ctx.r3.u32, wish = ctx.r4.u32 & ~15u, place = ctx.r7.u32 & ~15u;
  const int32_t from = ctx.r5.s32, to = ctx.r6.s32;
  if (!Good(search, 144)) return kAddress;
  if ((ctx.r4.u32 | ctx.r7.u32) & 15u || from < 0 || to < 0 || to > 0x100000) return kShape;
  const uint32_t first = uint32_t(from) / 16u, last = (uint32_t(to) + 15u) / 16u;
  if (first >= last) return kOk;
  const uint8_t* const s = Raw(base, search);
  const uint32_t rows = U32(s + 52), table = U32(s + 128);
  uint32_t end[14];
  for (uint32_t i = 0; i < 14; ++i) {
    end[i] = U32(s + 60 + 4 * i);
    if (end[i] > 512u) return kShape;
  }
  if (rows > 512u || (table & 15u)) return kShape;
  // Where each group starts: a group of several rows may end past its end.
  uint32_t k5 = 0;
  for (uint32_t i = 0; i < 4; ++i) k5 = After(k5, end[i], i + 1u);
  const uint32_t k6 = After(k5, end[4], 2), k7 = After(k6, end[5], 2);
  uint32_t k = k7;
  for (uint32_t i = 6; i < 12; ++i) k = After(k, end[i], 2);
  const uint32_t k9 = k, wishes = k9 > end[12] ? k9 : end[12], ones = wishes - k9;
  if (wishes < end[13]) return kSpace;
  const uint32_t deep = k9 + 2u * ones, count = last - first;  // the rows of a block that are read
  if (!Good(wish, 16u * wishes + 16u) || !Good(table + 16u * rows * first, 16u * (rows * (count - 1u) + deep) + 16u) || !Good(place + 16u * first, 16u * count))
    return kAddress;
  {  // the original's halves go through this mask
    const B seven = Row(Raw(base, 0x83CD9B70u), 0);
    if (!Nothing(simde_mm_xor_si128(seven, simde_mm_set1_epi8(0x7F)))) return kTable;
  }
  if (Meet(place + 16u * first, 16u * count, wish, 16u * wishes) || Meet(place + 16u * first, 16u * count, search, 144) ||
      Meet(place + 16u * first, 16u * count, table + 16u * rows * first, 16u * (rows * (count - 1u) + deep)))
    return kOverlap;
  const uint8_t* const q = Raw(base, wish);
  const uint8_t* t = Raw(base, table + 16u * rows * first);
  uint8_t* out = Raw(base, place + 16u * first);
  ::banjo::hot::Card(base, place + 16u * first, 16u * count);
  for (uint32_t b = first; b < last; ++b, t += 16u * rows, out += 16) {
    B fits = simde_mm_set1_epi8(-1);
    uint32_t r = 0;
    const auto both = [&](uint32_t i) __attribute__((always_inline)) { return simde_mm_and_si128(Row(q, i), Row(t, i)); };
    for (; r < end[0]; r += 1) fits = IfSome(both(r), fits);
    for (; r < end[1]; r += 2) fits = IfSome(simde_mm_or_si128(both(r), both(r + 1)), fits);
    for (; r < end[2]; r += 3) fits = IfSome(simde_mm_or_si128(simde_mm_or_si128(both(r), both(r + 1)), both(r + 2)), fits);
    for (; r < end[3]; r += 4)
      fits = IfSome(simde_mm_or_si128(simde_mm_or_si128(both(r), both(r + 1)), simde_mm_or_si128(both(r + 2), both(r + 3))), fits);
    if (r && Nothing(fits)) goto done;
    if (r < k7) {
      for (; r < end[4]; r += 2) fits = IfNone(Between(q, t, r), fits);
      for (; r < end[5]; r += 2) fits = IfSome(Less(Width(q, t, r), Apart(q, t, r)), fits);
      if (r < deep && Nothing(fits)) goto done;
    }
    for (uint32_t way = 0; way < 3; ++way)
      for (; r < end[6 + way]; r += 2) fits = Less(fits, Weighed(Between(q, t, r), way));
    for (uint32_t way = 0; way < 3; ++way)
      for (; r < end[9 + way]; r += 2) fits = Less(fits, Weighed(Less(Apart(q, t, r), Width(q, t, r)), way));
    for (uint32_t y = r; r < end[12]; r += 1, y += 2)
      fits = IfNone(simde_mm_and_si128(simde_mm_xor_si128(Row(q, r), Row(t, y)), Row(t, y + 1)), fits);
  done:
    simde_mm_storeu_si128(reinterpret_cast<B*>(out), fits);
  }
  return kOk;
}

}  // namespace moves

// r3 = the search, r4 = the wish, r5 and r6 = from which animation to which, r7 = where the answers go, r8 for sub_82F5F790.
[[gnu::always_inline]] inline bool Moves(PPCContext& __restrict ctx, uint8_t* base) { return Tally(ctx, kMoves, moves::Go(ctx, base)); }

}  // namespace wc14::match
