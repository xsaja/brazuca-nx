// wc14-nx (2026-12-23): the early end of a guest iteration that always runs its full count (tools/newton_exit.py).
//
// The game solves for a point of a motion curve with Newton's method (sub_82950D78): up to 20 rounds of x = f(x), left early
// only on a flat slope. f reads nothing but x and values the loop does not change, so from the round that gives the same
// x again, bit for bit, every later round gives it too; and when x alternates between two values, the rounds left tell which
// one is last. Going() is the loop's own condition, false from the moment the last x is known: the x the loop ends with is
// the original's, bit for bit.
//
// No branch and no line more than the original has: the PGO profile of the functions stays valid.
// Before the first round both records hold all ones, a NaN in every lane. An x equal to it stops the loop at once, and the
// original leaves with that same x in its next round (a NaN slope is not greater than the limit).
#pragma once

#include <cstdint>

#include <simde/x86/sse4.1.h>

namespace rex::ppc {

struct FixedPoint {
  simde__m128i one = simde_mm_set1_epi32(-1);  // x a round ago
  simde__m128i two = simde_mm_set1_epi32(-1);  // x two rounds ago

  // more: the loop's own condition (rounds left > 0); x: what this round gave; left: the rounds the count still allows.
  [[gnu::always_inline]] inline bool Going(bool more, const float* x, int32_t left) {
    const simde__m128i now = simde_mm_castps_si128(simde_mm_load_ps(x));
    const bool same = Equal(now, one);
    const bool alternates = Equal(now, two);
    two = one;
    one = now;
    return bool(uint32_t(more) & uint32_t(!same) & uint32_t(!(uint32_t(alternates) & (~uint32_t(left) & 1u))));
  }

 private:
  [[gnu::always_inline]] static inline bool Equal(simde__m128i a, simde__m128i b) {
#if defined(__aarch64__)
    return vminvq_u32(vceqq_u32(simde__m128i_to_neon_u32(a), simde__m128i_to_neon_u32(b))) != 0;
#else
    return simde_mm_movemask_epi8(simde_mm_cmpeq_epi32(a, b)) == 0xFFFF;
#endif
  }
};

}  // namespace rex::ppc
