// wc14-nx (2026-12-24; console runs 53 and 54, docs/wc14-notes.md): the game's audio processing thread takes 47 % of a core in
// the match. Hand-written natives of its dearest loops, the same bytes as the generated code in every sample and in the
// state they keep (tools/tests/audio_natives_test.py). What the console's profile counted (runs 50 and 50b) chose their forms:
//
//   sub_8392CDF8  the compressor, 9 points of a core. One million calls: always the linked mode (one gain for every channel),
//                 5.5 channels, 94 % of them listening to a side input instead of the channels they change (run 55 declined
//                 those: the count had been read backwards); only 6.5 % of the samples are over the threshold, and under it the
//                 exponent is 0, so the gain is pow(x, 0) = 1 whatever x is. The original does the log and the exp for all of
//                 them, sample by sample through the stack. Here the followers of up to 8 channels run side by side and the
//                 power is taken only for the vectors with a sample over the threshold.
//   sub_83912230, sub_83925248  two biquad filters, 4.5 points: 5.8 and 3.8 channels a call, one after another, each
//                 sample waiting for the last. The channels do not depend on each other: four in a vector, two vectors at once.
//   sub_8390B710  the same filter for one channel, 2.5 points: the input's part four samples at a time.
//   sub_8390C190  the resampler's interpolation: four samples at a time.
//
// For run 59 (the log of 58: the filters left 20 and 40 % of their calls to the generated code, the interpolation 11 %):
//   sub_83912230 and sub_83925248 with a new cutoff: the game's own maker of the coefficients, then the channels side by side;
//   sub_83911CE8, sub_83911E48, sub_83912388: three more filters that go channel by channel through sub_8390B710 (three quarters
//   of its calls), the same way (OtherFilter, in wc14_audio_calls.cpp);
//   sub_8390C190 for a count that is no multiple of four.
//
// Each declines (and the generated code runs) for any call out of those shapes, before it writes anything. Not reproduced:
// the volatile registers and the dead stack below the caller's frame. tools/audio_natives.py puts the calls in place.
// Keys: wc14_hand_audio_comp, wc14_hand_audio_biquad, wc14_hand_audio_interp (wc14_audio_natives.cpp).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>

// The makers of the two filters' coefficients (called from their copies' headers, tools/audio_natives.py).
REX_EXTERN(sub_8390BC88);
REX_EXTERN(sub_83914208);

