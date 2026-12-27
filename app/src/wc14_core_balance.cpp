// wc14-nx (2026-12-26, docs/wc14-notes.md, run 63; the user's idea): the match fills cores 0 to 2, and the game's sound thread takes 31
// points of them. Part of its blocks go to core 3 while there is room there, block by block, by what is left idle
// (wc14_core_balance_rule.h). Core 3 is the system's too: some of it always stays idle, and all of the sound comes back at once when
// the system needs it or the sound was late.
//
// sub_83930700 mixes one block of 256 samples, some 190 a second, 1.6 ms each, on one thread (priority 0x39) that does nothing else (run
// 57's samples); the sound ahead of the output is some 50 ms. Only the thread's cores change: the same blocks in the same order.
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <algorithm>
#include <cstdint>

#include "wc14_core_balance_rule.h"
#include "wc14_match_speed.h"
#include "wc14_sound_watch.h"

REXCVAR_DEFINE_BOOL(wc14_core_balance, false, "wc14-nx/Pacing",
                    "Switch: while the match is calculated, part of the sound's work goes to core 3, as much as fits in what is idle there; "
                    "it comes back when the system needs the core")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_core_balance_reserve, 6, "wc14-nx/Pacing", "wc14_core_balance: how much of core 3 stays idle, %")
    .range(2, 50)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_core_balance_most, 50, "wc14-nx/Pacing", "wc14_core_balance: the most of the sound's work that goes there, %")
    .range(0, 100)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REX_EXTERN(__imp__sub_83930700);

#if defined(__SWITCH__)
#include <switch.h>

extern "C" uint64_t RexSwitchPerfRead(unsigned id);  // sdk switch_perf.cpp: a counter's total since the start
extern "C" bool RexSwitchCoreIdleSample(int core, unsigned long long* idle_ticks, unsigned long long* at_ticks);
extern "C" int RexSwitchSystemCore(void);  // sdk threading_switch.cpp: 3, or -1 where the process has not got it
extern "C" bool RexSwitchSetCurrentThreadCoresWithSystem(int preferred, unsigned mask);

