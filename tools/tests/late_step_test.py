#!/usr/bin/env python3
"""app/src/wc14_late_step.cpp (wc14-nx, 2026-12-25) with the game's own clock and step queue, on the PC (guest_pair.py): the generated
sub_8235A278 (the input thread's clock), sub_8292E9B8 (writes in the queue) and sub_8292EF60 (takes out and makes the step, the queue's
lock held), an input thread and a main thread as the game has them; the step itself is a wait of a given length.

Two of these run side by side with the same steps, the game's clock and the one with the fix:
1. steps of 28 ms: both 30 a second. 2. steps of 33 ms on average, 5 of spread: how many each loses. 3. steps of 42 ms: no more than the
time allows. 4. a stop of a second (a load): at most one step more is made up. 5. no match: the game's own.
Run: py -E tools/tests/late_step_test.py   (about a minute)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

gp.PRELUDE = gp.PRELUDE.replace('@DECLS@', r'''
#include <chrono>
#undef REX_QUERY_TIMEBASE
static uint64_t Ticks() { return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()) / 20; }
#define REX_QUERY_TIMEBASE() Ticks()
static void TheStep(PPCContext&, unsigned char*);
static void Lock(uint32_t, bool);
static void Sleep1(PPCContext&, unsigned char*);
@DECLS@''')

MAIN = r'''
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <atomic>
#include <mutex>
#include <thread>
#undef REXCVAR_DEFINE_BOOL
#undef REXCVAR_GET
#undef REXLOG_INFO
struct Fake { template <class T> Fake lifecycle(T) { return {}; } };
#define REXCVAR_DEFINE_BOOL(name, ...) static auto fake_##name = Fake{}
#define REXCVAR_GET(name) true
#define REXLOG_INFO(...) (void)0
#define sub_8235A278 hook_8235A278  // the generated ones are in this program too
#define sub_8235E618 hook_8235E618
static void Life(PPCContext&, unsigned char*);
#define __imp__sub_8235E618 life_8235E618
extern "C" void life_8235E618(PPCContext& __restrict c, unsigned char* b) { Life(c, b); }
#include "wc14_late_step.cpp"
extern "C" __declspec(dllimport) unsigned __stdcall timeBeginPeriod(unsigned);
static std::atomic<bool> g_match{true};
bool Wc14MatchSpeed(Wc14MatchSpeedNow&) { return g_match; }

using Clock = std::chrono::steady_clock;
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x80000u, kUpdate = 0x83C95904u;
static double Ms() { return std::chrono::duration<double, std::milli>(Clock::now().time_since_epoch()).count(); }
static void Until(double ms) { while (Ms() < ms) { if (ms - Ms() > 2.0) std::this_thread::sleep_for(std::chrono::microseconds(500)); else std::this_thread::yield(); } }
struct Game {
  uint32_t input, queue, sp_in, sp_main, pads;
  bool fixed;
  std::recursive_mutex lock;
  std::atomic<bool> stop{false};
  std::vector<double> start;
  std::vector<float> length;
};
static Game g[2];
static thread_local Game* t_game;
static void Lock(uint32_t, bool in) { in ? t_game->lock.lock() : t_game->lock.unlock(); }
static void Sleep1(PPCContext& c, unsigned char*) { std::this_thread::sleep_for(std::chrono::microseconds(200)); }
static void TheStep(PPCContext& c, unsigned char* b) {  // in the place of sub_8240DC10: (queue, id, id, message, size)
  if (L(c.r4.u32) != L(kUpdate)) return;
  Game& q = *t_game;
  const size_t n = q.start.size();
  q.start.push_back(Ms());
  Until(q.start.back() + q.length[n % q.length.size()]);
}
// The input thread's own loop, as sub_8235E618: the clock, then the pads and every second time a step.
static void Life(PPCContext& c, unsigned char* b) {
  Game& q = *t_game;
  const uint32_t clock = c.r3.u32 + 96, message = q.sp_in + 0x800;
  for (uint32_t n = 1; !q.stop; ++n) {
    c.r3.u64 = clock;
    q.fixed ? hook_8235A278(c, b) : __imp__sub_8235A278(c, b);
    if (!c.r3.u32) continue;
    std::memset(M(message), 0, 64);
    c.r3.u64 = q.queue; c.r4.u64 = c.r5.u64 = 0x83C95918u; c.r6.u64 = message; c.r7.u64 = 48;
    __imp__sub_8292E9B8(c, b);
    if (n & 1) continue;
    M(message)[1] = 1;
    c.r3.u64 = q.queue; c.r4.u64 = c.r5.u64 = kUpdate; c.r6.u64 = message; c.r7.u64 = 2;
    __imp__sub_8292E9B8(c, b);
  }
}
static void Setup(int i, std::vector<float> length) {
  Game& q = g[i];
  const uint32_t at = kAt + 0x20000u * i;
  std::memset(M(at), 0, 0x20000);
  q.input = at, q.queue = at + 0x1000, q.sp_in = at + 0x8000, q.sp_main = at + 0x10000, q.fixed = i, q.stop = false, q.start.clear(), q.length = length;
  const uint32_t clock = q.input + 96;
  F(clock + 16, G(0x82000000u + 27844)), F(clock + 20, 1.0f), W(clock + 24, 1), W(clock + 28, 2);  // as sub_8235E4D8 sets it; +24: started
  StoreF64(g_base, clock, Ms()), StoreF64(g_base, clock + 8, Ms());
  W(q.queue + 176, 1);  // room for one
}
static int bad;
static void Check(const char* what, bool ok) { std::printf("%s%s\n", ok ? "ok    " : "WRONG ", what); bad += !ok; }
static double Rate(const Game& q) { return double(q.start.size() - 1) * 1000.0 / (q.start.back() - q.start.front()); }
static void Play(std::vector<float> length, double seconds) {
  std::vector<std::thread> t;
  for (int i = 0; i < 2; ++i) {
    Setup(i, length);
    t.emplace_back([i] { t_game = &g[i]; static thread_local PPCContext c; c.r1.u64 = g[i].sp_in; c.r3.u64 = g[i].input; i ? hook_8235E618(c, g_base) : Life(c, g_base); });
    t.emplace_back([i] { t_game = &g[i]; static thread_local PPCContext c; while (!g[i].stop) { c.r1.u64 = g[i].sp_main; c.r3.u64 = g[i].queue; __imp__sub_8292EF60(c, g_base); std::this_thread::sleep_for(std::chrono::milliseconds(1)); } });
  }
  std::this_thread::sleep_for(std::chrono::duration<double>(seconds));
  g[0].stop = g[1].stop = true;
  for (auto& x : t) x.join();
  std::printf("  the game's clock: %.2f steps a second; with the fix: %.2f\n", Rate(g[0]), Rate(g[1]));
}
int main() {
  timeBeginPeriod(1);
  if (!Memory(kAt, kSize)) return 1;
  W(0x83C90000u + 20400, 1);  // the clock's scale, set at its first use in the game: time base to ms (50 MHz here)
  StoreF64(g_base, 0x83C90000u + 20392, 1.0 / 50000.0);
  std::printf("a tick's length in the game: %.3f\n", G(0x82000000u + 27844));
  Play({28.0f}, 8);
  Check("steps of 28 ms: full speed, both", Rate(g[0]) > 29.7 && Rate(g[1]) > 29.7 && Rate(g[1]) < 30.3);
  std::normal_distribution<float> d(33.0f, 5.0f);
  std::vector<float> v; for (int i = 0; i < 1500; ++i) v.push_back(std::max(15.0f, d(rng)));
  Play(v, 24);
  Check("33 ms, 5 of spread: more steps with the fix, never over 30", Rate(g[1]) > Rate(g[0]) + 0.1 && Rate(g[1]) < 30.2);
  Play({42.0f}, 8);
  Check("steps of 42 ms: what the time allows, the fix no slower", Rate(g[1]) > Rate(g[0]) - 0.15 && Rate(g[1]) < 23.9);
  std::vector<float> stop(400, 20.0f); stop[60] = 1000.0f;
  Play(stop, 6);
  const auto after = [&](const Game& q) { int n = 0; for (size_t i = 62; i < 80 && q.start[i] - q.start[i - 1] < 30.0; ++i) ++n; return n; };
  std::printf("  after a stop of a second, steps closer than 30 ms: %d and %d\n", after(g[0]), after(g[1]));
  Check("a stop of a second: one step or two are made up, no more", after(g[1]) <= 2);
  g_match = false;
  Play(v, 8);
  Check("no match: the game's own", std::fabs(Rate(g[1]) - Rate(g[0])) < 0.25);
  std::fflush(stdout);
  std::_Exit(bad != 0);
}
'''
if __name__ == '__main__':
    want = ['8235A278', '8292E9B8', '8292EF60']
    have, lost = gp.originals(want, cut=('839E6300',))
    f = 'extern "C" REX_FUNC(__imp__%s) { %s; }\n'
    have['sub_8240DC10'] = f % ('sub_8240DC10', 'TheStep(ctx, base)')
    have['sub_823F6128'] = f % ('sub_823F6128', 'Sleep1(ctx, base)')
    for n, on in (('RtlEnterCriticalSection', 'true'), ('RtlLeaveCriticalSection', 'false')):
        have[n] = f % (n, 'Lock(ctx.r3.u32, %s)' % on)
        lost.discard(n)
    print(len(have), 'functions; without a definition:', sorted(lost))
    rc, text = gp.run(MAIN, have, lost, 1, ['-lwinmm'])
    print(text)
    sys.exit(rc)
