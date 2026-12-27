// wc14-nx (2026-12-23): the repeated-work census (tools/repeat_sites.py, tools/repeat_census.py, app/src/cpu/wc14_repeat.cpp).
// REX_REPEAT_CALL(n, ctx, base): the n-th function of app/src/cpu/wc14_repeat_sites.inc was called with these registers. 0, always.
//
// Declared pure, which it is not (it counts): the compiler then sees no call that could end or leave the function, so the
// functions' control flow, and with it their PGO profile, stays as it was. noipa keeps its body and its constant result
// out of sight. A call the compiler drops or moves only costs a count.
//
// Since 2026-12-26 only in a build with REX_REPEAT_CENSUS_ON: with the census off the calls were still made, 356,000 a second in a
// match (run 53), and the caller has everything in memory for each. No control flow goes with them: the PGO profile stays valid.
#pragma once

#include <cstdint>

struct PPCContext;

#if defined(REX_REPEAT_CENSUS_ON) && defined(__SWITCH__) && defined(__GNUC__) && !defined(__clang__)
extern "C" __attribute__((pure, noipa, nothrow)) uint64_t RexRepeatCall(uint32_t site, const PPCContext* ctx, const uint8_t* base) noexcept;
#define REX_REPEAT_CALL(n, c, b) RexRepeatCall((n), &(c), (b))
#else
#define REX_REPEAT_CALL(n, c, b) uint64_t(0)
#endif
