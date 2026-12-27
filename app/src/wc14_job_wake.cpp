// wc14-nx (2026-12-25; docs/wc14-notes.md, "The 7 ms a step waits"): a job's end wakes who waits for it.
//
// The game's wait for a job (sub_823FE2A0) runs other jobs meanwhile and, with none left, asks again and again whether its own is done,
// with a yield between two looks. On the Switch those yields become sleeps of 100 us (switch_yield_backoff): run 62's match slept 23
// times a step, 2.5 ms of its 33.9. The SDK can end such a sleep at a word from the title (switch_yield_wake_on_progress,
// RexProgressBump: blur-nx's); here the title says it at each job's end. Nobody asleep: one atomic addition. The sleep's own
// 100 us stay as the limit, so a wake that gets lost costs what every wait costs without this. The order of the jobs, who runs
// them and what the waits return do not change.
#include "wc14_job_trace.h"

#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <atomic>
#include <cstdint>

REXCVAR_DEFINE_BOOL(wc14_job_wake, false, "wc14-nx/Pacing",
                    "The end of a job wakes the threads that wait for one, instead of their looking every 100 us. Needs "
                    "switch_yield_wake_on_progress")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REX_EXTERN(__imp__sub_823FD9B0);                                    // (context, job): runs a job and says that it is done
extern "C" void RexProgressBump();                                  // the SDK's threading_*.cpp
extern "C" void RexProgressCounts(uint64_t* woken, uint64_t* late);  // its sleeps ended by a bump, and by their time

REX_HOOK_RAW(sub_823FD9B0) {
  Wc14JobTrace(1, ctx.r4.u32);
  __imp__sub_823FD9B0(ctx, base);
  Wc14JobTrace(2, 0);
  static const bool wake = REXCVAR_GET(wc14_job_wake);
  if (!wake) return;
  RexProgressBump();  // the job's number has changed by now (sub_823FC110): who wakes finds it done
  static std::atomic<uint64_t> jobs{0};
  const uint64_t n = jobs.fetch_add(1, std::memory_order_relaxed) + 1;
  if (n >= 4096 && (n & (n - 1)) == 0) {
    uint64_t woken = 0, late = 0;
    RexProgressCounts(&woken, &late);
    REXLOG_INFO("[wc14] job wakes: {} jobs done; the waits' sleeps: {} ended by a job, {} by their time", n, woken, late);
  }
}
