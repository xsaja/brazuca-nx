// wc14-nx (2026-12-24, console run 56; docs/wc14-notes.md): how fast the match itself runs, for the log and the panel; and the
// priority of the thread that calculates it, with its own test.
//
// The game calculates the match in fixed steps, 30 a second by its own settings (product.ini, AI_RUN_AT_30HZ), and draws 60
// images a second between them. A step still at work when the next is due makes the game drop that one: the match then goes
// slower than real time with the picture still at 60 fps, the slow motion of run 56. No frame rate shows it.
//
// sub_8236F1C0 is the step's handler, on the game's main thread. r6: the message (byte 0: 0 for a step); r3 + 24: the game
// object, with the match's time in 1/60 s as doubles at +3440 (all of it) and +3448 (only while it is being played), and the
// scoreboard's seconds of the half at +4440. The original runs unchanged; nothing of the game's is written.
//
// wc14_match_priority: of a step's 41 ms in run 56 the thread was ready for 10 with no core free. At 0x3A, a step above the
// workers like the frame thread, it has one at once; but the workers it waits for then get less. A model of the kernel's
// scheduler (out/t/sched57.py) gives it 0 to 1.4 steps a second more, so a session answers it: wc14_match_priority_ab_s
// seconds of play with it, as many without, in turns; steps, frames and audio of each half are added up apart. (Run 32 had this
// thread raised all the time, 53 fps and the sound late: before the sound's fixes.)
#include "wc14_job_trace.h"
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>

#include "wc14_frame_priority.h"
#include "wc14_match_speed.h"

REXCVAR_DEFINE_INT32(wc14_match_priority, 0, "wc14-nx/Pacing",
                     "The Switch priority of the thread that calculates the match, while it does (58 = 0x3A: ahead of the game's "
                     "workers). 0: as the game sets it")
    .range(0, 0x3B)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_match_priority_ab_s, 0, "wc14-nx/Pacing",
                     "wc14_match_priority on and off in turns of this many seconds of play, each half measured (a test). 0: always on")
    .range(0, 600)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

// wc14-nx (2026-12-25, run 59): the front end's thread (sub_8235E180: a loop on its own clock, which nobody waits for in run 57's
// stacks) takes 8.5 points of the three cores the match fills, and core 3 has 16 idle.
REXCVAR_DEFINE_BOOL(wc14_front_end_core3, false, "wc14-nx/Pacing",
                    "Switch: while the match is calculated the front end's thread (the score, the messages) runs on core 3, after the "
                    "sound decoder and the renderer's stage; on any core while core 3 is full")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_front_end_core3_ab_s, 0, "wc14-nx/Pacing",
                     "wc14_front_end_core3 on and off in turns of this many seconds of play, each half measured (a test; "
                     "wc14_match_priority stays on). 0: always on")
    .range(0, 600)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_INT32(wc14_core_balance_ab_s, 0, "wc14-nx/Pacing",
                     "wc14_core_balance on and off in turns of this many seconds of play, each half measured (a test; "
                     "wc14_match_priority stays on). 0: always on")
    .range(0, 600)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

#if defined(__SWITCH__)
#include <switch.h>

extern "C" uint64_t RexSwitchPerfRead(unsigned id);  // sdk switch_perf.cpp: a counter's total since the start
extern "C" unsigned RexSwitchSystemCoreThread(void);
extern "C" void RexSwitchNoteSystemCoreThread(unsigned handle);
extern "C" bool RexSwitchShareSystemCoreOf(unsigned handle, unsigned mask);  // sdk threading_switch.cpp
extern "C" bool RexSwitchCoreIdleSample(int core, unsigned long long* idle_ticks, unsigned long long* at_ticks);
#endif

REX_EXTERN(__imp__sub_8236F1C0);
REX_EXTERN(__imp__sub_8235E180);

