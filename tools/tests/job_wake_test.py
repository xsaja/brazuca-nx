#!/usr/bin/env python3
"""app/src/wc14_job_wake.cpp (wc14-nx, 2026-12-25) on the PC: the game's own wait for a job (sub_823FE2A0) and end of a job
(sub_823FD9B0) as generated, with the SDK's Switch code for yields and wakes cut out of threading_posix.cpp (Windows' WaitOnAddress in
the place of svcWaitForAddress). A worker thread ends jobs at random times while another waits for them, with the sleep's limit at
2 ms so that a lost wake shows.

Every wait ends, and only after its job; every job runs once; with the key the waits end soon after the job, off as long after as before.
Run: py -E tools/tests/job_wake_test.py
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

old = 'std::printf("an indirect call to %08X\\n", to); std::exit(5);'
assert old in gp.PRELUDE
gp.PRELUDE = gp.PRELUDE.replace('namespace rex::runtime { void (*Resolve', 'static void TheJob(PPCContext&, unsigned char*);\nnamespace rex::runtime { void (*Resolve') \
    .replace(old, 'if (to == 0x825A1F68) return TheJob; ' + old)

T = open(gp.ROOT + '/sdk/src/core/threading_posix.cpp', encoding='utf-8').read().replace('\r\n', '\n')
a = T.index('namespace {\nstd::atomic<uint32_t> g_rex_progress{0};')
b = T.index('void MaybeYield() {')
SDK = T[a:T.index('namespace rex::thread {', a)] + T[b:T.index('\n}\n', b) + 3]
SDK = SDK.replace('defined(__SWITCH__)', '1')

MAIN = r'''
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <atomic>
#include <algorithm>
#include <chrono>
#include <ctime>
#include <thread>
#undef REXCVAR_DEFINE_BOOL
#undef REXCVAR_GET
#undef REXLOG_INFO
struct Fake { template <class T> Fake lifecycle(T) { return {}; } };
static bool wc14_job_wake, switch_yield_backoff = true, switch_yield_wake_on_progress;
static int switch_yield_spin = 0, switch_yield_spin_first = 4, switch_yield_backoff_after = 16, switch_yield_backoff_us = 2000;
static bool g_rex_yield_backoff_exempt = false;
#define REXCVAR_DEFINE_BOOL(name, ...) static auto fake_##name = Fake{}
#define REXCVAR_GET(name) name
#define REXLOG_INFO(...) (void)0
extern "C" __declspec(dllimport) int __stdcall WaitOnAddress(volatile void*, void*, size_t, unsigned long);
extern "C" __declspec(dllimport) void __stdcall WakeByAddressAll(void*);
static bool RexSwitchWaitIfEqual(volatile uint32_t* w, uint32_t v, int64_t ns) { return WaitOnAddress(w, &v, 4, (unsigned long)(ns / 1000000)); }
static void RexSwitchWakeAddress(volatile uint32_t* w, int32_t) { WakeByAddressAll((void*)w); }
static void sched_yield() { std::this_thread::yield(); }
#define nanosleep(t, r) std::this_thread::sleep_for(std::chrono::nanoseconds((t)->tv_nsec))
#define __sync_synchronize() std::atomic_thread_fence(std::memory_order_seq_cst)
@SDK@
extern "C" void TheYield() { MaybeYield(); }
#define sub_823FD9B0 hook_823FD9B0  // the generated one is in this program too
#include "wc14_job_wake.cpp"

extern "C" void rex_spin_hint(void) noexcept { std::this_thread::yield(); }
using Clock = std::chrono::steady_clock;
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x80000u;
constexpr uint32_t kPool = kAt + 0x1000, kCtx = kAt + 0x4000, kJobs = kAt + 0x8000, kHandle = kAt + 0x20000, kSp = kAt + 0x40000, kSp2 = kAt + 0x60000;
static std::atomic<uint32_t> g_ran[64];
static void TheJob(PPCContext& c, unsigned char*) { ++g_ran[c.r3.u32 & 63]; }
static uint32_t Job(uint32_t k) { return kJobs + 0x80 * k; }
static int bad;
static void Check(const char* what, bool ok) { std::printf("%s%s\n", ok ? "ok    " : "WRONG ", what); bad += !ok; }

int main() {
  if (!Memory(kAt, kSize)) return 1;
  wc14_job_wake = WAKE; switch_yield_wake_on_progress = WAKE;
  static PPCContext c, d;
  std::memset(M(kPool), 0, 0x2000); std::memset(M(kCtx), 0, 0x100);
  W(kPool + 1408 + 280, 40); W(kCtx + 4, kPool);
  std::atomic<uint32_t> job{0}; std::atomic<int64_t> ended{0}; std::atomic<bool> stop{false};
  std::thread worker([&] {
    d.r1.u64 = kSp2;
    while (!stop) {
      const uint32_t j = job.exchange(0);
      if (!j) { std::this_thread::yield(); continue; }
      const auto until = Clock::now() + std::chrono::microseconds((j >> 7) % 8 * 300);
      while (Clock::now() < until) std::this_thread::yield();
      d.r3.u64 = kCtx; d.r4.u64 = j; ended = -1;
      sub_823FD9B0(d, g_base);
      ended = Clock::now().time_since_epoch().count();
    }
  });
  std::vector<double> after; uint64_t early = 0, wrong = 0; uint32_t n = 0;
  const auto t = Clock::now();
  while (Clock::now() - t < std::chrono::seconds(10)) {
    const uint32_t k = R(40), j = Job(k), number = 0x1000 + 2 * ++n;
    W(kPool + 1408, 0), W(kPool + 1408 + 288, 0);
    std::memset(M(j), 0, 0x80);
    W(j, number), W(j + 8, number), W(j + 16, kPool), W(j + 24, 0x825A1F68), W(j + 44, k), W(j + 32, 1);
    g_ran[k] = 0; ended = 0;
    W(kHandle + 4, j), W(kHandle + 8, number);
    job = j;
    c.r1.u64 = kSp; c.r3.u64 = kHandle; c.r4.u64 = 0; c.r5.u64 = 0; c.r6.u64 = 0;
    __imp__sub_823FE2A0(c, g_base);
    const auto now = Clock::now().time_since_epoch().count();
    early += L(j) == number; wrong += g_ran[k] != 1 || c.r1.u32 != kSp;
    while (ended <= 0) std::this_thread::yield();
    after.push_back(std::max(0.0, double(now - ended) / 1000.0));
    wrong += g_ran[k] != 1;
  }
  stop = true; worker.join();
  uint64_t woken, late; RexProgressCounts(&woken, &late);
  std::sort(after.begin(), after.end());
  double sum = 0; for (double x : after) sum += x;
  std::printf("%s: %u waits; %.0f us after the job's end on average, median %.0f, p99 %.0f; sleeps ended by a job %llu, by time %llu\n", WAKE ? "with it" : "without",
              n, sum / n, after[n / 2], after[n * 99 / 100], (unsigned long long)woken, (unsigned long long)late);
  Check("every wait ends after its job, every job once", !early && !wrong && n > 500);
  if (WAKE) Check("the waits end with the job, not with their time", sum / n < 150 && woken > n / 2);
  else Check("the key off: no sleep on the word", !woken && !late);
  return bad != 0;
}
'''.replace('@SDK@', SDK)
if __name__ == '__main__':
    import concurrent.futures as cf
    have, lost = gp.originals(['823FE2A0', '823FD9B0'], cut=('8246FF00', '8246FE80', '8246C818', '82432280', '823F6128', '823FDDF0'))
    have['sub_823F6128'] = 'extern "C" void TheYield();\nextern "C" REX_FUNC(__imp__sub_823F6128) { TheYield(); }\n'
    print(len(have), 'functions; without a definition:', sorted(lost))
    with cf.ThreadPoolExecutor(2) as ex:
        R = list(ex.map(lambda w: gp.run(MAIN.replace('WAKE', w), have, lost, 1, ['-lsynchronization']), ('true', 'false')))
    for rc, text in R:
        print(text)
    sys.exit(max(abs(rc) for rc, _ in R))
