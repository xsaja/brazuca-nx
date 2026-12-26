// wc14-nx (2026-12-24): the keys of the audio thread's hand natives (cpu/hot/wc14_audio_natives.h, wc14_mixer_natives.h).
#include <cstdint>

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/memory/utils.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xmemory.h>

#include "cpu/wc14_stereo_plan.h"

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
REXCVAR_DEFINE_BOOL(wc14_hand_audio_bus, true, "Katamari/Enhancements",
                    "Hand-written natives of the game's mixing buses (sub_83927698, sub_83928410, 8 % of a core in the match, most of it "
                    "waiting for memory): their lines asked for ahead, an empty bus answered at once; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_audio_gain, true, "Katamari/Enhancements",
                    "Hand-written natives of the game's audio gains, envelopes and level meters (sub_83903B08, sub_83911270, "
                    "sub_83916C60, 3 % of a core in the match); the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_audio_ahead, true, "Katamari/Enhancements",
                    "The game's loop over its voices (sub_83930310) asks for the memory of the ones to come; nothing else changes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REXCVAR_DEFINE_BOOL(wc14_audio_stereo, false, "Katamari/Enhancements",
                    "The game mixes its sound in 2 channels from the start, not in 6 and 8 folded into 2 at the end: less work for the "
                    "sound thread, nearly the same sound (compressors and reverbs hear 2 channels). Taken when the game starts")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14::audio {

// Asked at the first voice, before any sound: the key, and the surrounds' weight in the game's table (read-only data to the game).
bool StereoOn() {
  static const bool on = [] {
    if (!REXCVAR_GET(wc14_audio_stereo)) return false;
    uint8_t* const pairs = REX_KERNEL_MEMORY()->TranslateVirtual<uint8_t*>(kStereoPairs);
    for (const auto& p : kStereoSurrounds)
      if (pairs[p.at] != p.was) {
        REXLOG_WARN("[wc14] the sound in stereo: off, the game's channel table is not the known one ({} is {:02X})", p.at, pairs[p.at]);
        return false;
      }
    // The host's own permission: the guest heap has these pages of the image as not committed on the console and refuses (run 60).
    if (!rex::memory::Protect(pairs, 128, rex::memory::PageAccess::kReadWrite, nullptr)) {
      REXLOG_WARN("[wc14] the sound in stereo: off, the game's channel table cannot be written");
      return false;
    }
    for (const auto& p : kStereoSurrounds) pairs[p.at] = uint8_t(p.was | 0x40);
    REXLOG_INFO("[wc14] the sound in stereo: ON");
    return true;
  }();
  return on;
}
void StereoReport(uint32_t voices, uint32_t changed) {
  if ((voices & (voices - 1)) == 0) REXLOG_INFO("[wc14] the sound in stereo: {} voices made, {} of them now in 2 channels", voices, changed);
}

constexpr uint32_t kCount = 6, kTallies = 12;  // as in the header
extern uint8_t g_on[kCount];
bool Read(uint32_t which);

struct TallyOf {  // as in the header
  uint32_t calls, declined, why[8];
};
extern TallyOf g_tally[kTallies];
void ReportTally(uint32_t which);
TallyOf g_tally[kTallies] = {};

// At 4096 calls and at each doubling: a native that declines most of its calls shows in the first minute.
void ReportTally(uint32_t which) {
  static constexpr const char* kNames[kTallies] = {
      "compressor (8392CDF8)", "filter 1 (83912230)", "filter 2 (83925248)", "one channel's filter (8390B710)",
      "interpolation (8390C190)", "send (83927698)", "bus read (83928410)", "gain (83903B08)", "envelope (83911270)",
      "level meter (83916C60)", "resampler's copy (8246BA20)", "other filters (83911CE8, 83911E48, 83912388)"};
  const TallyOf t = g_tally[which];
  if (which)
    REXLOG_INFO("[hot] audio native {}: {} calls, {} left to the generated code ({:.1f} %), {} of them a filter with nothing to do",
                kNames[which], t.calls, t.declined, 100.0 * t.declined / t.calls, t.why[0]);
  else
    REXLOG_INFO("[hot] audio native {}: {} calls, {} left to the generated code ({:.1f} %): off {}, state {}, not linked {}, channels {}, "
                "overlap {}, side input {}, side overlap {}", kNames[which], t.calls, t.declined, 100.0 * t.declined / t.calls, t.why[0],
                t.why[1], t.why[2], t.why[3], t.why[4], t.why[5], t.why[6]);
}

uint8_t g_on[kCount] = {};  // cpu/hot/wc14_audio_natives.h: kComp, kBiquad, kInterp, kBus, kGain, kAhead

// Several threads may come here at the first call: each stores the same value.
bool Read(uint32_t which) {
  static constexpr const char* kKeys[kCount] = {"wc14_hand_audio_comp", "wc14_hand_audio_biquad", "wc14_hand_audio_interp",
                                                "wc14_hand_audio_bus",  "wc14_hand_audio_gain",   "wc14_hand_audio_ahead"};
  const bool on = which == 0   ? bool(REXCVAR_GET(wc14_hand_audio_comp))
                  : which == 1 ? bool(REXCVAR_GET(wc14_hand_audio_biquad))
                  : which == 2 ? bool(REXCVAR_GET(wc14_hand_audio_interp))
                  : which == 3 ? bool(REXCVAR_GET(wc14_hand_audio_bus))
                  : which == 4 ? bool(REXCVAR_GET(wc14_hand_audio_gain))
                               : bool(REXCVAR_GET(wc14_hand_audio_ahead));
  if (g_on[which] == 0) REXLOG_INFO("[hot] audio native {}: {}", kKeys[which], on ? "ON" : "off");
  g_on[which] = on ? 2 : 1;
  return on;
}

}  // namespace wc14::audio
