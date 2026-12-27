// wc14-nx (2026-12-24, for run 59; the samples of console run 57 and the counts of run 50, docs/wc14-notes.md): the game's audio
// thread again, what moves the samples between its voices. A third of a core in the match, and two thirds of that waiting for
// memory: a trip is some 250 cycles at the stock clocks, and the voices' buses have left the caches each time they are used.
// Hand-written natives of the busiest of them, the same bytes as the generated code in every sample and in the state they keep
// (tools/tests/mixer_natives_test.py):
//
//   sub_83927698  a send: a voice's channels into a bus, 5,900 a second of 5 channels, 4.3 points of a core. All of the bus's
//                 lines are asked for before its lock is taken, then a whole channel ahead.
//   sub_83928410  a bus read: 10,000 a second, 2.9 points, and 7 of 10 find nothing in it. The empty ones are answered from
//                 the bus's count alone; the others copy and clear in one pass (the original cleared lines with dcbz and
//                 stood waiting for each).
//   sub_83903B08  a gain, with a ramp over its first 64 samples: 9,800 channels a second, 1.2 points.
//   sub_83911270  an envelope: the block times the gains it has just made; the gains are turned round once, not a channel each.
//   sub_83916C60  a level meter: four equal sums and four equal maxima of the same values are one of each.
//   the resampler's copy of a block (sub_8246BA20 inside sub_83925800): plain stores.
//
// Each declines (and the generated code runs) for any call out of those shapes, before it writes anything. Not reproduced: the
// volatile registers and the dead stack below the caller's frame. tools/audio_natives.py puts the calls in place.
// Keys: wc14_hand_audio_bus, wc14_hand_audio_gain (wc14_audio_natives.cpp).
#pragma once
#include "cpu/hot/wc14_audio_natives.h"