namespace wc14::audio {

enum : uint32_t { kComp = 0, kBiquad = 1, kInterp = 2, kBus = 3, kGain = 4, kAhead = 5, kCount = 6 };

// How many calls each native did and how many it left to the generated code, and why, in the log now and then: run 55's
// compressor declined nearly every call and only the profile showed it. Racing threads may lose a count, no more.
enum : uint32_t { kTComp = 0, kTFilter1, kTFilter2, kTFilter, kTInterp, kTSend, kTRead, kTScale, kTShape, kTMeter, kTCopy, kTOther, kTallies };
constexpr uint32_t kReasons = 8;
struct TallyOf {
  uint32_t calls, declined, why[kReasons];
};
extern TallyOf g_tally[kTallies];
void ReportTally(uint32_t which);
[[gnu::always_inline]] inline void Bump(uint32_t& n) { __atomic_store_n(&n, __atomic_load_n(&n, __ATOMIC_RELAXED) + 1, __ATOMIC_RELAXED); }
[[gnu::always_inline]] inline bool Tally(uint32_t which, bool done) {
  TallyOf& t = g_tally[which];
  const uint32_t n = __atomic_load_n(&t.calls, __ATOMIC_RELAXED) + 1;
  __atomic_store_n(&t.calls, n, __ATOMIC_RELAXED);
  if (!done) [[unlikely]] Bump(t.declined);
  if (n >= 4096u && (n & (n - 1u)) == 0) [[unlikely]] ReportTally(which);
  return done;
}
// A filter with nothing to filter at its settings: the generated code's short way out, counted apart from the other declines.
[[gnu::always_inline]] inline bool Idle(uint32_t which) {
  Bump(g_tally[which].why[0]);
  return false;
}
// The compressor's declines, each with its reason.
[[gnu::always_inline]] inline bool No(uint32_t reason) {
  Bump(g_tally[kTComp].why[reason]);
  return false;
}
extern uint8_t g_on[kCount];  // 0 not read yet, 1 off, 2 on
bool Read(uint32_t which);
[[gnu::always_inline]] inline bool On(uint32_t which) {
  const uint8_t v = g_on[which];
  return v ? v == 2 : Read(which);
}

using V = simde__m128;
using I = simde__m128i;
using ::banjo::hand::audio_mix::LoadR;   // four floats, each byte-reversed where it stands: lane k = sample k
using ::banjo::hand::audio_mix::StoreR;

// One rounding, as the generated fmadds (rex/ppc/fma_single.h), whatever REX_VMADDFP is.
[[gnu::always_inline]] inline V Fma(V a, V b, V c) {
#if defined(__aarch64__)
  return simde__m128_from_neon_f32(vfmaq_f32(simde__m128_to_neon_f32(c), simde__m128_to_neon_f32(a), simde__m128_to_neon_f32(b)));
#elif defined(__FMA__)
  return _mm_fmadd_ps(a, b, c);
#else
  alignas(16) float x[4], y[4], z[4];
  simde_mm_store_ps(x, a), simde_mm_store_ps(y, b), simde_mm_store_ps(z, c);
  for (int k = 0; k < 4; ++k) z[k] = std::fmaf(x[k], y[k], z[k]);
  return simde_mm_load_ps(z);
#endif
}
[[gnu::always_inline]] inline V Splat(float f) { return simde_mm_set1_ps(f); }
[[gnu::always_inline]] inline V SplatU(uint32_t u) { return simde_mm_castsi128_ps(simde_mm_set1_epi32(int32_t(u))); }
[[gnu::always_inline]] inline V Neg(V v) { return simde_mm_xor_ps(v, SplatU(0x80000000u)); }
[[gnu::always_inline]] inline I Bits(V v) { return simde_mm_castps_si128(v); }
[[gnu::always_inline]] inline V Floats(I v) { return simde_mm_castsi128_ps(v); }
[[gnu::always_inline]] inline V Select(V mask, V a, V b) {  // mask ? b : a
  return Floats(simde_mm_or_si128(simde_mm_andnot_si128(Bits(mask), Bits(a)), simde_mm_and_si128(Bits(mask), Bits(b))));
}
[[gnu::always_inline]] inline bool Any(V mask) {
#if defined(__aarch64__)
  const uint32x4_t m = vreinterpretq_u32_f32(simde__m128_to_neon_f32(mask));
  return vget_lane_u64(vreinterpret_u64_u32(vorr_u32(vget_low_u32(m), vget_high_u32(m))), 0) != 0;
#else
  return simde_mm_movemask_ps(mask) != 0;
#endif
}
[[gnu::always_inline]] inline void Transpose(V& a, V& b, V& c, V& d) {
  const V t0 = simde_mm_unpacklo_ps(a, b), t1 = simde_mm_unpackhi_ps(a, b), t2 = simde_mm_unpacklo_ps(c, d),
          t3 = simde_mm_unpackhi_ps(c, d);
  a = simde_mm_movelh_ps(t0, t2), b = simde_mm_movehl_ps(t2, t0), c = simde_mm_movelh_ps(t1, t3), d = simde_mm_movehl_ps(t3, t1);
}

[[gnu::always_inline]] inline uint32_t U32(const uint8_t* p) {
  uint32_t u;
  std::memcpy(&u, p, 4);
  return __builtin_bswap32(u);
}
[[gnu::always_inline]] inline uint32_t U16(const uint8_t* p) { return uint32_t(p[0]) << 8 | p[1]; }
[[gnu::always_inline]] inline float F32(const uint8_t* p) {
  const uint32_t u = U32(p);
  float f;
  std::memcpy(&f, &u, 4);
  return f;
}
[[gnu::always_inline]] inline void PutU32(uint8_t* p, uint32_t u) {
  u = __builtin_bswap32(u);
  std::memcpy(p, &u, 4);
}
[[gnu::always_inline]] inline void PutF32(uint8_t* p, float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  PutU32(p, u);
}
[[gnu::always_inline]] inline bool Meet(uint32_t a, uint32_t an, uint32_t b, uint32_t bn) {
  return uint64_t(a) < uint64_t(b) + bn && uint64_t(b) < uint64_t(a) + an;
}
[[gnu::always_inline]] inline bool Good(uint32_t a, uint32_t n) { return a >= 0x10000u && ::banjo::hand::detail::Straight(a, n); }

constexpr uint32_t kBlock = 256, kBytes = kBlock * 4, kMaxChannels = 8;
constexpr uint32_t kIn = 30860, kOut = 30864;  // the mixer's two channel sets (+4 the samples, +14 the stride in floats), swapped by each effect
constexpr float kTiny = 0x1.2725de0000000p-60f;       // 82 1E AE F4: 1.0e-18, added so nothing decays into denormals

// The channels a call reads and writes.
struct Channels {
  uint32_t in, out, in_step, out_step, count;
};
[[gnu::always_inline]] inline bool Find(uint8_t* base, uint32_t mixer, uint32_t count, Channels& c) {
  if (count == 0 || count > kMaxChannels || !Good(mixer, kOut + 4)) return false;
  const uint8_t* const m = ::banjo::hot::Raw(base, mixer);
  const uint32_t si = U32(m + kIn), so = U32(m + kOut);
  if (!Good(si, 16) || !Good(so, 16)) return false;
  const uint8_t *const pi = ::banjo::hot::Raw(base, si), *const po = ::banjo::hot::Raw(base, so);
  c = {U32(pi + 4), U32(po + 4), U16(pi + 14) * 4u, U16(po + 14) * 4u, count};
  const uint32_t in_bytes = c.in_step * (count - 1) + kBytes, out_bytes = c.out_step * (count - 1) + kBytes;
  return ((c.in | c.out | c.in_step | c.out_step) & 15u) == 0 && (count == 1 || c.out_step >= kBytes) && Good(c.in, in_bytes) &&
         Good(c.out, out_bytes) && !Meet(c.in, in_bytes, c.out, out_bytes) && !Meet(c.out, out_bytes, mixer + kIn, 8) &&
         !Meet(c.out, out_bytes, si, 16) && !Meet(c.out, out_bytes, so, 16);
}
[[gnu::always_inline]] inline void Swap(uint8_t* base, uint32_t mixer) {
  uint8_t* const p = ::banjo::hot::Raw(base, mixer + kIn);
  const uint32_t a = U32(p), b = U32(p + 4);
  ::banjo::hot::Card(base, mixer + kIn, 8);
  PutU32(p, b);
  PutU32(p + 4, a);
}

// ---- the compressor ------------------------------------------------------------------------------------------------------------

// The original's inlined power: 2^(e * log2 |x|) by the estimates, with its special cases.
[[gnu::always_inline]] inline V Power(V x, V e) {
  const V zero = simde_mm_setzero_ps(), sign = SplatU(0x80000000u);
  const I odd = simde_mm_and_si128(::rex::ppc::simde_mm_vctsxs(e), simde_mm_set1_epi32(1));
  const V minus = simde_mm_and_ps(simde_mm_and_ps(x, sign), Floats(simde_mm_slli_epi32(odd, 31)));
  const V whole = simde_mm_cmpeq_ps(e, simde_mm_round_ps(e, SIMDE_MM_FROUND_TO_ZERO | SIMDE_MM_FROUND_NO_EXC));
  const V e_neg = simde_mm_cmpgt_ps(zero, e), e_zero = simde_mm_cmpeq_ps(e, zero);
  const V x_zero = simde_mm_cmpeq_ps(x, zero), x_neg = simde_mm_cmpgt_ps(zero, x);
  const V y = simde_mm_mul_ps(REX_VLOGEFP(simde_mm_andnot_ps(sign, x)), e);
  const V n = simde_mm_round_ps(y, SIMDE_MM_FROUND_TO_NEG_INF | SIMDE_MM_FROUND_NO_EXC);
  const V f = simde_mm_sub_ps(y, n);
  V p = Splat(1.8775767e-3f);
  p = REX_VMADDFP(p, f, Splat(8.9893397e-3f));
  p = REX_VMADDFP(p, f, Splat(5.5826318e-2f));
  p = REX_VMADDFP(p, f, Splat(2.4015361e-1f));
  p = REX_VMADDFP(p, f, Splat(6.9315308e-1f));
  p = REX_VMADDFP(p, f, Splat(1.0f));
  p = simde_mm_mul_ps(
      p, Floats(simde_mm_slli_epi32(simde_mm_add_epi32(simde_mm_cvttps_epi32(n), simde_mm_set1_epi32(127)), 23)));
  p = simde_mm_or_ps(p, minus);
  V special = Select(simde_mm_andnot_ps(e_neg, x_zero), SplatU(0x7FC00000u), minus);
  special = Select(e_zero, special, Splat(1.0f));
  return Select(simde_mm_or_ps(simde_mm_andnot_ps(whole, x_neg), simde_mm_or_ps(x_zero, e_zero)), p, special);
}

struct CompState {
  float keep, threshold, slope;  // the follower's share of its last value; the level and the exponent over it
  bool larger;                   // across the channels: the largest gain, not the smallest
};

// The gains of the block, before the smoothing: one per sample for all the channels.
template <uint32_t G>
[[gnu::always_inline]] inline void Gains(PPCContext& __restrict ctx, const uint8_t* in, const Channels& c, uint8_t* follow,
                                         const CompState& k, float* __restrict gain) {
  const V keep = Splat(k.keep), take = Splat(1.0f - k.keep), tiny = Splat(kTiny), level = Splat(k.threshold), one = Splat(1.0f);
  const V scale = Splat(1.0f / k.threshold), slope = Splat(k.slope), positive = SplatU(0x7FFFFFFFu);
  const uint8_t* p[4 * G];
  V env[G];
  alignas(16) float last[4 * G];
  for (uint32_t ch = 0; ch < 4 * G; ++ch) {
    const uint32_t from = ch < c.count ? ch : 0;  // an unused lane repeats channel 0
    p[ch] = in + c.in_step * from;
    last[ch] = F32(follow + 4 * from);
  }
  for (uint32_t g = 0; g < G; ++g) env[g] = simde_mm_load_ps(last + 4 * g);
  for (uint32_t i = 0; i < kBlock; i += 32) {
    V e[32][G];
    ctx.fpscr.disableFlushMode();
    for (uint32_t t = 0; t < 32; t += 4) {
      V x[G][4];
#pragma GCC unroll 2
      for (uint32_t g = 0; g < G; ++g) {
#pragma GCC unroll 4
        for (uint32_t q = 0; q < 4; ++q) x[g][q] = simde_mm_and_ps(LoadR(p[4 * g + q] + 4 * (i + t)), positive);
        Transpose(x[g][0], x[g][1], x[g][2], x[g][3]);
      }
#pragma GCC unroll 4
      for (uint32_t q = 0; q < 4; ++q)
#pragma GCC unroll 2
        for (uint32_t g = 0; g < G; ++g)
          e[t + q][g] = env[g] = simde_mm_add_ps(Fma(x[g][q], take, simde_mm_mul_ps(keep, env[g])), tiny);
    }
    ctx.fpscr.enableFlushMode();
    for (uint32_t t = 0; t < 32; t += 4) {
      V over = simde_mm_cmpgt_ps(e[t][0], level);
#pragma GCC unroll 8
      for (uint32_t q = 1; q < 4 * G; ++q) over = simde_mm_or_ps(over, simde_mm_cmpgt_ps(e[t + q / G][q % G], level));
      if (!Any(over)) [[likely]] {
        simde_mm_store_ps(gain + i + t, one);
        continue;
      }
      I all{};
      for (uint32_t g = 0; g < G; ++g) {
        V s[4] = {e[t][g], e[t + 1][g], e[t + 2][g], e[t + 3][g]};
        Transpose(s[0], s[1], s[2], s[3]);
        for (uint32_t q = 0; q < 4 && 4 * g + q < c.count; ++q) {
          const V above = simde_mm_cmpgt_ps(s[q], level);
          V r = one;
          if (Any(above)) r = Power(Select(above, one, simde_mm_mul_ps(s[q], scale)), simde_mm_and_ps(above, slope));
          if (4 * g + q == 0) all = Bits(r);
          else all = k.larger ? simde_mm_max_epu32(all, Bits(r)) : simde_mm_min_epu32(all, Bits(r));
        }
      }
      simde_mm_store_si128((I*)(gain + i + t), all);
    }
  }
  for (uint32_t g = 0; g < G; ++g) simde_mm_store_ps(last + 4 * g, env[g]);
  for (uint32_t ch = 0; ch < c.count; ++ch) PutF32(follow + 4 * ch, last[ch]);
}

// sub_83903978: a one-pole smoothing, one coefficient while the gain falls and another while it rises. Both next values are made
// and one is taken: the sample to sample wait is one multiply-add. `c` is the value negated, as the original has it before its fneg.
[[gnu::always_inline]] inline float Smooth(float* __restrict gain, float prev, float fall_a, float fall_b, float rise_a, float rise_b) {
  alignas(16) float nt1[8], nt2[8], nx[8];
  const V b1 = Splat(fall_b), b2 = Splat(rise_b), tiny = Splat(kTiny);
  float c = -prev;
  for (uint32_t i = 0; i < kBlock; i += 8) {
#pragma GCC unroll 2
    for (uint32_t h = 0; h < 8; h += 4) {
      const V x = simde_mm_load_ps(gain + i + h);
      simde_mm_store_ps(nx + h, Neg(x));
      simde_mm_store_ps(nt1 + h, Neg(Fma(b1, x, tiny)));
      simde_mm_store_ps(nt2 + h, Neg(Fma(b2, x, tiny)));
    }
#pragma GCC unroll 8
    for (uint32_t h = 0; h < 8; ++h) {
      const float c1 = __builtin_fmaf(-fall_a, c, nt1[h]), c2 = __builtin_fmaf(-rise_a, c, nt2[h]);
      c = nx[h] > c ? c1 : c2;
      gain[i + h] = -c;
    }
  }
  return -c;
}

// The side input: what the followers listen to instead of the channels, a sum other voices add up in a block of its own.
// r6 -> +0 a mode (0: a ramp first when a flag says so; never in the profile, declined), +16 the block, +20 its channels,
// +21 "held". The block: 1024 bytes a channel, at the end of them a word (bit 31 kept) and a value a channel, then its lock.
// Held while it is read, zeroed after.
struct Side {
  uint32_t head, data, lock, bytes;
};
[[gnu::always_inline]] inline bool FindSide(uint8_t* base, uint32_t side, uint32_t count, Side& d) {
  if (!Good(side, 24)) return false;
  const uint8_t* const p = ::banjo::hot::Raw(base, side);
  const uint32_t n = p[20];
  d = {side + 16, U32(p + 16), 0, n * kBytes};
  if (U32(p) == 0 || n < count || n > 16u || (d.data & 3u)) return false;
  d.lock = d.data + ((n * 1028u + 19u) & ~15u);
  return Good(d.data, n * 1028u + 64u) && !Meet(side, 24, d.data, n * 1028u + 64u);
}

// r3 = the compressor, r4 = the mixer, r5 = channels, r6 = a side input, r8 = the largest gain. pow(): the game's own pow
// (sub_82434C08), f1 and f2 in ctx, its result in ctx.f1. hold(true / false): the critical section at ctx.r3, in and out.
template <class P, class H>
[[gnu::always_inline]] inline bool CompressorRun(PPCContext& __restrict ctx, uint8_t* base, P&& pow, H&& hold) {
  if (!On(kComp)) [[unlikely]] return No(0);
  const uint32_t self = ctx.r3.u32, mixer = ctx.r4.u32, count = ctx.r5.u32, side = ctx.r6.u32, sp = ctx.r1.u32;
  Channels c;
  if (!Good(self, 96) || sp < 0x10000u || (sp & 15u)) [[unlikely]] return No(1);
  uint8_t* const st = ::banjo::hot::Raw(base, self);
  if (st[92] == 0) [[unlikely]] return No(2);
  if (!Find(base, mixer, count, c)) [[unlikely]] return No(3);
  const uint32_t out_bytes = c.out_step * (count - 1) + kBytes;
  if (Meet(self, 96, c.out, out_bytes)) [[unlikely]] return No(4);
  Side d{};
  Channels heard = c;
  if (side) {
    if (!FindSide(base, side, count, d)) [[unlikely]] return No(5);
    const uint32_t all = d.bytes / 256u * 257u + 64u;
    if (Meet(d.data, all, c.out, out_bytes) || Meet(d.data, all, c.in, c.in_step * (count - 1) + kBytes) || Meet(d.data, all, self, 96) ||
        Meet(d.data, all, mixer + kIn, 8) || Meet(side, 24, c.out, out_bytes) || Meet(side, 24, self, 96)) [[unlikely]]
      return No(6);
    heard.in = d.data, heard.in_step = kBytes;
  }
  const CompState k{F32(st), F32(st + 68), F32(st + 72), ctx.r8.s32 != 0};
  const uint8_t* const in = ::banjo::hot::Raw(base, c.in);
  uint8_t* const out = ::banjo::hot::Raw(base, c.out);
  ::banjo::hot::Card(base, self, 96);
  alignas(16) float gain[kBlock];
  const auto holding = [&](bool on) {
    ctx.r1.u64 = sp - 1568u;
    ctx.r3.u64 = d.lock;
    hold(on);
    ctx.r1.u64 = sp;
    ::banjo::hot::Card(base, d.head + 5, 1);
    ::banjo::hot::Raw(base, d.head + 5)[0] = on;
  };
  if (side) holding(true);
  const uint8_t* const from = ::banjo::hot::Raw(base, heard.in);
  if (count <= 4) Gains<1>(ctx, from, heard, st + 4, k, gain);
  else Gains<2>(ctx, from, heard, st + 4, k, gain);
  if (side) {
    uint8_t* const block = ::banjo::hot::Raw(base, d.data);
    ::banjo::hot::Card(base, d.data, d.bytes + 4);
    std::memset(block, 0, d.bytes);
    PutU32(block + d.bytes, U32(block + d.bytes) & 0x80000000u);
    holding(false);
  }
  // The two time constants, once (the original takes both powers for every channel and uses the last ones).
  const auto decay = [&](uint32_t at) {
    ctx.fpscr.disableFlushMode();
    ctx.f1.u64 = 0x4005BF0A80000000ull;
    ctx.f2.f64 = double(-2.2f / float(int32_t(U32(st + at))));
    pow();
    ctx.fpscr.disableFlushMode();
    return float(ctx.f1.f64);
  };
  ctx.r1.u64 = sp - 1472u;
  const float fall_b = 1.0f - decay(76), rise_b = 1.0f - decay(80);
  ctx.r1.u64 = sp;
  uint8_t* const kept = st + 4 * (count - 1 + 9);
  PutF32(kept, Smooth(gain, F32(kept), fall_b - 1.0f, fall_b, rise_b - 1.0f, rise_b));
  ctx.fpscr.enableFlushMode();
  for (uint32_t ch = count; ch-- > 0;) {
    const uint8_t* const x = in + c.in_step * ch;
    uint8_t* const y = out + c.out_step * ch;
    ::banjo::hot::Card(base, c.out + c.out_step * ch, kBytes);
    for (uint32_t i = 0; i < kBlock; i += 8) {
      const V a = simde_mm_mul_ps(LoadR(x + 4 * i), simde_mm_load_ps(gain + i));
      const V b = simde_mm_mul_ps(LoadR(x + 4 * i + 16), simde_mm_load_ps(gain + i + 4));
      StoreR(y + 4 * i, a);
      StoreR(y + 4 * i + 16, b);
    }
  }
  Swap(base, mixer);
  return true;
}
template <class P, class H>
[[gnu::always_inline]] inline bool Compressor(PPCContext& __restrict ctx, uint8_t* base, P&& pow, H&& hold) {
  return Tally(kTComp, CompressorRun(ctx, base, pow, hold));
}

// ---- the biquads ---------------------------------------------------------------------------------------------------------------
// y[n] = b0 x[n] + b1 x[n-1] + b2 x[n-2] + tiny - a1 y[n-1] - a2 y[n-2], in groups of eight samples with the products added in the
// original's order (it differs in the first two of a group). The signs are kept so no value of the feedback waits for an fneg:
// w = -y, w[n] = (-(input's part) - a1 w[n-1]) - a2 w[n-2], the same roundings. Coefficients: a1, a2, b0, b1, b2. State: x[-1],
// x[-2], y[-1], y[-2].

struct Coef {
  V na1, na2, nb0, nb1, nb2, ntiny;
  explicit Coef(const uint8_t* p)
      : na1(Splat(-F32(p))), na2(Splat(-F32(p + 4))), nb0(Splat(-F32(p + 8))), nb1(Splat(-F32(p + 12))), nb2(Splat(-F32(p + 16))),
        ntiny(Splat(-kTiny)) {}
};

template <uint32_t G>
[[gnu::always_inline]] inline void BiquadLanes(const uint8_t* in, uint8_t* out, const Channels& c, uint8_t* state, const Coef& k) {
  const uint8_t* p[4 * G];
  uint8_t* o[4 * G];
  alignas(16) uint8_t waste[kBytes];  // where an unused lane's output goes
  V h[G][4];
  for (uint32_t ch = 0; ch < 4 * G; ++ch) {
    const uint32_t from = ch < c.count ? ch : 0;
    p[ch] = in + c.in_step * from;
    o[ch] = ch < c.count ? out + c.out_step * ch : waste;
  }
  for (uint32_t g = 0; g < G; ++g) {
    for (uint32_t q = 0; q < 4; ++q) h[g][q] = LoadR(state + 16 * (4 * g + q < c.count ? 4 * g + q : 0));
    Transpose(h[g][0], h[g][1], h[g][2], h[g][3]);
  }
  V x1[G], x2[G], w1[G], w2[G];
  for (uint32_t g = 0; g < G; ++g) x1[g] = h[g][0], x2[g] = h[g][1], w1[g] = Neg(h[g][2]), w2[g] = Neg(h[g][3]);
  for (uint32_t i = 0; i < kBytes; i += 32) {
    V x[8][G];
#pragma GCC unroll 2
    for (uint32_t g = 0; g < G; ++g)
#pragma GCC unroll 2
      for (uint32_t t = 0; t < 8; t += 4) {
        V a = LoadR(p[4 * g] + i + 4 * t), b = LoadR(p[4 * g + 1] + i + 4 * t), d = LoadR(p[4 * g + 2] + i + 4 * t),
          e = LoadR(p[4 * g + 3] + i + 4 * t);
        Transpose(a, b, d, e);
        x[t][g] = a, x[t + 1][g] = b, x[t + 2][g] = d, x[t + 3][g] = e;
      }
#pragma GCC unroll 8
    for (uint32_t t = 0; t < 8; ++t)
#pragma GCC unroll 2
      for (uint32_t g = 0; g < G; ++g) {
        const V x0 = x[t][g];
        V f;
        if (t == 0) f = Fma(x1[g], k.nb1, Fma(x2[g], k.nb2, simde_mm_mul_ps(x0, k.nb0)));
        else if (t == 1) f = Fma(x2[g], k.nb2, Fma(x1[g], k.nb1, simde_mm_mul_ps(x0, k.nb0)));
        else f = Fma(x0, k.nb0, Fma(x2[g], k.nb2, simde_mm_mul_ps(x1[g], k.nb1)));
        f = simde_mm_add_ps(f, k.ntiny);
        const V w = Fma(w2[g], k.na2, Fma(w1[g], k.na1, f));
        w2[g] = w1[g], w1[g] = w, x2[g] = x1[g], x1[g] = x0;
        x[t][g] = Neg(w);
      }
#pragma GCC unroll 2
    for (uint32_t g = 0; g < G; ++g)
#pragma GCC unroll 2
      for (uint32_t t = 0; t < 8; t += 4) {
        V a = x[t][g], b = x[t + 1][g], d = x[t + 2][g], e = x[t + 3][g];
        Transpose(a, b, d, e);
        StoreR(o[4 * g] + i + 4 * t, a), StoreR(o[4 * g + 1] + i + 4 * t, b), StoreR(o[4 * g + 2] + i + 4 * t, d),
            StoreR(o[4 * g + 3] + i + 4 * t, e);
      }
  }
  for (uint32_t g = 0; g < G; ++g) {
    V s[4] = {x1[g], x2[g], Neg(w1[g]), Neg(w2[g])};
    Transpose(s[0], s[1], s[2], s[3]);
    for (uint32_t q = 0; q < 4 && 4 * g + q < c.count; ++q) StoreR(state + 16 * (4 * g + q), s[q]);
  }
}

// Every channel of one of the filters: its state from self + state, its coefficients at self + coef. make(): called once the call
// is sure to be done here, before the coefficients are read (it may run the game's code: r3, r4 and the volatile registers go).
template <class M>
[[gnu::always_inline]] inline bool BiquadAll(PPCContext& __restrict ctx, uint8_t* base, uint32_t self, uint32_t size, uint32_t state,
                                             uint32_t coef, M&& make) {
  Channels c;
  uint8_t* const st = ::banjo::hot::Raw(base, self);
  const uint32_t mixer = ctx.r4.u32;
  if (!Find(base, mixer, st[46], c) || Meet(self, size, c.out, c.out_step * (c.count - 1) + kBytes) ||
      state + 16 * c.count > coef) [[unlikely]]
    return false;
  make();
  ctx.fpscr.disableFlushMode();
  const Coef k(st + coef);
  ::banjo::hot::Card(base, self + state, 16 * c.count);
  for (uint32_t ch = 0; ch < c.count; ++ch) ::banjo::hot::Card(base, c.out + c.out_step * ch, kBytes);
  const uint8_t* const in = ::banjo::hot::Raw(base, c.in);
  uint8_t* const out = ::banjo::hot::Raw(base, c.out);
  if (c.count <= 4) BiquadLanes<1>(in, out, c, st + state, k);
  else BiquadLanes<2>(in, out, c, st + state, k);
  Swap(base, mixer);
  ctx.r3.s64 = 1;
  return true;
}
// The game's maker of a filter's coefficients in its caller's frame: r3 = where they go, f1 and on = what they are made of.
template <class M>
[[gnu::always_inline]] inline void Make(PPCContext& __restrict ctx, uint32_t at, float f1, M&& maker) {
  const uint64_t sp = ctx.r1.u64;
  ctx.r1.u64 = ctx.r1.u32 - 144u;
  ctx.r3.u64 = at;
  ctx.f1.f64 = f1;
  maker();
  ctx.r1.u64 = sp;
}

constexpr float kPerRate = 0x1.921fb60000000p+2f;             // 82 01 D9 B4
constexpr float kLow = 0x1.9bc65e0000000p-9f, kHigh = 0x1.91b8c40000000p+1f;  // 82 1E BB 88, 82 1E BB AC
constexpr float kThin = 0x1.99999a0000000p-3f, kWide = 20.0f;                 // 82 00 6F D8, 82 01 DA 04

// sub_83912230 (r3 = the filter, r4 = the mixer): only with the cutoff in range (else nothing is filtered). maker(): sub_8390BC88.
template <class M>
[[gnu::always_inline]] inline bool Filter1Run(PPCContext& __restrict ctx, uint8_t* base, M&& maker) {
  if (!On(kBiquad)) [[unlikely]] return false;
  const uint32_t self = ctx.r3.u32;
  if (!Good(self, 212)) [[unlikely]] return false;
  uint8_t* const st = ::banjo::hot::Raw(base, self);
  ctx.fpscr.disableFlushMode();
  float f = F32(st + 52) / F32(st + 208) * kPerRate;
  if (!(f < kHigh)) return Idle(kTFilter1);
  if (f < kLow) f = kLow;
  return BiquadAll(ctx, base, self, 212, 56, 184, [&] {
    if (f == F32(st + 204)) [[likely]] return;
    Make(ctx, self + 184, f, maker);
    ::banjo::hot::Card(base, self + 204, 4);
    PutF32(st + 204, f);
  });
}
template <class M>
[[gnu::always_inline]] inline bool Filter1(PPCContext& __restrict ctx, uint8_t* base, M&& maker) {
  return Tally(kTFilter1, Filter1Run(ctx, base, maker));
}
// Three more filters, one loop over the channels for all: which = 0 sub_83911CE8, a high pass; 1 sub_83911E48 and 2 sub_83912388, with
// a second setting, +60 (1: off), and at +192 whether they filtered at the last call. Off (left to the generated code) where the
// cutoff would take nothing: from kHigh up in 1, from kLow down in 0 and 2. maker(): sub_8390B9A0, sub_8390BA58, sub_8390BB70.
template <class M>
[[gnu::always_inline]] inline bool OtherFilterRun(PPCContext& __restrict ctx, uint8_t* base, uint32_t which, M&& maker) {
  if (!On(kBiquad)) [[unlikely]] return false;
  const bool two = which != 0, up = which != 1;
  const uint32_t self = ctx.r3.u32, size = two ? 228 : 212, coef = two ? 196 : 184, last = two ? 216 : 204;
  if (!Good(self, size)) [[unlikely]] return false;
  uint8_t* const st = ::banjo::hot::Raw(base, self);
  ctx.fpscr.disableFlushMode();
  float f = F32(st + 52) / F32(st + (two ? 224 : 208)) * kPerRate;
  const float depth = two ? F32(st + 60) : 0.0f;
  if (!(up ? f > kLow : f < kHigh) || depth == 1.0f) return Idle(kTOther);
  if (up ? f > kHigh : f < kLow) f = up ? kHigh : kLow;
  return BiquadAll(ctx, base, self, size, two ? 64 : 56, coef, [&] {
    if (two && U32(st + 192) == 0) [[unlikely]] {
      ::banjo::hot::Card(base, self + 192, 4);
      PutU32(st + 192, 1);
    }
    if (f == F32(st + last) && (!two || depth == F32(st + 220))) [[likely]] return;
    if (two) ctx.f2.f64 = depth;
    Make(ctx, self + coef, f, maker);
    ::banjo::hot::Card(base, self + last, two ? 8 : 4);
    PutF32(st + last, f);
    if (two) PutF32(st + 220, F32(st + 60));
  });
}
template <class M>
[[gnu::always_inline]] inline bool OtherFilter(PPCContext& __restrict ctx, uint8_t* base, uint32_t which, M&& maker) {
  return Tally(kTOther, OtherFilterRun(ctx, base, which, maker));
}
// sub_83925248: only when it filters (its depth is not 1). maker(): sub_83914208 (r3 = the filter, f1 the cutoff, f2 the depth, f3 the
// width).
template <class M>
[[gnu::always_inline]] inline bool Filter2Run(PPCContext& __restrict ctx, uint8_t* base, M&& maker) {
  if (!On(kBiquad)) [[unlikely]] return false;
  const uint32_t self = ctx.r3.u32;
  if (!Good(self, 240)) [[unlikely]] return false;
  uint8_t* const st = ::banjo::hot::Raw(base, self);
  ctx.fpscr.disableFlushMode();
  float f = F32(st + 52) / F32(st + 236) * kPerRate;
  if (f < kLow) f = kLow;
  if (f > kHigh) f = kHigh;
  const float depth = F32(st + 60);
  if (depth == 1.0f) return Idle(kTFilter2);
  return BiquadAll(ctx, base, self, 240, 72, 204, [&] {
    if (U32(st + 200) == 0) [[unlikely]] {
      ::banjo::hot::Card(base, self + 200, 4);
      PutU32(st + 200, 1);
    }
    const float width = F32(st + 68);
    if (f == F32(st + 224) && depth == F32(st + 228) && width == F32(st + 232)) [[likely]] return;
    ctx.f2.f64 = depth;
    ctx.f3.f64 = width < kThin ? kThin : width > kWide ? kWide : width;
    Make(ctx, self, f, maker);
    ctx.fpscr.disableFlushMode();
    ::banjo::hot::Card(base, self + 224, 12);
    PutF32(st + 224, f);
    PutF32(st + 228, F32(st + 60));
    PutF32(st + 232, F32(st + 68));
  });
}
template <class M>
[[gnu::always_inline]] inline bool Filter2(PPCContext& __restrict ctx, uint8_t* base, M&& maker) {
  return Tally(kTFilter2, Filter2Run(ctx, base, maker));
}

// sub_8390B710 (r3 = state, r4 = out, r5 = in, r6 = coefficients, r7 = samples): one channel.
[[gnu::always_inline]] inline bool FilterRun(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kBiquad)) [[unlikely]] return false;
  const uint32_t state = ctx.r3.u32, out = ctx.r4.u32, in = ctx.r5.u32, coef = ctx.r6.u32, count = ctx.r7.u32, bytes = count * 4;
  if (count == 0 || (count & 7u) || count > 4096u || !Good(state, 16) || !Good(coef, 20) || !Good(in, bytes) || !Good(out, bytes) ||
      (in != out && Meet(in, bytes, out, bytes)) || Meet(state, 16, out, bytes) || Meet(coef, 20, out, bytes)) [[unlikely]]
    return false;
  uint8_t* const st = ::banjo::hot::Raw(base, state);
  const uint8_t* const cf = ::banjo::hot::Raw(base, coef);
  const uint8_t* const p = ::banjo::hot::Raw(base, in);
  uint8_t* const o = ::banjo::hot::Raw(base, out);
  ::banjo::hot::Card(base, state, 16);
  ::banjo::hot::Card(base, out, bytes);
  ctx.fpscr.disableFlushMode();
  const Coef k(cf);
  const float na1 = -F32(cf), na2 = -F32(cf + 4), nb0 = -F32(cf + 8), nb1 = -F32(cf + 12), nb2 = -F32(cf + 16);
  float x1 = F32(st), x2 = F32(st + 4), w1 = -F32(st + 8), w2 = -F32(st + 12);
  for (uint32_t i = 0; i < bytes; i += 32) {
    const V a = LoadR(p + i), b = LoadR(p + i + 16);
    // one and two samples back; lanes 0 and 1 of the first vector are replaced below
    const V a1 = simde_mm_castsi128_ps(simde_mm_slli_si128(Bits(a), 4)), a2 = simde_mm_castsi128_ps(simde_mm_slli_si128(Bits(a), 8));
    const V b1 = Floats(simde_mm_alignr_epi8(Bits(b), Bits(a), 12)), b2 = Floats(simde_mm_alignr_epi8(Bits(b), Bits(a), 8));
    const V fa = simde_mm_add_ps(Fma(a, k.nb0, Fma(a2, k.nb2, simde_mm_mul_ps(a1, k.nb1))), k.ntiny);
    const V fb = simde_mm_add_ps(Fma(b, k.nb0, Fma(b2, k.nb2, simde_mm_mul_ps(b1, k.nb1))), k.ntiny);
    alignas(16) float f[8], x[8], y[8];
    simde_mm_store_ps(f, fa), simde_mm_store_ps(f + 4, fb);
    simde_mm_store_ps(x, a), simde_mm_store_ps(x + 4, b);
    f[0] = __builtin_fmaf(x1, nb1, __builtin_fmaf(x2, nb2, x[0] * nb0)) + -kTiny;
    f[1] = __builtin_fmaf(x1, nb2, __builtin_fmaf(x[0], nb1, x[1] * nb0)) + -kTiny;
#pragma GCC unroll 8
    for (uint32_t t = 0; t < 8; ++t) {
      const float w = __builtin_fmaf(w2, na2, __builtin_fmaf(w1, na1, f[t]));
      w2 = w1, w1 = w, y[t] = w;
    }
    x1 = x[7], x2 = x[6];
    StoreR(o + i, Neg(simde_mm_load_ps(y)));
    StoreR(o + i + 16, Neg(simde_mm_load_ps(y + 4)));
  }
  PutF32(st, x1), PutF32(st + 4, x2), PutF32(st + 8, -w1), PutF32(st + 12, -w2);
  return true;
}
[[gnu::always_inline]] inline bool Filter(PPCContext& __restrict ctx, uint8_t* base) {
  return Tally(kTFilter, FilterRun(ctx, base));
}

