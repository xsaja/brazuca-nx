// wc14-nx (2026-12-25, the user: "podriamos escribir el estereo, pero dejar respaldo"): the game's sound mixed in stereo (wc14_audio_stereo,
// off). EAAudioCore mixes in 6 and 8 channels to the end and the Switch folds them into 2 there. A voice of it is a chain of modules made by
// sub_8393AC80 from a list of 12 bytes a module: +0 its settings, +4 its class (a four-letter name at +44), +8 how many channels leave it.
// This says which of those numbers become 2 (or 1); the engine does the rest itself, by its own table of which channel goes where.
// No guest state here: tools/tests/stereo_plan_test.py runs it on a real match's 80 voices.
#pragma once
#include <cstdint>

namespace wc14::audio {

constexpr uint32_t Tag(const char (&t)[5]) {
  return uint32_t(uint8_t(t[0])) << 24 | uint32_t(uint8_t(t[1])) << 16 | uint32_t(uint8_t(t[2])) << 8 | uint8_t(t[3]);
}

// True when a channel count changed. n: 1 to 24.
inline bool StereoPlan(const uint32_t* tag, uint8_t* out, uint32_t n) {
  // Modules that treat every channel alike: gains, filters, compressors, meters, sends, the output.
  const auto alike = [](uint32_t t) {
    return t == Tag("Gai0") || t == Tag("VuM0") || t == Tag("Sen0") || t == Tag("HI20") || t == Tag("LI20") || t == Tag("PI20") ||
           t == Tag("HS20") || t == Tag("LS20") || t == Tag("Co10") || t == Tag("GaF0") || t == Tag("LF60") || t == Tag("Dac0");
  };
  uint32_t first = 0;
  uint8_t most = 2;
  if (tag[0] == Tag("Sub0")) {  // a bus
    if (out[0] <= 2) return false;
    for (uint32_t i = 1; i < n; ++i)
      if (!alike(tag[i])) return false;  // a router, a panner, a matrix, a gain per loudspeaker (MCG0): they name channels one by one
    // The buses of 6 the match makes as it goes (sends and a fade, no more). They may end in a gain per loudspeaker, and two of those have the
    // centre at 0.03: it must reach them as the centre.
    bool plain = out[0] == 6;
    for (uint32_t i = 1; i < n; ++i) plain &= tag[i] == Tag("Sen0") || tag[i] == Tag("GaF0");
    if (plain) return false;
    // The two buses that routers write to, by channel number: they stay as they are.
    if (n == 3 && tag[1] == Tag("VuM0") && tag[2] == Tag("Sen0")) return false;
    if (n == 5 && tag[1] == Tag("PI20") && tag[2] == Tag("Gai0") && tag[3] == Tag("VuM0") && tag[4] == Tag("Sen0")) return false;
  } else {  // a sound: from the module that changes its channels on
    // One of 4 channels in 2. One of 1 stays 1 (it was put alone in the centre: the table takes 1 and that centre to the same places by the
    // same weights). The others stay: a voice of 6 also plays sounds of one channel (speech), whose centre split in two would reach a bus of
    // one channel 3 dB louder.
    if (out[0] == 1) most = 1;
    else if (out[0] != 4) return false;
    while (first < n && tag[first] != Tag("Rch0")) ++first;
    if (first == n) return false;
    for (uint32_t i = first + 1; i < n; ++i)
      if (!alike(tag[i]) && tag[i] != Tag("Rsp0") && tag[i] != Tag("Pau0")) return false;
  }
  bool changed = false;
  for (uint32_t i = first; i < n; ++i)
    if (out[i] > most) out[i] = most, changed = true;
  return changed;
}

// The table's pairs for 4, 6 and 8 channels into 2 (the bytes at 0x821E92B0: target 0-2, source 3-5, gain 6-7): the surrounds go in whole
// there and at 0.707 in the Switch's fold. The fold's weight, so the mix keeps the balance it has now: gain 1 is that 0.707.
constexpr uint32_t kStereoPairs = 0x821E92B0u;
struct StereoPair {
  uint8_t at, was;
};
constexpr StereoPair kStereoSurrounds[] = {{20, 0x10}, {21, 0x19}, {37, 0x18}, {40, 0x21}, {62, 0x18}, {63, 0x28}, {66, 0x21}, {67, 0x31}};

}  // namespace wc14::audio