namespace wc14::audio {

using ::banjo::hand::audio_mix::Block;

// A voice's bus, as its two users keep it: 1024 bytes a channel, then a word (how many sends are in it; the top bit: the tail of
// a click to fade out), a value a channel, and on the next 16 bytes its lock. +4 the channels, +5 held, +6 used.
struct Bus {
  uint32_t data, channels, end, lock, bytes;  // end: where the word is; bytes: all of it with the lock
};
[[gnu::always_inline]] inline bool FindBus(const uint8_t* p, Bus& b) {
  b.data = U32(p), b.channels = p[4];
  if (b.channels - 1u >= kMaxChannels) return false;
  b.end = b.data + b.channels * kBytes, b.lock = b.data + ((b.channels * 1028u + 19u) & ~15u), b.bytes = b.lock - b.data + 32u;
  return (b.data & 15u) == 0 && Good(b.data, b.bytes);
}

// ---- a send --------------------------------------------------------------------------------------------------------------------

// The game's table of which channels go where: for (from, to) channels a first and a last entry, and the entries, a byte each:
// the target (bits 0-2), the source (3-5) and which of four gains (6-7).
constexpr uint32_t kMixRange = 0x821E9230u, kMixPairs = 0x821E92B0u, kMixGains = 0x821E9164u;

// r3 = the send, r4 = the mixer, r5 = "from the start". hold(true / false): the critical section at ctx.r3, in and out.
// +45 its channels, +52 the gain asked for, +64 the voice it goes to, +72 its bus, +92 the last sample of each channel, +124 the
// gain it had, +128 "starts", +129 whether the voice was held. Left to the generated code: any change of the gain (a ramp: one
// call in two thousand) and a voice held or let go.
template <class H>
[[gnu::always_inline]] inline bool SendRun(PPCContext& __restrict ctx, uint8_t* base, H&& hold) {
  if (!On(kBus)) [[unlikely]] return false;
  const uint32_t self = ctx.r3.u32, mixer = ctx.r4.u32, sp = ctx.r1.u32;
  if (!Good(self, 130)) [[unlikely]] return false;
  uint8_t* const me = ::banjo::hot::Raw(base, self);
  if (U32(me + 64) == 0) {  // it goes nowhere
    ::banjo::hot::Card(base, self + 124, 5);
    if (ctx.r5.u8 | me[128]) PutU32(me + 124, ::rex::ppc::QuietSingleBits(U32(me + 52)));
    me[128] = 1;
    ctx.r3.s64 = 1;
    return true;
  }
  Bus bus;
  if (!FindBus(me + 72, bus)) [[unlikely]] return false;
  uint8_t* const to = ::banjo::hot::Raw(base, bus.data);
  // the first channel's lines and the word with the lock, now: the lock and the lists stand between here and their use
#pragma GCC unroll 16
  for (uint32_t i = 0; i < kBytes; i += 64) __builtin_prefetch(to + i, 0, 2);
  __builtin_prefetch(to + bus.channels * kBytes, 1);
  const uint32_t voice = U32(me + 16), n = me[45];
  if (n - 1u >= kMaxChannels || !Good(mixer, kOut + 4) || !Good(voice, 100) || sp < 0x10000u || me[77]) [[unlikely]] return false;
  const uint8_t* const v = ::banjo::hot::Raw(base, voice);
  ctx.fpscr.disableFlushMode();
  const float asked = F32(me + 52), had = F32(me + 124);
  if ((ctx.r5.u8 | me[128] | v[96] | me[129]) != 0 || v[92] == 1 || v[92] == 3 || !(asked == had)) [[unlikely]] return false;
  const uint32_t set = U32(::banjo::hot::Raw(base, mixer + kIn));
  if (!Good(set, 16)) [[unlikely]] return false;
  const uint8_t* const ps = ::banjo::hot::Raw(base, set);
  const uint32_t data = U32(ps + 4), step = U16(ps + 14) * 4u, all = step * (n - 1u) + kBytes;
  const uint8_t* const range = ::banjo::hot::Raw(base, kMixRange) + 2u * (n * 8u + bus.channels - 9u);
  const uint32_t first = range[0], pairs = range[1] + 1u - first;
  if (((data | step | bus.data) & 127u) || !Good(data, all) || pairs - 1u >= 8u || Meet(self, 130, bus.data, bus.bytes) ||
      Meet(self, 130, data, all) || Meet(data, all, bus.data, bus.bytes)) [[unlikely]]
    return false;
  const uint8_t* const from = ::banjo::hot::Raw(base, data);
  const uint8_t *const pair = ::banjo::hot::Raw(base, kMixPairs) + first, *const gains = ::banjo::hot::Raw(base, kMixGains);
  struct {
    uint32_t to, from;
    float gain;
  } m[9];
  for (uint32_t k = 0; k < pairs; ++k) {
    const uint32_t e = pair[k], d = e & 7u, s = e >> 3 & 7u;
    if (d >= bus.channels || s >= n) [[unlikely]] return false;
    m[k] = {d * kBytes, s * step, F32(gains + 4u * (e >> 6)) * had};
  }
  m[pairs] = m[pairs - 1];
  const auto holding = [&](bool on) {
    ctx.r1.u64 = sp - 304u;
    ctx.r3.u64 = bus.lock;
    hold(on);
    ctx.r1.u64 = sp;
    me[77] = on;
  };
  ::banjo::hot::Card(base, self + 72, 60);
  holding(true);
  uint8_t* const word = to + bus.channels * kBytes;
  ::banjo::hot::Card(base, bus.data, bus.channels * kBytes + 4u);
  PutU32(word, U32(word) + 1u);
  me[78] = 1;
  ctx.fpscr.enableFlushMode();
  for (uint32_t k = 0; k < pairs; ++k) {
    uint8_t* const d = to + m[k].to;
    const uint8_t *const s = from + m[k].from, *const next = to + m[k + 1].to;
    const V g = Splat(m[k].gain);
#pragma GCC unroll 1
    for (uint32_t i = 0; i < kBytes; i += 128) {
      __builtin_prefetch(next + i, 0, 2);
      __builtin_prefetch(next + i + 64, 0, 2);
      Block(d + i, s + i, [&](uint32_t) { return g; });
    }
  }
  ctx.fpscr.disableFlushMode();
  for (uint32_t c = 0; c < n; ++c) PutF32(me + 92 + 4u * c, F32(from + step * c + kBytes - 4u) * had);
  holding(false);
  PutF32(me + 124, asked);
  ctx.r3.s64 = 1;
  return true;
}
template <class H>
[[gnu::always_inline]] inline bool Send(PPCContext& __restrict ctx, uint8_t* base, H&& hold) {
  return Tally(kTSend, SendRun(ctx, base, hold));
}

// ---- a bus read ----------------------------------------------------------------------------------------------------------------

// r3 = the module, r4 = the mixer. +16 its voice (+97: play silence too; +98: whether there was something), +46 the block's
// channels, +64 its bus. An empty bus: "nothing" (0), the lock not taken: as if it had been read a moment earlier. Left to the
// generated code: silence asked for, a click's tail.
template <class H>
[[gnu::always_inline]] inline bool ReadRun(PPCContext& __restrict ctx, uint8_t* base, H&& hold) {
  if (!On(kBus)) [[unlikely]] return false;
  const uint32_t self = ctx.r3.u32, mixer = ctx.r4.u32, sp = ctx.r1.u32;
  if (!Good(self, 72)) [[unlikely]] return false;
  uint8_t* const me = ::banjo::hot::Raw(base, self);
  const uint32_t voice = U32(me + 16);
  Bus bus;
  if (!FindBus(me + 64, bus) || me[69] || !Good(voice, 99)) [[unlikely]] return false;
  uint8_t *const v = ::banjo::hot::Raw(base, voice), *const from = ::banjo::hot::Raw(base, bus.data);
  const uint32_t bytes = bus.channels * kBytes;
  const int32_t sends = int32_t(U32(from + bytes));
  if (sends <= 0) {
    if (sends || v[97] == 1) [[unlikely]] return false;
    ::banjo::hot::Card(base, voice + 98, 1);
    v[98] = 0;
    ctx.r3.s64 = 0;
    return true;
  }
  if (me[46] != bus.channels || !Good(mixer, kOut + 4) || sp < 0x10000u) [[unlikely]] return false;
  const uint32_t set = U32(::banjo::hot::Raw(base, mixer + kOut));
  if (!Good(set, 16)) [[unlikely]] return false;
  const uint32_t dest = U32(::banjo::hot::Raw(base, set) + 4);
  if ((dest & 15u) || !Good(dest, bytes) || Meet(dest, bytes, bus.data, bus.bytes) || Meet(dest, bytes, self, 72) ||
      Meet(dest, bytes, voice, 99) || Meet(dest, bytes, mixer + kIn, 8) || Meet(dest, bytes, set, 16) ||
      Meet(bus.data, bus.bytes, self, 72) || Meet(bus.data, bus.bytes, voice, 99) || Meet(bus.data, bus.bytes, mixer + kIn, 8)) [[unlikely]]
    return false;
#pragma GCC unroll 16
  for (uint32_t i = 0; i < kBytes; i += 64) __builtin_prefetch(from + i, 0, 2);
  const auto holding = [&](bool on) {
    ctx.r1.u64 = sp - 224u;
    ctx.r3.u64 = bus.lock;
    hold(on);
    ctx.r1.u64 = sp;
    me[69] = on;
  };
  ::banjo::hot::Card(base, self + 69, 1);
  holding(true);
  if (int32_t(U32(from + bytes)) <= 0) [[unlikely]] {  // another thread's work in that moment
    holding(false);
    ctx.r3.u64 = self, ctx.r4.u64 = mixer;
    return false;
  }
  ::banjo::hot::Card(base, voice + 98, 1);
  v[98] = 1;
  Swap(base, mixer);
  ::banjo::hot::Card(base, dest, bytes);
  ::banjo::hot::Card(base, bus.data, bytes + 4u);
  uint8_t* const to = ::banjo::hot::Raw(base, dest);
  const I zero = simde_mm_setzero_si128();
#pragma GCC unroll 1
  for (uint32_t i = 0; i < bytes; i += 128) {
    const uint32_t later = i + 1024u < bytes ? i + 1024u : bytes;
    __builtin_prefetch(from + later, 0, 2);
    __builtin_prefetch(from + later + 64, 0, 2);
    __builtin_prefetch(from + i + 256, 1);
    __builtin_prefetch(from + i + 320, 1);
    __builtin_prefetch(to + i + 256, 1);
    __builtin_prefetch(to + i + 320, 1);
    I x[8];
#pragma GCC unroll 8
    for (uint32_t k = 0; k < 8; ++k) x[k] = simde_mm_loadu_si128((const I*)(from + i + 16 * k));
#pragma GCC unroll 8
    for (uint32_t k = 0; k < 8; ++k) simde_mm_storeu_si128((I*)(to + i + 16 * k), x[k]);
#pragma GCC unroll 8
    for (uint32_t k = 0; k < 8; ++k) simde_mm_storeu_si128((I*)(from + i + 16 * k), zero);
  }
  PutU32(from + bytes, 0);
  holding(false);
  ctx.r3.s64 = 1;
  return true;
}
template <class H>
[[gnu::always_inline]] inline bool ReadBus(PPCContext& __restrict ctx, uint8_t* base, H&& hold) {
  return Tally(kTRead, ReadRun(ctx, base, hold));
}

// ---- a gain --------------------------------------------------------------------------------------------------------------------

// sub_83903B08 (r3 = to, r4 = from, r7 = samples, f1 = gain, f2 = step): sub_8390C6A8's ramp (audio_mix::Ramp) with nothing added:
// the first 64 samples with the gains f1 + i * f2, the rest with f1 + 64 f2. A block's loads before its stores, as the original.
[[gnu::always_inline]] inline bool ScaleRun(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kGain)) [[unlikely]] return false;
  const uint32_t dst = ctx.r3.u32, src = ctx.r4.u32, count = ctx.r7.u32, bytes = (count << 2) & ~15u;
  if ((dst & 127u) || (src & 15u) || (bytes & 127u) || bytes < 384u || count > 0x10000u || !Good(dst, bytes) || !Good(src, bytes))
    [[unlikely]] return false;
  ctx.fpscr.disableFlushMode();
  const double from = ctx.f1.f64, by = ctx.f2.f64;
  const float by4 = float(by * 4.0), last = float(REX_FMADDS(by, 64.0, from));
  alignas(16) const float g0[4] = {float(from), float(from + by), float(REX_FMADDS(by, 2.0, from)),
                                   float(REX_FMADDS(by, 3.0, from))};
  ctx.fpscr.enableFlushMode();
  ::banjo::hot::Card(base, dst, bytes);
  uint8_t* d = ::banjo::hot::Raw(base, dst);
  const uint8_t* p = ::banjo::hot::Raw(base, src);
  const uint8_t* const end = p + bytes;
  const auto block = [&](auto&& g) __attribute__((always_inline)) {
    __builtin_prefetch(p + 256);
    __builtin_prefetch(p + 320);
    __builtin_prefetch(d + 256, 1);
    __builtin_prefetch(d + 320, 1);
    V x[8];
#pragma GCC unroll 8
    for (uint32_t k = 0; k < 8; ++k) x[k] = simde_mm_mul_ps(g(k), LoadR(p + 16 * k));
#pragma GCC unroll 8
    for (uint32_t k = 0; k < 8; ++k) StoreR(d + 16 * k, x[k]);
    p += 128, d += 128;
  };
  const V step = Splat(by4), whole = Splat(last);
  V g = simde_mm_load_ps(g0);
