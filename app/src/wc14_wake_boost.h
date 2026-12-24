// wc14-nx (2026-12-24): see wc14_wake_boost.cpp. Begin returns the priority End puts back (-1: not raised).
#pragma once

extern "C" int Wc14WakeBoostBegin();
extern "C" void Wc14WakeBoostEnd(int own);

#include "wc14_frame_priority.h"  // the same callers; here, so no line of theirs moves
