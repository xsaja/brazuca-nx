// wc14-nx (2026-12-27; docs/wc14-notes.md, "Run 67 on the console"): what a step of the match is made of, for the model of the cores
// (out/t/sched68.py). A diagnostic of the PC build, off: with WC14_JOB_TRACE=<file>:<second> in the environment it writes when each
// job starts and ends, when a thread waits for one, and when a step starts and ends, from that second of the run on.
#if !defined(__SWITCH__)
#include "wc14_job_trace.h"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace {
struct Event { uint64_t ns; uint32_t kind_thread, what; };  // kind in the top byte
constexpr size_t kMost = 6'000'000;
std::vector<Event> g_events;
std::atomic<size_t> g_at{0};
std::atomic<uint32_t> g_threads{0};
std::string g_path;
int64_t g_from = -1;
const auto g_zero = std::chrono::steady_clock::now();
const bool g_on = [] {
  const char* v = std::getenv("WC14_JOB_TRACE");
  const char* c = v ? std::strrchr(v, ':') : nullptr;
  if (!c) return false;
  g_path.assign(v, c);
  g_from = std::atoll(c + 1) * 1'000'000'000;
  g_events.resize(kMost);
  return true;
}();
}  // namespace

// The kinds 3 and 4 want two calls put by hand into app/generated/hot/n_823FE2A0.h (the copy of the wait: it has the symbol, no hook can).
extern "C" void Wc14JobTrace(uint32_t kind, uint32_t what) {
  if (!g_on) return;
  const int64_t ns = std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - g_zero).count();
  if (ns < g_from) return;
  thread_local const uint32_t me = g_threads.fetch_add(1) + 1;
  const size_t i = g_at.fetch_add(1, std::memory_order_relaxed);
  if (i < kMost) g_events[i] = {uint64_t(ns), kind << 24 | me, what};
  if (i == kMost - 64) {  // the last few may still be on their way: the reader drops the tail
    if (std::FILE* f = std::fopen(g_path.c_str(), "wb")) {
      std::fwrite(g_events.data(), sizeof(Event), kMost - 4096, f);
      std::fclose(f);
    }
  }
}

#endif