#pragma GCC unroll 2
  for (uint32_t b = 0; b < 2; ++b) {
    block([&](uint32_t k) { return k ? REX_VMADDFP(Splat(float(k)), step, g) : g; });
    g = REX_VMADDFP(Splat(8.0f), step, g);
  }
#pragma GCC unroll 1
  while (p != end) block([&](uint32_t) { return whole; });
  return true;
}
[[gnu::always_inline]] inline bool Scale(PPCContext& __restrict ctx, uint8_t* base) {
  if (!Tally(kTScale, ScaleRun(ctx, base))) return false;
  ctx.r3.u64 = 16;  // what the original leaves there
  return true;
}

// The envelope's end (inside sub_83911270): every channel of the block (`set`) in place times the 256 gains at `gains`.
[[gnu::always_inline]] inline bool ShapeRun(PPCContext& __restrict ctx, uint8_t* base, uint32_t self, uint32_t set, uint32_t gains, uint32_t n) {
  if (!On(kGain)) [[unlikely]] return false;
  if (n - 1u >= kMaxChannels || !Good(set, 16) || !Good(self, 128)) [[unlikely]] return false;
  const uint8_t* const ps = ::banjo::hot::Raw(base, set);
  const uint32_t data = U32(ps + 4), step = U16(ps + 14) * 4u, all = step * (n - 1u) + kBytes;
  if (((data | step | gains) & 15u) || (n > 1 && step < kBytes) || !Good(data, all) || !Good(gains, kBytes) ||
      Meet(data, all, gains, kBytes) || Meet(data, all, set, 16) || Meet(data, all, self, 128)) [[unlikely]]
    return false;
  V g[kBlock / 4];
  const uint8_t* const pg = ::banjo::hot::Raw(base, gains);
#pragma GCC unroll 4
  for (uint32_t k = 0; k < kBlock / 4; ++k) g[k] = LoadR(pg + 16 * k);
  ctx.fpscr.enableFlushMode();
  for (uint32_t c = 0; c < n; ++c) {
    uint8_t* const p = ::banjo::hot::Raw(base, data + step * c);
    ::banjo::hot::Card(base, data + step * c, kBytes);
#pragma GCC unroll 1
    for (uint32_t i = 0; i < kBlock / 4; i += 8) {
      __builtin_prefetch(p + 16 * i + 256, 1);
      __builtin_prefetch(p + 16 * i + 320, 1);
      V x[8];
#pragma GCC unroll 8
      for (uint32_t k = 0; k < 8; ++k) x[k] = simde_mm_mul_ps(g[i + k], LoadR(p + 16 * (i + k)));
#pragma GCC unroll 8
      for (uint32_t k = 0; k < 8; ++k) StoreR(p + 16 * (i + k), x[k]);
    }
  }
  return true;
}
[[gnu::always_inline]] inline bool Shape(PPCContext& __restrict ctx, uint8_t* base, uint32_t self, uint32_t set, uint32_t gains, uint32_t n) {
  return Tally(kTShape, ShapeRun(ctx, base, self, set, gains, n));
}

