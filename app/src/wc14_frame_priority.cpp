// wc14-nx (2026-12-24, console run 54; docs/wc14-notes.md): the priority of the thread that makes the frames, with its own test.
//
// The thread that calls the frame limiter and Swap runs at 0x3B with every worker of the game. With cores 0-2 full, Horizon
// hands a core out in turns of 10 ms at that priority, so a frame loses it in the middle and comes out late. Run 54's boost
// covers only the waits (wc14_wake_boost.cpp): 12 to 21 wakes in 600 were still late once the priority was back. Here the
// thread itself runs a step above the workers. (Run 32 raised "Main XThread", another thread, and was worse.) The game's
// audio thread must stay above it: "Audio DSP" in switch_thread_priorities.
//
// Whether it helps is a question for the console, so a session answers it: wc14_frame_priority_ab_s seconds with it, as many
// without, in turns; each half's frame times, late wakes and audio are added up apart and logged after every pair. Only frames
// with the 60 cap count (the cutscenes and menus are at 30), and not the first second after a change.
#include <rex/cvar.h>
#include <rex/logging.h>

#include <algorithm>
#include <atomic>
#include <cstdint>

#include "wc14_frame_priority.h"

REXCVAR_DEFINE_INT32(wc14_frame_priority, 0, "wc14-nx/Pacing",
                     "The Switch priority of the game's frame thread (58 = 0x3A: ahead of the game's workers, behind its audio). "
                     "0: as the game sets it")
    .range(0, 0x3B)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_frame_priority_ab_s, 0, "wc14-nx/Pacing",
                     "wc14_frame_priority on and off in turns of this many seconds of play, each half measured (a test). 0: always on")
    .range(0, 600)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace {
std::atomic<uint64_t> g_frames{0}, g_frames_ns{0}, g_frames_over20{0}, g_frames_over33{0};

// The frame thread alone writes them.
void CountFrame(uint64_t now_ns, int cap) {
  static uint64_t last = 0;
  const uint64_t ns = last && cap == 60 ? now_ns - last : 0;
  last = cap == 60 ? now_ns : 0;
  if (!ns || ns >= 500'000'000) return;  // a load
  const auto add = [](std::atomic<uint64_t>& n, uint64_t by) { n.store(n.load(std::memory_order_relaxed) + by, std::memory_order_relaxed); };
  add(g_frames, 1);
  add(g_frames_ns, ns);
  if (ns > 20'000'000) add(g_frames_over20, 1);
  if (ns > 33'400'000) add(g_frames_over33, 1);
}
}  // namespace

Wc14FrameTotals Wc14FramesSoFar() {
  return {g_frames.load(std::memory_order_relaxed), g_frames_ns.load(std::memory_order_relaxed), g_frames_over20.load(std::memory_order_relaxed),
          g_frames_over33.load(std::memory_order_relaxed)};
}

#if defined(__SWITCH__)
#include <switch.h>

extern "C" uint64_t RexSwitchPerfRead(unsigned id);  // sdk switch_perf.cpp: a counter's total since the start

namespace {
constexpr uint64_t kSecond = 1'000'000'000ull;
constexpr uint32_t kBins = 240;  // 0.5 ms each; the last one: all above

struct Half {
  uint64_t frames = 0, ns = 0, own_ns = 0, over20 = 0, over33 = 0, over50 = 0;
  uint64_t waits = 0, woke_late = 0, lost_core = 0, late_ns = 0;
  uint64_t gaps = 0, missing = 0;
  uint32_t bins[kBins] = {};

