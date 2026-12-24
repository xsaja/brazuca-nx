// wc14-nx (2026-12-24): what tools/newton_once.py and the match natives (cpu/hot/wc14_step_natives.h) rest on, for all 2^32 numbers.
//
// The Switch's vrefp (frecpe and two rounds of frecps / fmulx, in the flush mode the game's code runs in) and the game's rounds of
// Newton with fused multiply-adds, worked out here with the PC's FMA from the Arm manual's definition of the estimate (its table is
// architectural: every core gives the same 8 bits):
//   1. the second of the game's rounds changes no number;
//   2. for 2^-126 <= |x| < 2^126 the result is the correctly rounded 1 / x, but for a significand of all ones: one step lower.
//
//   clang++ -O2 -mavx2 -mfma -std=c++20 -ffp-contract=off tools/tests/newton_once_test.cpp -o newton_once_test
#include <immintrin.h>

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>

using F = __m256;
using I = __m256i;
alignas(32) static int g_table[256];

static F Est(F x) {
  const I u = _mm256_castps_si256(x), sign = _mm256_and_si256(u, _mm256_set1_epi32(int(0x80000000u)));
  const I e = _mm256_and_si256(_mm256_srli_epi32(u, 23), _mm256_set1_epi32(255));
  const I t = _mm256_i32gather_epi32(g_table, _mm256_and_si256(_mm256_srli_epi32(u, 15), _mm256_set1_epi32(255)), 4);
  I r = _mm256_or_si256(t, _mm256_slli_epi32(_mm256_sub_epi32(_mm256_set1_epi32(253), e), 23));
  r = _mm256_andnot_si256(_mm256_cmpgt_epi32(e, _mm256_set1_epi32(252)), r);                                                // from 2^126 on: 0
  r = _mm256_blendv_epi8(r, _mm256_set1_epi32(0x7F800000), _mm256_cmpeq_epi32(e, _mm256_setzero_si256()));  // 0 (denormals are read as 0): infinity
  r = _mm256_or_si256(r, sign);
  return _mm256_blendv_ps(_mm256_castsi256_ps(r), _mm256_add_ps(x, x), _mm256_cmp_ps(x, x, _CMP_UNORD_Q));
}
// frecps: 2 - a * b, one rounding, 2 for 0 * infinity. fmulx: a * b, 2 (with the sign) for 0 * infinity.
static F ZeroInf(F a, F b) {
  const F z = _mm256_setzero_ps(), inf = _mm256_set1_ps(__builtin_inff()), m = _mm256_set1_ps(-0.0f);
  const F aa = _mm256_andnot_ps(m, a), bb = _mm256_andnot_ps(m, b);
  return _mm256_or_ps(_mm256_and_ps(_mm256_cmp_ps(aa, z, _CMP_EQ_OQ), _mm256_cmp_ps(bb, inf, _CMP_EQ_OQ)),
                      _mm256_and_ps(_mm256_cmp_ps(bb, z, _CMP_EQ_OQ), _mm256_cmp_ps(aa, inf, _CMP_EQ_OQ)));
}
static F Recps(F a, F b) { return _mm256_blendv_ps(_mm256_fnmadd_ps(a, b, _mm256_set1_ps(2)), _mm256_set1_ps(2), ZeroInf(a, b)); }
static F Mulx(F a, F b) {
  const F s = _mm256_and_ps(_mm256_xor_ps(a, b), _mm256_set1_ps(-0.0f));
  return _mm256_blendv_ps(_mm256_mul_ps(a, b), _mm256_or_ps(_mm256_set1_ps(2), s), ZeroInf(a, b));
}
static F Round(F r, F x) {  // vnmsubfp, vmaddfp
  const F m = _mm256_set1_ps(-0.0f), e = _mm256_xor_ps(_mm256_fmsub_ps(x, r, _mm256_set1_ps(1)), m);
  return _mm256_fmadd_ps(r, e, r);
}

int main() {
  for (uint32_t k = 0; k < 256; ++k) {
    const uint32_t a = (256 + k) * 2 + 1, b = (1u << 19) / a, r = (b + 1) / 2;
    g_table[k] = int((r & 255) << 15);
  }
  std::atomic<uint64_t> next{0}, second{0}, division{0}, ones{0}, nans{0};
  std::vector<std::thread> all;
  for (int t = 0; t < 8; ++t)
    all.emplace_back([&] {
      _mm_setcsr(_mm_getcsr() | 0x8040);  // the flush mode
      const I step = _mm256_setr_epi32(0, 1, 2, 3, 4, 5, 6, 7), inf = _mm256_set1_epi32(0x7F800000), low = _mm256_set1_epi32(0x007FFFFF);
      for (uint64_t c; (c = next.fetch_add(1)) < 4096;) {
        uint64_t s = 0, d = 0, o = 0, n = 0;
        for (uint64_t u = c << 20; u < (c + 1) << 20; u += 8) {
          const I bits = _mm256_add_epi32(_mm256_set1_epi32(int(uint32_t(u))), step);
          const F x = _mm256_castsi256_ps(bits);
          F r = Est(x);
          r = Mulx(r, Recps(x, r));
          r = Mulx(r, Recps(x, r));
          const F r1 = Round(r, x), r2 = Round(r1, x);
          // Of a NaN in the addend both rounds give the same NaN (Arm: the addend's comes first): alike here.
          const F both = _mm256_cmp_ps(r1, r2, _CMP_UNORD_Q);
          const int nan = _mm256_movemask_ps(_mm256_cmp_ps(r1, r1, _CMP_UNORD_Q)), nan2 = _mm256_movemask_ps(_mm256_cmp_ps(r2, r2, _CMP_UNORD_Q));
          const int same = _mm256_movemask_ps(_mm256_castsi256_ps(_mm256_cmpeq_epi32(_mm256_castps_si256(r1), _mm256_castps_si256(r2))));
          s += __builtin_popcount(~(same | (nan & nan2)) & 255);
          n += __builtin_popcount(nan);
          (void)both;
          const I e = _mm256_and_si256(_mm256_srli_epi32(bits, 23), _mm256_set1_epi32(255));
          const I good = _mm256_and_si256(_mm256_cmpgt_epi32(e, _mm256_setzero_si256()), _mm256_cmpgt_epi32(_mm256_set1_epi32(253), e));
          const I full = _mm256_cmpeq_epi32(_mm256_and_si256(bits, low), low);
          I q = _mm256_castps_si256(_mm256_div_ps(_mm256_set1_ps(1), x));
          q = _mm256_add_epi32(q, full);  // - 1
          const I eq = _mm256_cmpeq_epi32(q, _mm256_castps_si256(r2));
          d += __builtin_popcount(_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_andnot_si256(eq, good))));
          o += __builtin_popcount(_mm256_movemask_ps(_mm256_castsi256_ps(_mm256_and_si256(full, good))));
        }
        second += s, division += d, ones += o, nans += n;
      }
      (void)inf;
    });
  for (auto& t : all) t.join();
  std::printf("all 2^32 numbers: the second round changes %llu (%llu are NaN before it)\n", (unsigned long long)second, (unsigned long long)nans);
  std::printf("2^-126 to 2^126: the division, one lower for %llu significands of all ones, is another number for %llu\n", (unsigned long long)ones, (unsigned long long)division);
  std::puts(second || division ? "FAILED" : "OK");
  return second || division;
}
