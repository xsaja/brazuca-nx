// wc14-nx (2026-12-24): the keys of the audio thread's hand natives (cpu/hot/wc14_audio_natives.h).
#include <cstdint>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_BOOL(wc14_hand_audio_comp, true, "Katamari/Enhancements",
                    "Hand-written native of the game's audio compressor (sub_8392CDF8, 9 % of a core in the match): the channels' "
                    "followers side by side, the power only over the threshold; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_audio_biquad, true, "Katamari/Enhancements",
                    "Hand-written natives of the game's audio biquad filters (sub_83912230, sub_83925248, sub_8390B710, 7 % of a "
                    "core in the match): up to eight channels side by side; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_audio_interp, true, "Katamari/Enhancements",
                    "Hand-written native of the game's resampler (sub_8390C190): four samples at a time; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14::audio {

extern uint8_t g_on[3];
bool Read(uint32_t which);

uint8_t g_on[3] = {};  // cpu/hot/wc14_audio_natives.h: kComp, kBiquad, kInterp

// Several threads may come here at the first call: each stores the same value.
bool Read(uint32_t which) {
  static constexpr const char* kKeys[3] = {"wc14_hand_audio_comp", "wc14_hand_audio_biquad", "wc14_hand_audio_interp"};
  const bool on = which == 0   ? bool(REXCVAR_GET(wc14_hand_audio_comp))
                  : which == 1 ? bool(REXCVAR_GET(wc14_hand_audio_biquad))
                               : bool(REXCVAR_GET(wc14_hand_audio_interp));
  if (g_on[which] == 0) REXLOG_INFO("[hot] audio native {}: {}", kKeys[which], on ? "ON" : "off");
  g_on[which] = on ? 2 : 1;
  return on;
}

}  // namespace wc14::audio