  double Percentile(double p) const {
    uint64_t left = uint64_t(double(frames) * p);
    for (uint32_t i = 0; i < kBins; ++i) {
      if (bins[i] > left) return (i + 1) * 0.5;
      left -= bins[i];
    }
    return kBins * 0.5;
  }
};

// All of it is the frame thread's own.
struct State {
  Half half[2];  // [1]: with the priority
  Handle thread = 0;
  s32 own = -1;  // the priority to put back; -1: not raised
  bool on = false;
  uint64_t last = 0, played = 0, settle = 0, gaps = 0, missing = 0;
  uint32_t halves = 0;
  uint32_t again = 0;  // times the priority was found lowered and raised again
};
State g;

void Set(int wanted) {
  s32 now = 0;
  if (R_FAILED(svcGetThreadPriority(&now, CUR_THREAD_HANDLE))) return;
  if (g.on && now > wanted) {
    if (R_SUCCEEDED(svcSetThreadPriority(CUR_THREAD_HANDLE, u32(wanted)))) g.own = now;
  } else if (!g.on && g.own >= 0) {
    if (now == wanted) svcSetThreadPriority(CUR_THREAD_HANDLE, u32(g.own));  // else the game has changed it since
    g.own = -1;
  }
}

void Report() {
  for (int k = 1; k >= 0; --k) {
    const Half& h = g.half[k];
    if (!h.frames) continue;
    const double n = double(h.frames), s = double(h.ns) * 1e-9;
    REXLOG_INFO("[wc14] frame thread priority {}: {:.0f} s, {} frames, {:.1f} fps, own time {:.2f} ms, median {:.1f}, p95 {:.1f}, "
                "p99 {:.1f} ms; over 20 / 33 / 50 ms: {:.2f} / {:.2f} / {:.2f} %; waits {}, woke late {}, lost the core after {} "
                "({:.0f} ms); audio: {:.2f} gaps every 10 s, {} blocks missing",
                k ? "RAISED" : "as before", s, h.frames, n / s, double(h.own_ns) * 1e-6 / n, h.Percentile(0.5), h.Percentile(0.95),
                h.Percentile(0.99), 100.0 * double(h.over20) / n, 100.0 * double(h.over33) / n, 100.0 * double(h.over50) / n, h.waits,
                h.woke_late, h.lost_core, double(h.late_ns) * 1e-6, double(h.gaps) * 10.0 / s, h.missing);
  }
  REXLOG_INFO("[wc14] frame thread priority: found lowered and raised again {} times so far", g.again);
}

// Between two counted stretches the audio's counters move without us.
void Forget() {
  g.last = 0;
  g.gaps = RexSwitchPerfRead(34);
  g.missing = RexSwitchPerfRead(25);
}
}  // namespace

extern "C" void Wc14FramePriorityTick(uint64_t now_ns, uint64_t own_ns, int cap) {
  CountFrame(now_ns, cap);
  static const int wanted = [] {
    const int v = REXCVAR_GET(wc14_frame_priority);
    return v >= 0x2C && v <= 0x3B ? v : 0;
  }();
  if (!wanted) return;
  static const uint64_t turn = uint64_t(REXCVAR_GET(wc14_frame_priority_ab_s)) * kSecond;
  const Handle self = threadGetCurHandle();
  if (g.thread != self) {  // the first call, or another thread makes the frames now
    g.thread = self;
    g.own = -1;
    g.on = true;
    Set(wanted);
    Forget();
    g.settle = now_ns + kSecond;
    REXLOG_INFO("[wc14] the frame thread at priority 0x{:X} (it was 0x{:X}){}", wanted, g.own, turn ? ", in turns with its own" : "");
    return;
  }
  // The game may set this thread's priority at any time, and with it always on nothing else would raise it again (in run
  // 55 each turn did). One system call a frame.
  if (g.on) {
    s32 now = 0;
    if (R_SUCCEEDED(svcGetThreadPriority(&now, CUR_THREAD_HANDLE)) && now > wanted) {
      ++g.again;
      Set(wanted);
    }
  }
  if (cap != 60) {
    Forget();
    g.settle = now_ns + kSecond;
    return;
  }
  if (now_ns < g.settle) return Forget();
  Half& h = g.half[g.on];
  if (g.last) {
    const uint64_t ns = now_ns - g.last;
    if (ns < kSecond / 2) {  // longer: a load
      ++h.frames;
      h.ns += ns;
      h.own_ns += own_ns;
      h.over20 += ns > 20'000'000;
      h.over33 += ns > 33'400'000;
      h.over50 += ns > 50'000'000;
      ++h.bins[std::min<uint64_t>(ns / 500'000, kBins - 1)];
      g.played += ns;
    }
    const uint64_t gaps = RexSwitchPerfRead(34), missing = RexSwitchPerfRead(25);
    h.gaps += gaps - g.gaps;
    h.missing += missing - g.missing;
    g.gaps = gaps;
    g.missing = missing;
  }
  g.last = now_ns;
  if (g.played < (turn ? turn : 30 * kSecond)) return;
  g.played = 0;
  if (!turn) return Report();
  g.on = !g.on;
  Set(wanted);
  Forget();
  g.settle = now_ns + kSecond;
  if (++g.halves % 2 == 0) Report();
}

extern "C" void Wc14FramePriorityWake(int64_t woke_ns, int64_t back_ns) {
  if (!g.last || g.thread != threadGetCurHandle()) return;
  Half& h = g.half[g.on];
  ++h.waits;
  if (back_ns <= 2'000'000) return;
  ++(woke_ns > 2'000'000 ? h.woke_late : h.lost_core);
  h.late_ns += uint64_t(back_ns);
}
#else
extern "C" void Wc14FramePriorityTick(uint64_t now_ns, uint64_t, int cap) { CountFrame(now_ns, cap); }
extern "C" void Wc14FramePriorityWake(int64_t, int64_t) {}
#endif