// ---- the level meter -----------------------------------------------------------------------------------------------------------

// Four times the sum of squares (as (s + s) + (s + s)) and the largest of the sixteen vectors at every 64th byte, of W channels.
template <uint32_t W>
[[gnu::always_inline]] inline void Levels(const uint8_t* p, uint32_t step, float (*power)[4], float (*peak)[4]) {
  const V positive = SplatU(0x7FFFFFFFu);
  V sum[W], top[W];
  for (uint32_t c = 0; c < W; ++c) sum[c] = top[c] = simde_mm_setzero_ps();
#pragma GCC unroll 1
  for (uint32_t i = 0; i < kBytes; i += 64)
#pragma GCC unroll 4
    for (uint32_t c = 0; c < W; ++c) {
      const V x = simde_mm_and_ps(LoadR(p + step * c + i), positive);
      sum[c] = REX_VMADDFP(x, x, sum[c]);
      top[c] = simde_mm_max_ps(x, top[c]);
    }
#pragma GCC unroll 4
  for (uint32_t c = 0; c < W; ++c) {
    const V two = simde_mm_add_ps(sum[c], sum[c]);
    simde_mm_storeu_ps(power[c], simde_mm_add_ps(two, two));
    simde_mm_storeu_ps(peak[c], top[c]);
  }
}

