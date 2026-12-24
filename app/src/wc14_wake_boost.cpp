// wc14-nx (2026-12-24, console run 53; docs/wc14-notes.md): the game thread back on a core as soon as its wait ends.
//
// In the match cores 0-2 are full and the game's threads all run at 0x3B, the priority at which Horizon gives a core out in
// turns of 10 ms. A thread that wakes there goes behind the ones waiting: the limiter's sleep, never planned over 16.7 ms at a 60
// cap, took 17 to 38 ms in 40 % of the slowest frames, and Swap's wait for a render thread that needs 4 ms took 20 and more.
//
// Around those two waits alone the thread's priority is raised (wc14_wake_priority): it takes the core the moment the
// wait ends, and is put back at once. The kernel puts a running thread whose priority changes at the front of its new
// queue, so it keeps the core. All the time at 0x3A was worse (run 32: 53 fps, the audio late): the workers got no turn beside
// it; here it holds the higher priority only while it waits and for the few microseconds after.
//
// Nothing of the game's state changes. If another thread sets this one's priority during a wait, the older value comes back.
#include <rex/cvar.h>

#include "wc14_wake_boost.h"

REXCVAR_DEFINE_INT32(wc14_wake_priority, 0x39, "wc14-nx/Pacing",
                     "The game thread's Switch priority while it waits in the frame limiter and for the render thread (lower "
                     "is sooner; its own comes back when the wait ends). 0x39 = 57: ahead of the game's other threads. 0: not raised")
    .range(0, 0x3B)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

#if defined(__SWITCH__)
#include <switch.h>

extern "C" int Wc14WakeBoostBegin() {
  static const int wanted = [] {
    const int v = REXCVAR_GET(wc14_wake_priority);
    return v >= 0x2C && v <= 0x3B ? v : 0;  // an application's range, never above the renderer's and the audio's threads
  }();
  if (!wanted) return -1;
  s32 own = 0;
  if (R_FAILED(svcGetThreadPriority(&own, CUR_THREAD_HANDLE)) || own <= wanted) return -1;
  return R_SUCCEEDED(svcSetThreadPriority(CUR_THREAD_HANDLE, u32(wanted))) ? int(own) : -1;
}

extern "C" void Wc14WakeBoostEnd(int own) {
  if (own >= 0) svcSetThreadPriority(CUR_THREAD_HANDLE, u32(own));
}
#else
extern "C" int Wc14WakeBoostBegin() { return -1; }
extern "C" void Wc14WakeBoostEnd(int) {}
#endif