namespace {
constexpr uint64_t kSecond = 1'000'000'000ull;

struct Window {
  uint64_t ns = 0, wall = 0, core = 0, longest = 0;  // ns: from start to start
  uint32_t steps = 0, over = 0;

  double Rate() const { return double(steps) * 1e9 / double(ns); }
  double StepMs() const { return double(wall) * 1e-6 / double(steps); }
  double CoreMs() const { return double(core) * 1e-6 / double(steps); }
};

// A stretch of play, with what the frame thread and the audio counted in it.
struct Half {
  Window play;
  uint64_t frames = 0, frames_ns = 0, over20 = 0, over33 = 0, gaps = 0, missing = 0;

  void Add(const Half& o) {
    play.ns += o.play.ns, play.wall += o.play.wall, play.core += o.play.core, play.longest = std::max(play.longest, o.play.longest);
    play.steps += o.play.steps, play.over += o.play.over;
    frames += o.frames, frames_ns += o.frames_ns, over20 += o.over20, over33 += o.over33, gaps += o.gaps, missing += o.missing;
  }
};
struct Counters {  // all of it since the start
  Wc14FrameTotals frames = {};
  uint64_t gaps = 0, missing = 0;
};

// All of it is the main thread's own.
struct State {
  uint64_t start = 0, wall = 0, core = 0;  // the previous step
  bool played = false;                     // and whether the match was being played in it
  Window second, play;
  bool second_played = true;
  double slowest = 0.0;