// sub_83916C60 (r3 = the meter, r4 = the channel set). +46 channels; for each one a ring of its last [+372] powers at self + [+380]
// and of its peaks at self + [+382], [+384] the place in them; +272 the ring's sum, +240 the round's, +304 the peak, +336 the largest.
[[gnu::always_inline]] inline bool MeterRun(PPCContext& __restrict ctx, uint8_t* base) {
  if (!On(kGain)) [[unlikely]] return false;
  const uint32_t self = ctx.r3.u32, set = ctx.r4.u32;
  if (!Good(self, 388) || !Good(set, 16)) [[unlikely]] return false;
  uint8_t* const me = ::banjo::hot::Raw(base, self);
  const uint8_t* const ps = ::banjo::hot::Raw(base, set);
  const uint32_t n = me[46], data = U32(ps + 4), step = U16(ps + 14) * 4u, kept = U32(me + 372), at = U16(me + 384);
  const uint32_t powers = U16(me + 380), peaks = U16(me + 382);
  if (n - 1u >= kMaxChannels || kept - 1u >= 0x1000u || at >= kept || powers < 388u || peaks < 388u) [[unlikely]] return false;
  const uint32_t ring = 4u * kept * n, whole = (powers > peaks ? powers : peaks) + ring, all = step * (n - 1u) + kBytes;
  if (((data | step) & 15u) || !Good(self, whole) || !Good(data, all) || Meet(self, whole, data, all) || Meet(self, whole, set, 16))
    [[unlikely]] return false;
  const uint8_t* const p = ::banjo::hot::Raw(base, data);
  float power[kMaxChannels][4], peak[kMaxChannels][4];
  ctx.fpscr.enableFlushMode();
  uint32_t c = 0;
  for (; c + 4 <= n; c += 4) Levels<4>(p + step * c, step, power + c, peak + c);
  if (n & 2u) Levels<2>(p + step * c, step, power + c, peak + c), c += 2;
  if (n & 1u) Levels<1>(p + step * c, step, power + c, peak + c);
  ctx.fpscr.disableFlushMode();
  ::banjo::hot::Card(base, self + 240, 148);
  ::banjo::hot::Card(base, self + powers, ring);
  ::banjo::hot::Card(base, self + peaks, ring);
  const float blocks = float(int32_t(kept));
#pragma GCC unroll 1
  for (c = 0; c < n; ++c) {
    uint8_t* const q = me + 4u * c;
    const uint32_t slot = 4u * (kept * c + at);
    const float *const a = power[c], *const b = peak[c];
    const float now = (0.0f + a[0] + a[1] + a[2] + a[3]) * 0.00390625f / blocks;
    float top = 0.0f;
#pragma GCC unroll 4
    for (uint32_t k = 0; k < 4; ++k)
      if (top < b[k]) top = b[k];
    float run = (now - F32(me + powers + slot)) + F32(q + 272);
    if (run < 0.0f) run = 0.0f;
    PutF32(q + 272, run);
    PutF32(q + 240, F32(q + 240) + now);
    PutF32(q + 304, top);
    if (top > F32(q + 336)) PutF32(q + 336, top);
    PutF32(me + peaks + slot, top);
    PutF32(me + powers + slot, now);
  }
  if (at == kept - 1u)  // a round is over: its sum replaces the running one
    for (c = 0; c < n; ++c) {
      uint8_t* const q = me + 4u * c;
      PutF32(q + 272, F32(q + 240));
      PutU32(q + 240, 0);
    }
  const uint32_t next = at + 1u == kept ? 0u : at + 1u;
  me[384] = uint8_t(next >> 8), me[385] = uint8_t(next);
  return true;
}
[[gnu::always_inline]] inline bool Meter(PPCContext& __restrict ctx, uint8_t* base) { return Tally(kTMeter, MeterRun(ctx, base)); }

