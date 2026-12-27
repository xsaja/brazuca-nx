// wc14-nx (2026-12-19, the user's console runs 42-46; docs/wc14-notes.md "The register diet", docs/wc14-reference-fixes.md
// "The frame limiter"): the game's frame limiter sub_82359A38(limiter r3, rate r4) as a host wait.
//
// The game's code: deadline = limiter->start (u64 at +0) + limiter->frequency (u64 at +24) / rate (r4: 60, 40 or 200
// at its three callers), then `while (mftb < deadline) { 256 x cctpl }`, then sub_823599B0(limiter) (the next frame's
// start). Each cctpl (the Xenon's spin hint) is rex_spin_hint -> rex::thread::MaybeYield, and on the Switch a thread
// that yields more than 16 times within 20 us each sleeps switch_yield_backoff_us (100 us, about a millisecond on the
// console) per yield from then on: one round of 256 hints between two reads of the time base could sleep for several
// milliseconds past the deadline. Console prueba 42: the game's render thread asleep in this function through the dips
// (6,905 yields and 3,509 sleeps a second).
//
// Here: the same deadline from the same words, the guest clock read as mftb reads it (rex::chrono::ReadGuestClock), a
// kernel sleep until wc14_frame_limiter_margin_us before the deadline and short yields with a clock read after each
// for the rest, then the same call of sub_823599B0. The guest sees the same memory writes (none here; sub_823599B0's
// own) and leaves no earlier than the game's code would; only the overshoot is gone. A rate of 0 or less (the
// original's trap) runs the original.
#include <rex/chrono/clock.h>
#include <rex/chrono/guest_clock.h>
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include "wc14_controllers.h"

#include <atomic>
#include <cstdint>
#include <cstring>

#if defined(__SWITCH__)
#include <switch.h>
#else
#include <thread>
#endif

REXCVAR_DEFINE_BOOL(wc14_frame_limiter_host_wait, true, "wc14-nx/Pacing",
                    "The game's frame limiter (sub_82359A38) waits with a kernel sleep to its deadline instead of its "
                    "spin of 256 yields between clock reads (which the Switch's yield backoff turns into sleeps past "
                    "the deadline). Same deadline. false: the game's code");
REXCVAR_DEFINE_INT32(wc14_frame_limiter_margin_us, 500, "wc14-nx/Pacing",
                     "wc14_frame_limiter_host_wait: the kernel sleep ends this many microseconds before the deadline; "
                     "short yields with a clock read after each cover the rest (0-5000)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REX_EXTERN(__imp__sub_82359A38);
REX_EXTERN(__imp__sub_823599B0);  extern "C" bool Wc14MatchPriorityOn();  // wc14_match_speed.cpp

namespace {
uint64_t LoadGuestU64(uint8_t *base, uint32_t address) {
  uint64_t v;
  std::memcpy(&v, base + address, 8);
  return __builtin_bswap64(v);
}

void SleepNs(int64_t ns) {
#if defined(__SWITCH__)
  svcSleepThread(ns);  // 0: a yield
#else
  if (ns > 0)
    std::this_thread::sleep_for(std::chrono::nanoseconds(ns));
  else
    std::this_thread::yield();
#endif
}

std::atomic<uint64_t> g_calls{0}, g_waited{0}, g_late{0};
}  // namespace

REX_HOOK_RAW(sub_82359A38) {
  Wc14ControllersTick();
  static const bool on = REXCVAR_GET(wc14_frame_limiter_host_wait);
  const int32_t rate = ctx.r4.s32;
  if (!on || rate <= 0) {
    __imp__sub_82359A38(ctx, base);
    return;
  }
  const uint32_t limiter = ctx.r3.u32;
  const int64_t start = int64_t(LoadGuestU64(base, limiter + 0));
  const int64_t frequency = int64_t(LoadGuestU64(base, limiter + 24));
  const int64_t deadline = start + frequency / rate;  // divd, then add: the original's order
  static const int64_t margin_us = [] {
    const int32_t v = REXCVAR_GET(wc14_frame_limiter_margin_us);
    return int64_t(v < 0 ? 0 : v > 5000 ? 5000 : v);
  }();
  const uint64_t guest_hz = rex::chrono::Clock::guest_tick_frequency();
  const uint64_t calls = g_calls.fetch_add(1, std::memory_order_relaxed) + 1;
  int64_t now = int64_t(rex::chrono::ReadGuestClock());
  const bool raised = Wc14MatchPriorityOn(); if (now < deadline) {  // a raised thread wakes on time, and its yields give the core to nobody below it
    g_waited.fetch_add(1, std::memory_order_relaxed);
    const int64_t left_ns = guest_hz ? int64_t(double(deadline - now) * 1e9 / double(guest_hz)) : 0;
    if (const int64_t margin_ns = raised ? 100'000 : margin_us * 1000; left_ns > margin_ns)
      SleepNs(left_ns - margin_ns);
    while ((now = int64_t(rex::chrono::ReadGuestClock())) < deadline)
      SleepNs(0);
  } else if (now - deadline > frequency / 1000) {
    g_late.fetch_add(1, std::memory_order_relaxed);  // came in more than a millisecond after its deadline
  }
  if (calls <= 4 || (calls & 0x3FFF) == 0)
    REXLOG_INFO("[wc14] frame limiter (wc14_frame_limiter_host_wait): call {}, rate {}, {} waited, {} came in late "
                "(over 1 ms)", calls, rate, g_waited.load(std::memory_order_relaxed),
                g_late.load(std::memory_order_relaxed));
  // The original's volatile registers at its call of sub_823599B0 (r8 the rate; r10 the time base read; r11 the
  // deadline); r3 is still the limiter.
  ctx.r8.s64 = rate;
  ctx.r10.s64 = now;
  ctx.r11.s64 = deadline;
  __imp__sub_823599B0(ctx, base);
}
