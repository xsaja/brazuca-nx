// wc14-nx (2026-12-24): see wc14_frame_priority.cpp. Both from the frame thread, in the frame limiter.
#pragma once
#include <cstdint>

// Every frame: the time, the frame's own time (without the limiter's wait) and the cap in force.
extern "C" void Wc14FramePriorityTick(uint64_t now_ns, uint64_t own_ns, int cap);
// The frames made at the 60 cap so far, from the same calls (whether the priority is raised or not). Any thread.
struct Wc14FrameTotals {
  uint64_t frames, ns, over20, over33;
};
Wc14FrameTotals Wc14FramesSoFar();
// After a wait: how late it ended at the raised priority, and once its own was back.
extern "C" void Wc14FramePriorityWake(int64_t woke_ns, int64_t back_ns);