// ---- the resampler's copy ------------------------------------------------------------------------------------------------------

[[gnu::always_inline]] inline bool CopyRun(uint8_t* base, uint32_t dst, uint32_t src, uint32_t n) {
  if (!On(kInterp)) [[unlikely]] return false;
  if (n - 1u >= 0x4000u || !Good(dst, n) || !Good(src, n) || Meet(dst, n, src, n)) [[unlikely]] return false;
  ::banjo::hot::Card(base, dst, n);
  std::memcpy(::banjo::hot::Raw(base, dst), ::banjo::hot::Raw(base, src), n);
  return true;
}
[[gnu::always_inline]] inline bool Copy(uint8_t* base, uint32_t dst, uint32_t src, uint32_t n) {
  return Tally(kTCopy, CopyRun(base, dst, src, n));
}

// ---- ahead of the voices -------------------------------------------------------------------------------------------------------

// The voices' loop (sub_83930310) goes through 65 voices a block, most of them an empty bus: it was all waiting for their lines
// (2.1 of its 2.6 points). `entry`: the list's entry it is at. Asks for the lines of the voice three further on, for the bus's
// word and the class table of the one after the next, for the class of the next. Always 0: the caller adds it to a number, so
// that the call stays where it is; pure and never inlined: it has no arc in the PGO profile. wc14_audio_calls.cpp.
[[gnu::pure, gnu::noipa]] uint32_t VoicesAhead(const uint8_t* base, uint32_t entry) noexcept;

}  // namespace wc14::audio

// Called inside other functions' copies in place of the original's inlined body (tools/match_natives.py, INNER).
REX_EXTERN(sub_83903B08);
REX_EXTERN(sub_83916C60);
REX_EXTERN(sub_8246BA20);
