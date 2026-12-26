// wc14-nx (2026-12-25, console run 62; docs/wc14-notes.md, "A step that ends late"): the match's steps that the input thread forgets.
//
// The input thread (sub_8235E618) counts 60 ticks a second and asks for a step of the match every second one. Each tick also writes the
// pads into the step's queue (sub_8292E9B8), whose lock the main thread holds from a step's start to its end (sub_8292EF60). So a tick
// inside a step waits for that step, and with a long one the next ticks' times go by meanwhile. The clock of the ticks (sub_8235A278,
// mode 2 here) then goes on from the present: the ticks missed are never made, and the match loses their time for good, also when the
// next steps are short. (Few of them: the first one late is made at once anyway. +0.1 to +0.3 steps a second.)
//
// Here the clock remembers up to kOwed of them (one step) and makes them at once. The game has this as its mode 1, without a bound. Only
// for the input thread's clock, and only while the match is being calculated: a load or a menu owes nothing.
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>

#include "wc14_match_speed.h"

REXCVAR_DEFINE_BOOL(wc14_late_step, false, "wc14-nx/Pacing",
                    "The match makes up a step that a long one before it left no time for, one at most; the game itself drops it and "
                    "the match goes slower")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REX_EXTERN(__imp__sub_8235A278);  // (clock): waits for the next tick's time; 1: there is one
REX_EXTERN(__imp__sub_8235E618);  // the input thread's life; its clock at +96

namespace {
constexpr int64_t kOwed = 2;  // ticks: one step
std::atomic<uint32_t> g_clock{0};

double LoadF64(const uint8_t* base, uint32_t at) {
  uint64_t v;
  std::memcpy(&v, base + at, 8);
  v = __builtin_bswap64(v);
  double d;
  std::memcpy(&d, &v, 8);
  return d;
}
void StoreF64(uint8_t* base, uint32_t at, double d) {
  uint64_t v;
  std::memcpy(&v, &d, 8);
  v = __builtin_bswap64(v);
  std::memcpy(base + at, &v, 8);
}
float LoadF32(const uint8_t* base, uint32_t at) {
  uint32_t v;
  std::memcpy(&v, base + at, 4);
  v = __builtin_bswap32(v);
  float f;
  std::memcpy(&f, &v, 4);
  return f;
}
}  // namespace

REX_HOOK_RAW(sub_8235E618) {
  if (REXCVAR_GET(wc14_late_step)) g_clock.store(ctx.r3.u32 + 96, std::memory_order_release);
  __imp__sub_8235E618(ctx, base);
  g_clock.store(0, std::memory_order_release);
}

// The clock: +0 where it counts from, +8 the last tick's time (doubles, ms), +16 a tick's length (float).
REX_HOOK_RAW(sub_8235A278) {
  const uint32_t clock = ctx.r3.u32;
  if (clock != g_clock.load(std::memory_order_acquire)) {
    __imp__sub_8235A278(ctx, base);
    return;
  }
  const double from = LoadF64(base, clock), length = LoadF32(base, clock + 16), last = LoadF64(base, clock + 8);
  __imp__sub_8235A278(ctx, base);
  Wc14MatchSpeedNow speed;
  if (!ctx.r3.u32 || !(length > 0.0) || !(last > from) || !Wc14MatchSpeed(speed)) return;
  const auto number = [&](double at) { return int64_t((at - from) / length); };  // as the game's fctiwz
  const int64_t now = number(LoadF64(base, clock + 8)), missed = now - number(last) - 1;
  if (missed <= 0) return;
  const int64_t owed = std::min(missed, kOwed);
  StoreF64(base, clock + 8, from + (double(now - owed) + 0.5) * length);  // the next call finds that many numbers gone by
  static uint64_t times = 0, dropped = 0;  // the input thread's own
  ++times, dropped += uint64_t(missed - owed);
  if ((times & (times - 1)) == 0)
    REXLOG_INFO("[wc14] late steps: the input thread came late to its tick {} times, {} ticks too late to make up", times, dropped);
}