namespace {
constexpr unsigned kMatchCores = 0x7, kAllCores = 0xF;
constexpr uint64_t kLate = 20'000'000ull, kSlow = 8'000'000ull;  // ns from a block's start to its end (1.6 of work)

struct Sum {
  uint64_t blocks = 0, wall = 0, core = 0;
};
// All of it is the sound thread's own.
struct State {
  wc14::CoreBalanceRule rule;
  bool there = false;   // on core 3
  int home = 2;         // the core it came from
  uint64_t look = 0;    // the last look's idle sample, ticks
  uint64_t idle = 0;
  uint64_t gaps = 0, late = 0, slow_at = 0;  // slow_at: ticks, the last slow block on core 3
  Sum since[2], all[2];  // [1]: on core 3; since the last look, since the last line
  uint64_t busy_ns = 0;  // since the last line
  double idle_sum = 0.0, idle_low = 100.0;
  uint32_t looks = 0;
};
State g;

uint64_t CoreNs() {
  u64 ticks = 0;
  return R_SUCCEEDED(svcGetInfo(&ticks, InfoType_ThreadTickCount, threadGetCurHandle(), UINT64_MAX)) ? armTicksToNs(ticks) : 0;
}

void Line() {
  const auto ms = [](uint64_t ns, uint64_t n) { return n ? double(ns) * 1e-6 / double(n) : 0.0; };
  const Sum &h = g.all[0], &t = g.all[1];
  REXLOG_INFO("[wc14] core balance: {:.0f} s of play, core 3 idle {:.1f} % (lowest quarter of a second {:.1f}); it took {:.0f} % of the "
              "sound's blocks, {:.1f} points of a core ({} of 16 now); a block's work {:.2f} ms, done in {:.2f}; on the match's cores {:.2f} in "
              "{:.2f}; less taken {} times, all of it back for late sound {}",
              double(g.busy_ns) * 1e-9, g.idle_sum / g.looks, g.idle_low, 100.0 * double(t.blocks) / double(std::max<uint64_t>(h.blocks + t.blocks, 1)),
              100.0 * double(t.core) / double(g.busy_ns), g.rule.share, ms(t.core, t.blocks), ms(t.wall, t.blocks), ms(h.core, h.blocks),
              ms(h.wall, h.blocks), g.rule.backs, g.rule.stops);
  g.all[0] = g.all[1] = {};
  g.busy_ns = 0, g.idle_sum = 0.0, g.idle_low = 100.0, g.looks = 0;
}

// Four times a second at most: core 3's idle ticks are read by a thread that lives there (the sound's output, every 100 ms).
void Look() {
  unsigned long long idle = 0, at = 0;
  if (!RexSwitchCoreIdleSample(3, &idle, &at) || at <= g.look) return;
  const uint64_t ns = armTicksToNs(at - g.look);
  if (g.look && ns < wc14::CoreBalanceRule::kLook) return;
  // The sound was late because of core 3: a block there past kLate, or a gap (or a block missing) within a second of a slow one there.
  // A match has a gap now and then without any of this (run 63: 0.09 every 10 s): those do not count.
  const uint64_t gaps = RexSwitchPerfRead(34) + RexSwitchPerfRead(25);
  const bool slow = g.slow_at && armTicksToNs(armGetSystemTick() - g.slow_at) < 1'000'000'000ull;
  if (g.look && ns < 2'000'000'000ull) {
    const double free = std::min(100.0, 100.0 * double(idle - g.idle) / double(at - g.look));
    const double load = 100.0 * double(g.since[0].core + g.since[1].core) / double(ns);
    const bool busy = Wc14MatchBusy();
    g.rule.Look(armTicksToNs(at), free, load, g.late || (slow && gaps != g.gaps), busy);
    if (busy) {
      for (int i = 0; i < 2; ++i) {
        g.all[i].blocks += g.since[i].blocks, g.all[i].wall += g.since[i].wall, g.all[i].core += g.since[i].core;
      }
      g.busy_ns += ns, g.idle_sum += free, g.idle_low = std::min(g.idle_low, free), ++g.looks;
      if (g.busy_ns >= 60'000'000'000ull) Line();
    }
  }
  g.look = at, g.idle = idle, g.gaps = gaps, g.late = 0;
  g.since[0] = g.since[1] = {};
}

// The thread to core 3, or back to the core it came from. There it may still run on the others: one that is idle takes it when the
// system is in front of it.
void Go(bool there) {
  if (there == g.there) return;
  if (there) {
    const int now = int(svcGetCurrentProcessorNumber());
    if (!RexSwitchSetCurrentThreadCoresWithSystem(3, 0x8)) return;
    if (now < 3) g.home = now;
    if (!RexSwitchSetCurrentThreadCoresWithSystem(3, kAllCores)) (void)RexSwitchSetCurrentThreadCoresWithSystem(g.home, kMatchCores);
    else g.there = true;
  } else {
    (void)RexSwitchSetCurrentThreadCoresWithSystem(g.home, kMatchCores);
    g.there = false;
  }
}
}  // namespace

REX_HOOK_RAW(sub_83930700) {
  static const uint32_t thread = [] {
    g.rule.reserve = REXCVAR_GET(wc14_core_balance_reserve);
    g.rule.most = std::clamp((REXCVAR_GET(wc14_core_balance_most) * wc14::CoreBalanceRule::kParts + 50) / 100, 0, 16);
    const bool on = REXCVAR_GET(wc14_core_balance) && RexSwitchSystemCore() == 3;
    if (REXCVAR_GET(wc14_core_balance)) REXLOG_INFO("[wc14] core balance: {}", on ? "on" : "OFF, core 3 is not the game's to use here");
    return on ? threadGetCurHandle() : 0u;
  }();
  Wc14SoundBlockBegin(ctx.r4.u32, uint32_t(ctx.lr));
  if (!thread || thread != threadGetCurHandle()) {
    const uint64_t core = CoreNs();
    __imp__sub_83930700(ctx, base);
    Wc14SoundBlockEnd(CoreNs() - core, int(svcGetCurrentProcessorNumber()));
    return;
  }
  Look();
  Go(g.rule.Next());
  const bool there = g.there;
  const uint64_t start = armGetSystemTick(), core = CoreNs();
  __imp__sub_83930700(ctx, base);
  const uint64_t wall = armTicksToNs(armGetSystemTick() - start);
  const uint64_t worked = CoreNs() - core;
  Sum& s = g.since[there];
  ++s.blocks, s.wall += wall, s.core += worked;
  if (there && wall > kSlow) {
    g.slow_at = armGetSystemTick();
    g.late += wall > kLate;
  }
  Wc14SoundBlockEnd(worked, int(svcGetCurrentProcessorNumber()));
}
#else
REX_HOOK_RAW(sub_83930700) {  // no core to share out here: the watch alone
  Wc14SoundBlockBegin(ctx.r4.u32, uint32_t(ctx.lr));
  __imp__sub_83930700(ctx, base);
  Wc14SoundBlockEnd(0, -1);
}
#endif
