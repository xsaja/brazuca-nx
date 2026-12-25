// wc14-nx (2026-12-24, for run 59): the audio thread's hand natives (cpu/hot/wc14_audio_natives.h, wc14_mixer_natives.h) that the
// generated files call out of line (tools/audio_natives.py puts the calls in). Game code (REX_GUEST_TU, by the prelude): compiled with the
// options of the hot copies (BANJO_HOT_SOURCES in app/CMakeLists.txt).
#include <atomic>

#include "cpu/banjo_hot_prelude.h"
#include "cpu/wc14_stereo_plan.h"

REX_EXTERN(sub_8390B9A0);
REX_EXTERN(sub_8390BA58);
REX_EXTERN(sub_8390BB70);
REX_EXTERN(__imp__sub_8393AC80);

// At the entry of sub_83911CE8 (which = 0), sub_83911E48 (1) and sub_83912388 (2): true when the call is done.
extern "C" bool Wc14AudioFilterCall(unsigned which, PPCContext& ctx, uint8_t* base) {
  return ::wc14::audio::OtherFilter(ctx, base, which, [&] {
    if (which == 0) sub_8390B9A0(ctx, base);
    else if (which == 1) sub_8390BA58(ctx, base);
    else sub_8390BB70(ctx, base);
  });
}

namespace wc14::audio {

// The list: {voice, size} a voice. A voice: +24 its table of classes (a pointer each 8 bytes; what a class does is at +8 of it), +104
// its modules, which lie behind it; a module that reads a bus: +64 the bus, +68 its channels (Bus, in the header).
uint32_t VoicesAhead(const uint8_t* base, uint32_t entry) noexcept {
#if defined(__SWITCH__) && defined(RENUT_PREFETCH_AHEAD)
  if (!On(kAhead)) [[unlikely]] return 0;
  const auto voice = [&](uint32_t k) __attribute__((always_inline)) -> uint32_t {
    const uint32_t at = entry + 8u * k, v = ((at ^ entry) >> 12) == 0 ? ::rex_pf_peek_(base, at) : 0u;
    return ::rex_pf_object_(v) ? v : 0u;
  };
  const auto ask = [&](uint32_t a) __attribute__((always_inline)) { __builtin_prefetch(::banjo::hot::Raw(const_cast<uint8_t*>(base), a), 0, 2); };
  if (const uint32_t v = voice(3))
#pragma GCC unroll 5
    for (uint32_t i = 0; i <= 256; i += 64) ask(v + i);
  if (const uint32_t v = voice(2)) {
    ask(::rex_pf_peek_(base, v + 24));
    const uint32_t m = ::rex_pf_peek_(base, v + 104);
    if (m - v < 0x1000u && (m & 3u) == 0) {
      const uint32_t bus = ::rex_pf_peek_(base, m + 64), n = ::rex_pf_peek_(base, m + 68) >> 24;
      if (n - 1u < kMaxChannels && ::rex_pf_object_(bus)) ask(bus + n * kBytes);
    }
  }
  if (const uint32_t v = voice(1)) ask(::rex_pf_peek_(base, ::rex_pf_peek_(base, v + 24)));
#else
  (void)base, (void)entry;
#endif
  return 0;
}

}  // namespace wc14::audio

namespace wc14::audio {
bool StereoOn();  // wc14_audio_natives.cpp
void StereoReport(uint32_t voices, uint32_t changed);
}

// At the entry of sub_8393AC80, which makes a voice: r3 = the engine, r4 = how many modules, r5 = their list. True when the voice is made
// here: with a copy of the list on the stack, some of its channel counts changed (cpu/wc14_stereo_plan.h).
extern "C" bool Wc14StereoVoice(PPCContext& ctx, uint8_t* base) {
  using namespace ::wc14::audio;
  static thread_local bool inside = false;
  static std::atomic<uint32_t> voices{0}, changed{0};
  constexpr uint32_t kMost = 24, kFrame = 512, kList = 96;
  if (inside || !StereoOn()) return false;
  const uint32_t n = ctx.r4.u32, list = ctx.r5.u32, sp = ctx.r1.u32;
  if (n - 1u >= kMost || sp < 0x10000u || !Good(list, n * 12u)) return false;
  uint32_t tag[kMost];
  uint8_t out[kMost];
  const uint8_t* const from = ::banjo::hot::Raw(base, list);
  for (uint32_t i = 0; i < n; ++i) {
    const uint32_t type = U32(from + 12u * i + 4u);
    if (!Good(type, 48)) return false;
    tag[i] = U32(::banjo::hot::Raw(base, type) + 44u), out[i] = from[12u * i + 8u];
  }
  const bool now = StereoPlan(tag, out, n);
  StereoReport(voices.fetch_add(1) + 1, changed.fetch_add(now) + now);
  if (!now) return false;
  const uint64_t r1 = ctx.r1.u64;
  ::banjo::hot::Card(base, sp - kFrame, kList + n * 12u);
  uint8_t* const frame = ::banjo::hot::Raw(base, sp - kFrame);
  PutU32(frame, sp);
  __builtin_memcpy(frame + kList, from, n * 12u);
  for (uint32_t i = 0; i < n; ++i) frame[kList + 12u * i + 8u] = out[i];
  ctx.r1.u64 = sp - kFrame;
  ctx.r5.u64 = sp - kFrame + kList;
  inside = true;
  __imp__sub_8393AC80(ctx, base);
  inside = false;
  ctx.r1.u64 = r1;
  return true;
}
