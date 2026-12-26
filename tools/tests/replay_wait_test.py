#!/usr/bin/env python3
"""app/src/wc14_replay_wait.cpp (wc14-nx, 2026-12-25; run 61's hang) with the game's own job library, on the PC (guest_pair.py): the
generated wait, the lists, the running of a job and its end, as they are in app/generated.

1. Run 61's state: the job waited for on the pool's second list, other jobs around it and on the first one, and the only worker the one
   that waits. The original waits on (it is left after half a second); with the fix the job runs once, by the waiter, the other jobs
   stay where they were, the spare worker is back and the wait ends.
2. The job already done, or no job at all: at once, nothing run.
3. A worker of its own that takes jobs from both lists beside the waiter, many times: every job runs exactly once.
Run: py -E tools/tests/replay_wait_test.py
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

old = 'std::printf("an indirect call to %08X\\n", to); std::exit(5);'
assert old in gp.PRELUDE
gp.PRELUDE = gp.PRELUDE.replace('namespace rex::runtime { void (*Resolve', 'static void TheJob(PPCContext&, unsigned char*);\nnamespace rex::runtime { void (*Resolve') \
    .replace(old, 'if (to == 0x825A1F68) return TheJob; ' + old)

MAIN = r'''
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <atomic>
#include <chrono>
#include <thread>
#undef REXCVAR_DEFINE_BOOL
#undef REXCVAR_GET
#undef REXLOG_INFO
struct Fake { template <class T> Fake lifecycle(T) { return {}; } };
static bool g_help = true;
#define REXCVAR_DEFINE_BOOL(name, ...) static auto fake_##name = Fake{}
#define REXCVAR_GET(name) g_help
#define REXLOG_INFO(...) (void)0
#define sub_825A0210 hook_825A0210  // the generated one is in this program too
#include "wc14_replay_wait.cpp"

extern "C" void rex_spin_hint(void) noexcept { std::this_thread::yield(); }
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x80000u;
constexpr uint32_t kPool = kAt + 0x1000, kCtx = kAt + 0x4000, kJobs = kAt + 0x8000, kSelf = kAt + 0x20000, kSp = kAt + 0x40000, kSp2 = kAt + 0x60000;
static std::atomic<uint32_t> g_ran[4096];
static std::atomic<uint32_t> g_wrong;
static void TheJob(PPCContext& c, unsigned char*) { ++g_ran[c.r3.u32 & 4095]; if (c.r1.u32 & 15) ++g_wrong; }
static uint32_t Job(uint32_t k) { return kJobs + 0x80 * k; }
static void Make(uint32_t k, uint32_t number, uint32_t mark) {
  const uint32_t j = Job(k);
  std::memset(M(j), 0, 0x80);
  W(j, number), W(j + 8, number), W(j + 16, kPool), W(j + 24, 0x825A1F68), W(j + 44, mark), W(j + 32, 1);
}
static void Pool(uint32_t spares) {
  std::memset(M(kPool), 0, 0x2000);
  W(kPool + 2840, 0x40);                       // where a spare worker's link is
  for (uint32_t i = 0; i < spares; ++i) { std::memset(M(kCtx + 0x100 * i), 0, 0x100); W(kCtx + 0x100 * i + 0x40, L(kPool + 2560)); W(kPool + 2560, kCtx + 0x100 * i); }
  W(kPool + 1408 + 280, kLink);                 // the same of a job
}
static void Put(uint32_t list, std::initializer_list<uint32_t> jobs) {
  uint32_t* const last = nullptr; (void)last;
  uint32_t at = 0;
  for (uint32_t k : jobs) { at ? W(Job(at - 1) + kLink, Job(k)) : W(kPool + list, Job(k)); at = k + 1; }
}
static std::vector<uint32_t> List(uint32_t at) { std::vector<uint32_t> v; for (uint32_t j = L(at); j && v.size() < 99; j = L(j + kLink)) v.push_back((j - kJobs) / 0x80); return v; }
static bool Is(uint32_t at, std::vector<uint32_t> v) { return List(at) == v; }
static int bad;
static void Check(const char* what, bool ok) { std::printf("%s%s\n", ok ? "ok    " : "WRONG ", what); bad += !ok; }
static void Wait(PPCContext& c, uint32_t sp) { c.r1.u64 = sp; c.r3.u64 = kSelf; sub_825A0210(c, g_base); }

int main() {
  if (!Memory(kAt, kSize)) return 1;
  static PPCContext c, d;
  const auto stuck = [&](uint32_t spares) {
    Pool(spares);
    for (uint32_t k = 0; k < 6; ++k) Make(k, 0x3C8 + 2 * k, k), g_ran[k] = 0;
    Put(640, {0, 1}); Put(1024, {2, 3, 4});
    W(kSelf + 64, Job(3)), W(kSelf + 68, L(Job(3)));
  };
  stuck(2);
  Wait(c, kSp);
  Check("run 61's state: the wait ends", true);
  Check("  its job ran once, no other", g_ran[3] == 1 && !g_ran[0] && !g_ran[1] && !g_ran[2] && !g_ran[4]);
  Check("  the job says that it is done, its place is free", L(Job(3)) != 0x3C8 + 6 && Is(kPool + 1408, {3}));
  Check("  the other jobs are where they were", Is(kPool + 640, {0, 1}) && Is(kPool + 1024, {2, 4}));
  Check("  the spare worker is back", L(kPool + 2560) && L(L(kPool + 2560) + 0x40) && !L(L(L(kPool + 2560) + 0x40) + 0x40) && L(kPool + 2848) == 0);
  Check("  the stack pointer is as it was", c.r1.u32 == kSp);
  Wait(c, kSp);
  Check("done already: nothing runs", g_ran[3] == 1);
  W(kSelf + 64, 0);
  Wait(c, kSp);
  Check("no job: nothing runs", g_ran[3] == 1);

  // a worker of the pool's own beside the waiter
  uint32_t helped = 0, rounds = 0;
  std::atomic<uint32_t> go{0}, over{0};
  std::atomic<bool> stop{false};
  Pool(4);
  std::thread worker([&] {
    d.r1.u64 = kSp2; d.r3.u64 = kPool; __imp__sub_823FBC48(d, g_base);
    const uint32_t me = d.r3.u32;
    while (!stop) {
      uint32_t j = 0;
      for (uint32_t list : {640u, 1024u}) if (!j) { d.r3.u64 = kPool + list; d.r4.u64 = kLink; __imp__sub_823FA5A0(d, g_base); j = d.r3.u32; }
      if (!j) { std::this_thread::yield(); continue; }
      const auto until = std::chrono::steady_clock::now() + std::chrono::microseconds((j >> 7) % 5 * 700);
      while (std::chrono::steady_clock::now() < until) std::this_thread::yield();
      d.r3.u64 = me; d.r4.u64 = j; __imp__sub_823FD9B0(d, g_base);
    }
  });
  const auto t = std::chrono::steady_clock::now();
  uint64_t wrong = 0;
  while (std::chrono::steady_clock::now() - t < std::chrono::seconds(12)) {
    const uint32_t n = 3 + R(20);
    for (uint32_t k = 0; k < n; ++k) Make(k, 0x1000 + 2 * (++rounds), k), g_ran[k] = 0;
    const uint32_t mine = R(n);
    W(kSelf + 64, Job(mine)), W(kSelf + 68, L(Job(mine)));
    for (uint32_t k = 0; k < n; ++k) { c.r1.u64 = kSp; c.r3.u64 = kPool + (k == mine || R(2) ? 1024 : 640); c.r4.u64 = Job(k); c.r5.u64 = kLink; __imp__sub_823FA580(c, g_base); }
    Wait(c, kSp);
    wrong += g_ran[mine] != 1;
    const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(2);
    for (;;) {
      uint32_t all = 0; for (uint32_t k = 0; k < n; ++k) all += g_ran[k] != 0 && L(Job(k)) == 0 + L(Job(k));
      uint32_t freed = uint32_t(List(kPool + 1408).size());
      if (freed >= n) break;
      if (std::chrono::steady_clock::now() > end) { ++wrong; break; }
      std::this_thread::yield();
    }
    for (uint32_t k = 0; k < n; ++k) wrong += g_ran[k] != 1;
    wrong += L(kPool + 640) || L(kPool + 1024);
    W(kPool + 1408, 0), W(kPool + 1408 + 288, 0);
    ++helped;
  }
  stop = true; worker.join();
  std::printf("%u rounds beside a worker, %llu wrong\n", helped, (unsigned long long)wrong);
  Check("beside a worker every job runs once", !wrong && !g_wrong && helped > 200);

  // the original in the same state: still waiting after half a second (its thread is left behind)
  stuck(2);
  static std::atomic<bool> back{false};
  std::thread([&] { static PPCContext e; e.r1.u64 = kSp2; e.r3.u64 = kSelf; __imp__sub_825A0210(e, g_base); back = true; }).detach();
  std::this_thread::sleep_for(std::chrono::milliseconds(500));
  Check("the original in run 61's state waits for ever", !back && !g_ran[3]);
  std::fflush(stdout);
  std::_Exit(bad != 0);
}
'''
if __name__ == '__main__':
    want = ['825A0210', '823FA580', '823FA5A0', '823FBC48', '823FD018', '823FD9B0', '823FC528']
    have, lost = gp.originals(want, cut=sys.argv[1].split(',') if len(sys.argv) > 1 else ('8246FF00', '8246FE80', '8246C818', '82432280'))
    print(len(have), 'functions; without a definition:', sorted(lost))
    rc, text = gp.run(MAIN, have, lost, 1, [])
    print(text)
    sys.exit(rc)
