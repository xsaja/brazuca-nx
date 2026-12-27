// wc14-nx (2026-12-27): see wc14_sound_watch.cpp. All of it does nothing unless wc14_sound_watch is on.
#pragma once
#include <cstdint>

// Around a block of the game's sound (sub_83930700; the hook is wc14_core_balance.cpp's), on the thread that mixes it. `list`: its r4.
void Wc14SoundBlockBegin(uint32_t list, uint32_t caller);
// core_ns: how long of it was on a core; core: which one it ended on (-1: not known).
void Wc14SoundBlockEnd(uint64_t core_ns, int core);
