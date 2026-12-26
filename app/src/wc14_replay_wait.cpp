// wc14-nx (2026-12-25, console run 61; docs/wc14-notes.md, "Run 61 on the console"): the replay recorder waiting for a job that only it can do.
//
// The replay's frames are packed by the game's job pool 1, which has one worker. The job that records a frame (sub_825A1F80) first waits
// for the packing of the frame before (sub_825A0210: the job "ReplayDeltaCompress", its handle at the recorder's +60). That one sits on
// the pool's second list, which the worker looks at only when the first list is empty. With the first list never empty between two
// frames, the worker takes the second frame's job first, and waits for a job that nobody but itself would ever run. The frame thread
// and the match wait for the pool's other jobs: no picture any more, the sound goes on.
//
// So who waits here for longer than kPatience runs that very job itself, the way the job library does when it runs a job at once
// (sub_823FD340 with the pool's +4001 set: a spare worker's context, sub_823FD9B0, the context back). Below that nothing changes.
#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <thread>

#include "wc14_replay_wait.h"

REXCVAR_DEFINE_BOOL(wc14_replay_wait_help, true, "wc14-nx/Fixes",
                    "A wait of the replay's recorder for its own last job runs that job when nobody takes it: the game's one worker for it "
                    "can be the one that waits (run 61's hang)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

REX_EXTERN(__imp__sub_825A0210);  // (recorder): waits for its last packing job
REX_EXTERN(sub_823FA580);         // (list, job, link's place): puts a job on a list
REX_EXTERN(sub_823FA5A0);         // (list, link's place): takes one off, 0 for none
REX_EXTERN(sub_823FBC48);         // (pool): a spare worker's context
REX_EXTERN(sub_823FC528);         // (a list's owner): wakes a worker if the list has something
REX_EXTERN(sub_823FD018);         // (pool, context): back
REX_EXTERN(sub_823FD9B0);         // (context, job): runs a job and says that it is done

namespace {
constexpr auto kPatience = std::chrono::milliseconds(2);
constexpr auto kPoll = std::chrono::microseconds(100);  // as the library's own wait
constexpr uint32_t kSecondList = 1024, kSecondOwner = 896, kLink = 40, kJobPool = 16;

uint32_t LoadU32(const uint8_t* base, uint32_t at) {
  uint32_t v;
  std::memcpy(&v, base + at, 4);
  return __builtin_bswap32(v);
}
}  // namespace

REX_HOOK_RAW(sub_825A0210) {
  static const bool help = REXCVAR_GET(wc14_replay_wait_help);
  const uint32_t self = ctx.r3.u32;
  const uint32_t job = LoadU32(base, self + 64), id = LoadU32(base, self + 68);
  // A job's first word is its number; another one: that job is done and its place free (sub_823FE2A0's own look).
  const auto done = [&] {
    const bool gone = __atomic_load_n(reinterpret_cast<const uint32_t*>(base + job), __ATOMIC_ACQUIRE) != __builtin_bswap32(id);
    return gone;
  };
  if (!help || !job || done()) {
    __imp__sub_825A0210(ctx, base);
    return;
  }
  auto next = std::chrono::steady_clock::now() + kPatience;
  while (!done()) {
    std::this_thread::sleep_for(kPoll);
    if (std::chrono::steady_clock::now() < next) continue;
    next = std::chrono::steady_clock::now() + kPatience;
    const uint32_t pool = LoadU32(base, job + kJobPool);
    if (!pool || done()) continue;
    const auto pop = [&]() -> uint32_t {
      ctx.r3.u64 = pool + kSecondList;
      ctx.r4.u64 = kLink;
      sub_823FA5A0(ctx, base);
      return ctx.r3.u32;
    };
    const auto push = [&](uint32_t node) {
      ctx.r3.u64 = pool + kSecondList;
      ctx.r4.u64 = node;
      ctx.r5.u64 = kLink;
      sub_823FA580(ctx, base);
    };
    const bool mine = wc14_replay_wait::Take(job, pop, push);
    ctx.r3.u64 = pool + kSecondOwner;  // a worker may have looked while the others were off the list
    sub_823FC528(ctx, base);
    if (!mine) continue;
    ctx.r3.u64 = pool;
    sub_823FBC48(ctx, base);
    const uint32_t worker = ctx.r3.u32;
    if (!worker) {
      push(job);
      continue;
    }
    ctx.r3.u64 = worker;
    ctx.r4.u64 = job;
    sub_823FD9B0(ctx, base);
    ctx.r3.u64 = pool;
    ctx.r4.u64 = worker;
    sub_823FD018(ctx, base);
    static std::atomic<uint32_t> times{0};
    const uint32_t n = times.fetch_add(1, std::memory_order_relaxed) + 1;
    if ((n & (n - 1)) == 0) REXLOG_INFO("[wc14] the replay's recorder ran the job it waited for itself (run 61's hang): {} times so far", n);
  }
  ctx.r3.u64 = self;
  __imp__sub_825A0210(ctx, base);
}
