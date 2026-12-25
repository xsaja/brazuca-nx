// wc14-nx (2026-12-24, for run 59): the audio thread's hand natives (cpu/hot/wc14_audio_natives.h, wc14_mixer_natives.h) that the
// generated files call out of line (tools/audio_natives.py puts the calls in). Game code (REX_GUEST_TU, by the prelude): compiled with the
// options of the hot copies (BANJO_HOT_SOURCES in app/CMakeLists.txt).
#include "cpu/banjo_hot_prelude.h"

REX_EXTERN(sub_8390B9A0);
REX_EXTERN(sub_8390BA58);
REX_EXTERN(sub_8390BB70);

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