  Half now, half[2];  // this turn; the others added up, [1]: with the priority
  Counters last;
  uint64_t settle = 0;  // nothing is counted until then
  uint32_t turns = 0;
  int own = -1;     // the priority to put back; -1: not raised
  bool on = false;  // this turn is a raised one
};
State g;
std::atomic<uint32_t> g_raised{0};  // the main thread's handle while it is raised

std::atomic<uint64_t> g_busy_until{0};     // ns; wc14_core_balance.cpp
std::atomic<bool> g_balance_turn{true};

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

// ---- the priority

int Wanted() {
  static const int wanted = [] {
    const int v = REXCVAR_GET(wc14_match_priority);
    return v >= 0x2C && v <= 0x3B ? v : 0;
  }();
  return wanted;
}

// Raised, or its own again. At every step: the game may set this thread's priority at any time.
void Raise([[maybe_unused]] bool on) {
#if defined(__SWITCH__)
  if (!on && g.own < 0) return;
  s32 now = 0;
  if (R_FAILED(svcGetThreadPriority(&now, CUR_THREAD_HANDLE))) return;
  if (!on) {
    if (now == Wanted()) svcSetThreadPriority(CUR_THREAD_HANDLE, u32(g.own));  // else the game has changed it since
    g.own = -1;
  } else if (now > Wanted() && R_SUCCEEDED(svcSetThreadPriority(CUR_THREAD_HANDLE, u32(Wanted())))) {
    g.own = now;
  }
  g_raised.store(g.own >= 0 ? threadGetCurHandle() : 0, std::memory_order_relaxed);
#endif
}

// ---- the front end's thread

std::atomic<uint32_t> g_front_end{0};  // its handle; 0: not started

bool BalanceTurns() { return REXCVAR_GET(wc14_core_balance_ab_s) > 0; }
bool FrontEndTurns() { return !BalanceTurns() && REXCVAR_GET(wc14_front_end_core3) && REXCVAR_GET(wc14_front_end_core3_ab_s) > 0; }

// Every second of the match, from its thread. heavy: the match is being played (a step of a cutscene or a menu is under 15 ms on a
// core, one of play over 20) and the cores are full.
void FrontEnd([[maybe_unused]] bool heavy) {
#if defined(__SWITCH__)
  static uint32_t moved = 0;  // the thread that has core 3 in its mask
  static const bool wanted = REXCVAR_GET(wc14_front_end_core3);
  const uint32_t thread = g_front_end.load(std::memory_order_acquire);
  if (!wanted || !thread) return;
  if (heavy) {
    const unsigned noted = RexSwitchSystemCoreThread();  // the one that leaves core 3 to an overlay stays the one it was
    // Alone there, not with core 3 preferred among four: the kernel leaves a thread where an idle core took it, and in run 60 some 7 of
    // its 10.4 points stayed on the match's cores (core 3's idle time fell by 2.4). A second with core 3 all but full (under 2 % idle): the four
    // cores for five seconds, so the score does not wait.
    static unsigned long long idle0 = 0, at0 = 0;
    static uint32_t shared = 0, alone_s = 0, shared_s = 0;
    unsigned long long idle = 0, at = 0;
    if (RexSwitchCoreIdleSample(3, &idle, &at) && at > at0) {
      if (at0 && double(idle - idle0) < 0.02 * double(at - at0)) shared = 5;
      idle0 = idle, at0 = at;
    }
    const bool ok = RexSwitchShareSystemCoreOf(thread, shared ? 0xF : 0x8);
    ++(shared ? shared_s : alone_s);
    if (shared) --shared;
    if ((alone_s + shared_s) % 60 == 0) REXLOG_INFO("[wc14] the front end's thread: {} s alone on core 3, {} s on the four", alone_s, shared_s);
    if (ok) RexSwitchNoteSystemCoreThread(noted);
    static bool told = false;
    if (!told) REXLOG_INFO("[wc14] the front end's thread to core 3 during the match: {}", ok ? "done" : "REFUSED");
    told = true;
    if (ok) moved = thread;
  } else if (moved == thread) {
    (void)svcSetThreadCoreMask(thread, -1, 0x7);
    moved = 0;
  }
#endif
}

void Line(const char* what, const Half& h) {
  const Window& p = h.play;
  if (!p.steps) return;
  const double frames = double(std::max<uint64_t>(h.frames, 1)), s = double(p.ns) * 1e-9;
  REXLOG_INFO("[wc14] {}: {:.0f} s of play, {:.2f} steps a second of 30 ({:.1f} %); a step {:.1f} ms, {:.1f} of them on a "
              "core, longest {:.0f}, {:.0f} % over 33 ms; {:.1f} fps, {:.2f} / {:.2f} % of the frames over 20 / 33 ms; audio: {:.2f} gaps every "
              "10 s, {} blocks missing",
              what, s, p.Rate(), p.Rate() * 100.0 / 30.0, p.StepMs(), p.CoreMs(), double(p.longest) * 1e-6, 100.0 * p.over / p.steps,
              h.frames_ns ? double(h.frames) * 1e9 / double(h.frames_ns) : 0.0, 100.0 * double(h.over20) / frames,
              100.0 * double(h.over33) / frames, double(h.gaps) * 10.0 / s, h.missing);
}

// What this session compares, in turns: one thing at a time.
struct Test {
  const char *on, *off, *all_on, *all_off;  // the log's words
  int32_t turn_s;
};
enum { kOfPriority, kOfFrontEnd, kOfBalance };
const Test& Tested() {
  static const Test test[] = {
      {"match thread priority, this turn RAISED", "match thread priority, this turn as before", "match thread priority, all RAISED",
       "match thread priority, all as before", REXCVAR_GET(wc14_match_priority_ab_s)},
      {"front end on CORE 3, this turn", "front end as before, this turn", "front end on CORE 3, all", "front end as before, all",
       REXCVAR_GET(wc14_front_end_core3_ab_s)},
      {"core BALANCE, this turn", "without the balance, this turn", "core BALANCE, all", "without the balance, all",
       REXCVAR_GET(wc14_core_balance_ab_s)}};
  static const Test& which = test[BalanceTurns() ? kOfBalance : FrontEndTurns() ? kOfFrontEnd : kOfPriority];
  return which;
}

// At a step's start. counted: from the previous one's start, if the match was being played in it; else 0.
void Priority(uint64_t now, uint64_t counted) {
  if (!Wanted()) return;
  static const Test& test = Tested();
  static const bool other = BalanceTurns() || FrontEndTurns();  // the priority is not what is tested
  static const uint64_t turn = uint64_t(test.turn_s) * kSecond;
  Counters c;
  c.frames = Wc14FramesSoFar();
#if defined(__SWITCH__)
  c.gaps = RexSwitchPerfRead(34);
  c.missing = RexSwitchPerfRead(25);
#endif
  if (counted && now >= g.settle) {
    Add(g.now.play, counted);
    g.now.frames += c.frames.frames - g.last.frames.frames;
    g.now.frames_ns += c.frames.ns - g.last.frames.ns;
    g.now.over20 += c.frames.over20 - g.last.frames.over20;
    g.now.over33 += c.frames.over33 - g.last.frames.over33;
    g.now.gaps += c.gaps - g.last.gaps;
    g.now.missing += c.missing - g.last.missing;
  }
  g.last = c;
  if (!g.turns) {  // the first step of the session
    g.turns = 1;
    g.on = true;
    g.settle = now + kSecond;
  } else if (g.now.play.ns >= (turn ? turn : 60 * kSecond)) {
    Line(g.on ? test.on : test.off, g.now);
    g.half[g.on].Add(g.now);
    g.now = {};
    if (turn) {
      g.on = !g.on;
      g.settle = now + kSecond;
    }
    if (++g.turns % 2 || !turn) {
      Line(test.all_on, g.half[1]);
      Line(test.all_off, g.half[0]);
    }
  }
  g_balance_turn.store(g.on || !BalanceTurns(), std::memory_order_relaxed);
  Raise(g.on || other);
}

// ---- the speed

// The previous step, now that the next one starts.
void Count(uint64_t now, uint32_t clock) {
  const uint64_t interval = now - g.start;
  const bool first = !g.start || interval > kSecond / 2;  // the first one, or a load in between
  Priority(now, first || !g.played ? 0 : interval);
  if (first) {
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
    const bool heavy = g.second_played && g.second.CoreMs() > 17.0;
    g_busy_until.store(heavy ? now + kSecond * 3 / 2 : 0, std::memory_order_relaxed);
    FrontEnd(heavy && (g.on || !FrontEndTurns()));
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
  Wc14JobTrace(5, 0);
  __imp__sub_8236F1C0(ctx, base);
  Wc14JobTrace(6, 0);
  g.core = CoreNs() - core;
  g.wall = NowNs() - now;
  g.start = now;
  g.played = LoadU64(base, game + 3448) != played;
}

REX_HOOK_RAW(sub_8235E180) {
#if defined(__SWITCH__)
  g_front_end.store(threadGetCurHandle(), std::memory_order_release);
#endif
  __imp__sub_8235E180(ctx, base);  // the thread's life
  g_front_end.store(0, std::memory_order_release);
}

bool Wc14MatchSpeed(Wc14MatchSpeedNow& out) {
  const uint64_t at = g_at.load(std::memory_order_relaxed);
  if (!at || NowNs() - at > 3 * kSecond) return false;
  out.steps = g_steps.load(std::memory_order_relaxed);
  out.step_ms = g_step_ms.load(std::memory_order_relaxed);
  out.core_ms = g_core_ms.load(std::memory_order_relaxed);
  out.raised = g_raised.load(std::memory_order_relaxed) != 0;
  return true;
}

bool Wc14MatchBusy() { return g_balance_turn.load(std::memory_order_relaxed) && NowNs() < g_busy_until.load(std::memory_order_relaxed); }

extern "C" bool Wc14MatchPriorityOn() {
#if defined(__SWITCH__)
  const uint32_t raised = g_raised.load(std::memory_order_relaxed);
  if (!raised || raised != threadGetCurHandle()) return false;
  if (NowNs() - g.start < kSecond) return true;
  Raise(false);  // the next step raises it again
#endif
  return false;
}