// ---- the resampler's interpolation ---------------------------------------------------------------------------------------------
// sub_8390C190: count samples from `in` at the position [at] + [frac] / 65536 (frac: the high half of its word), step / 65536 apart.
[[gnu::always_inline]] inline bool InterpolateRun(PPCContext& __restrict ctx, uint8_t* base, uint32_t count, uint32_t in, uint32_t out,
                                               uint32_t at, uint32_t frac, uint32_t step) {
  if (!On(kInterp)) [[unlikely]] return false;
  if (count == 0 || count > 2048u || step > 0x80000u || !Good(at, 4) || !Good(frac, 4)) [[unlikely]] return false;
  uint8_t *const pa = ::banjo::hot::Raw(base, at), *const pf = ::banjo::hot::Raw(base, frac);
  uint32_t index = U32(pa), acc = U16(pf);
  if (index > 0x100000u) [[unlikely]] return false;
  const uint32_t first = in + 4 * index, span = 4 * (((acc + (count - 1) * step) >> 16) + 2), bytes = 4 * count;
  if (!Good(first, span) || !Good(out, bytes) || Meet(first, span, out, bytes) || Meet(at, 4, out, bytes) || Meet(frac, 4, out, bytes))
    [[unlikely]] return false;
  const uint8_t* const p = ::banjo::hot::Raw(base, first);
  uint8_t* o = ::banjo::hot::Raw(base, out);
  ::banjo::hot::Card(base, out, bytes);
  ctx.fpscr.disableFlushMode();
  const V scale = SplatU(0x377FFC9Cu);
  const I low = simde_mm_set1_epi32(0xFFFF), four = simde_mm_set1_epi32(int32_t(4 * step));
  I pos = simde_mm_set_epi32(int32_t(acc + 3 * step), int32_t(acc + 2 * step), int32_t(acc + step), int32_t(acc));
  for (const uint8_t* const end = o + (bytes & ~15u); o != end; o += 16) {
    const auto pair = [&](uint32_t a) { return p + 4 * uint64_t(a >> 16); };
    const I ab = simde_mm_unpacklo_epi64(simde_mm_loadl_epi64((const I*)pair(acc)), simde_mm_loadl_epi64((const I*)pair(acc + step)));
    const I cd = simde_mm_unpacklo_epi64(simde_mm_loadl_epi64((const I*)pair(acc + 2 * step)),
                                         simde_mm_loadl_epi64((const I*)pair(acc + 3 * step)));
    const V u = LoadR((const uint8_t*)&ab), v = LoadR((const uint8_t*)&cd);
#if defined(__aarch64__)  // (simde's shuffle_ps becomes eight single-lane moves)
    const float32x4_t un = simde__m128_to_neon_f32(u), vn = simde__m128_to_neon_f32(v);
    const V x0 = simde__m128_from_neon_f32(vuzp1q_f32(un, vn)), x1 = simde__m128_from_neon_f32(vuzp2q_f32(un, vn));
#else
    const V x0 = simde_mm_shuffle_ps(u, v, SIMDE_MM_SHUFFLE(2, 0, 2, 0)), x1 = simde_mm_shuffle_ps(u, v, SIMDE_MM_SHUFFLE(3, 1, 3, 1));
#endif
    const V f = simde_mm_mul_ps(simde_mm_cvtepi32_ps(simde_mm_and_si128(pos, low)), scale);
    StoreR(o, Fma(simde_mm_sub_ps(x1, x0), f, x0));
    pos = simde_mm_add_epi32(pos, four);
    acc += 4 * step;
  }
  for (uint32_t k = count & 3u; k; --k, o += 4, acc += step) {
    const uint8_t* const x = p + 4 * uint64_t(acc >> 16);
    const float x0 = F32(x), x1 = F32(x + 4);
    PutF32(o, __builtin_fmaf(x1 - x0, float(int32_t(acc & 0xFFFFu)) * 0x1.fff938p-17f, x0));
  }
  ::banjo::hot::Card(base, at, 4);
  ::banjo::hot::Card(base, frac, 4);
  PutU32(pf, acc << 16);
  PutU32(pa, index + (acc >> 16));
  return true;
}
[[gnu::always_inline]] inline bool Interpolate(PPCContext& __restrict ctx, uint8_t* base, uint32_t count, uint32_t in, uint32_t out,
                                               uint32_t at, uint32_t frac, uint32_t step) {
  return Tally(kTInterp, InterpolateRun(ctx, base, count, in, out, at, frac, step));
}

}  // namespace wc14::audio
