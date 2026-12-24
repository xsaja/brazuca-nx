// wc14-nx (2026-12-24, console run 56; docs/wc14-notes.md): how fast the match itself runs, for the log and the panel.
//
// The game calculates the match in fixed steps, 30 a second by its own settings (product.ini, AI_RUN_AT_30HZ), and draws 60
// images a second between them. A step still at work when the next is due makes the game drop that one: the match then goes
// slower than real time with the picture still at 60 fps, the slow motion of run 56. No frame rate shows it.
//
// sub_8236F1C0 is the step's handler, on the game's main thread. r6: the message (byte 0: 0 for a step); r3 + 24: the game
// object, with the match's time in 1/60 s as doubles at +3440 (all of it) and +3448 (only while it is being played), and the
// scoreboard's seconds of the half at +4440. The original runs unchanged; nothing of the game's is written.
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>

#include "wc14_match_speed.h"

#if defined(__SWITCH__)
#include <switch.h>
#endif

REX_EXTERN(__imp__sub_8236F1C0);

namespace {
constexpr uint64_t kSecond = 1'000'000'000ull;

struct Window {
  uint64_t ns = 0, wall = 0, core = 0, longest = 0;  // ns: from start to start
  uint32_t steps = 0, over = 0;

  double Rate() const { return double(steps) * 1e9 / double(ns); }
  double StepMs() const { return double(wall) * 1e-6 / double(steps); }
  double CoreMs() const { return double(core) * 1e-6 / double(steps); }
};

// All of it is the main thread's own.
struct State {
  uint64_t start = 0, wall = 0, core = 0;  // the previous step
  bool played = false;                     // and whether the match was being played in it
  Window second, play;
  bool second_played = true;
  double slowest = 0.0;
};
State g;

std::atomic<uint64_t> g_at{0};  // when these were set, ns
std::atomic<float> g_steps{0.0f}, g_step_ms{0.0f}, g_core_ms{0.0f};

uint64_t NowNs() {
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}

// This thread's time on a core so far.
uint64_t CoreNs() {
#if defined(__SWITCH__)
  uint64_t ticks = 0;
  return R_SUCCEEDED(svcGetInfo(&ticks, InfoType_ThreadTickCount, threadGetCurHandle(), UINT64_MAX)) ? armTicksToNs(ticks) : 0;
#else
  return 0;
#endif
}

uint32_t LoadU32(const uint8_t* base, uint32_t address) {
  uint32_t v;
  std::memcpy(&v, base + address, 4);
  return __builtin_bswap32(v);
}

uint64_t LoadU64(const uint8_t* base, uint32_t address) {
  uint64_t v;
  std::memcpy(&v, base + address, 8);
  return __builtin_bswap64(v);
}

void Add(Window& w, uint64_t interval) {
  w.ns += interval;
  w.wall += g.wall;
  w.core += g.core;
  w.longest = std::max(w.longest, g.wall);
  w.over += g.wall > 33'333'333;
  ++w.steps;
}

// The previous step, now that the next one starts.
void Count(uint64_t now, uint32_t clock) {
  const uint64_t interval = now - g.start;
  if (!g.start || interval > kSecond / 2) {  // the first one, or a load in between
    g.second = {};
    g.second_played = true;
    return;
  }
  Add(g.second, interval);
  g.second_played &= g.played;
  if (g.played) Add(g.play, interval);
  if (g.second.ns >= kSecond) {
    g_steps.store(float(g.second.Rate()), std::memory_order_relaxed);
    g_step_ms.store(float(g.second.StepMs()), std::memory_order_relaxed);
    g_core_ms.store(float(g.second.CoreMs()), std::memory_order_relaxed);
    g_at.store(now, std::memory_order_relaxed);
    if (g.second_played) g.slowest = g.slowest > 0.0 ? std::min(g.slowest, g.second.Rate()) : g.second.Rate();
    g.second = {};
    g.second_played = true;
  }
  if (g.play.ns >= 10 * kSecond) {
    const Window& p = g.play;
    REXLOG_INFO("[wc14] match speed: {:.1f} steps a second of 30 ({:.0f} %) in {:.1f} s of play, slowest second {:.1f}; a step "
                "{:.1f} ms, {:.1f} of them on a core, longest {:.0f}, {:.0f} % over 33 ms; the half's clock {}:{:02}",
                p.Rate(), p.Rate() * 100.0 / 30.0, double(p.ns) * 1e-9, g.slowest, p.StepMs(), p.CoreMs(), double(p.longest) * 1e-6,
                100.0 * p.over / p.steps, clock / 60, clock % 60);
    g.play = {};
    g.slowest = 0.0;
  }
}
}  // namespace

REX_HOOK_RAW(sub_8236F1C0) {
  const uint32_t message = ctx.r6.u32;
  if (base[message] != 0) {
    __imp__sub_8236F1C0(ctx, base);
    return;
  }
  const uint32_t game = LoadU32(base, ctx.r3.u32 + 24);
  const uint64_t now = NowNs();
  Count(now, LoadU32(base, game + 4440));
  const uint64_t played = LoadU64(base, game + 3448);
  const uint64_t core = CoreNs();
  __imp__sub_8236F1C0(ctx, base);
  g.core = CoreNs() - core;
  g.wall = NowNs() - now;
  g.start = now;
  g.played = LoadU64(base, game + 3448) != played;
}

bool Wc14MatchSpeed(Wc14MatchSpeedNow& out) {
  const uint64_t at = g_at.load(std::memory_order_relaxed);
  if (!at || NowNs() - at > 3 * kSecond) return false;
  out.steps = g_steps.load(std::memory_order_relaxed);
  out.step_ms = g_step_ms.load(std::memory_order_relaxed);
  out.core_ms = g_core_ms.load(std::memory_order_relaxed);
  return true;
}
