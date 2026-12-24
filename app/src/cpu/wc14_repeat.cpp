// wc14-nx (2026-12-23): the repeated-work census. How often the hot functions of the match are called again with the input they
// had a moment ago: work the port could keep instead of doing it twice. Which functions and what each reads:
// wc14_repeat_sites.inc (tools/repeat_sites.py, an estimate). Only counts; the game's state is not touched.
//
// Of every kPeriod calls a thread makes to a function, the first kWindow are looked at: a hash of the argument registers it
// reads and of the memory it loads through them (the first 512 bytes, in pieces of 16) goes into a set that lives for that window.
//   same      : the registers and the memory were seen in this window
//   same data : the memory and the plain registers were, through other pointers
//   in a row  : the call just before had the same data
// A repeat is a hint, not a proof: what the function reads through a second pointer is not in the hash.
// Off (the default), a call costs one load and a branch. wc14_repeat_census = true in the toml turns it on.
#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>
#include <rex/ppc/repeat_census.h>

REXCVAR_DEFINE_BOOL(wc14_repeat_census, false, "Banjo/Debug",
                    "Counts how often the match's hot functions are called again with the same input (3 % of the calls looked at); "
                    "a [repeat] report every 20 s in the log. For a test run")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

#if defined(__SWITCH__) && defined(__GNUC__) && !defined(__clang__)
#include <switch.h>

#include <atomic>
#include <cstdio>
#include <cstring>
#include <memory>

namespace {

struct Site {
  uint32_t address;
  uint8_t r, f, v;
  uint32_t pieces[8];
};
constexpr Site kSites[] = {
#include "wc14_repeat_sites.inc"
};
constexpr uint32_t kCount = sizeof(kSites) / sizeof(kSites[0]);
constexpr uint32_t kPeriod = 16384, kWindow = 512, kSlots = 1024;  // powers of two; a set at most half full

struct alignas(64) Total {
  std::atomic<uint32_t> looked{0}, same{0}, data{0}, row{0};
};
Total g_total[kCount];
std::atomic<uint64_t> g_calls[kCount];
std::atomic<uint32_t> g_on{0};  // 0: not asked yet, 1: off, 2: on
std::atomic<uint64_t> g_next_report{0};

struct Seen {
  uint32_t with[kSlots], data[kSlots];
  uint32_t last;
};
// A thread's own: made at its first call to a counted function, kept until the program ends (the game's threads live as long).
struct Mine {
  uint32_t calls[kCount] = {};
  std::unique_ptr<Seen> seen[kCount];
  uintptr_t good_from = 0, good_to = 0;  // the last readable stretch of memory asked for
};
thread_local Mine* t_mine = nullptr;

[[gnu::always_inline]] inline uint64_t Mix(uint64_t h, uint64_t x) {
  h ^= x;
  h *= 0x9E3779B97F4A7C15ull;
  return h ^ (h >> 29);
}

bool Readable(Mine& m, uintptr_t p) {
  if (p >= m.good_from && p < m.good_to) return true;
  MemoryInfo info;
  u32 page;
  if (R_FAILED(svcQueryMemory(&info, &page, p)) || !(info.perm & Perm_R)) return false;
  m.good_from = info.addr;
  m.good_to = info.addr + info.size;
  return true;
}

// true: it was there. 0 marks a free place.
bool Put(uint32_t* set, uint32_t h) {
  h |= 1u;
  for (uint32_t i = h >> 7;; ++i) {
    uint32_t& at = set[i & (kSlots - 1)];
    if (at == h) return true;
    if (at == 0) { at = h; return false; }
  }
}

void Report() {
  char line[900];
  int n = 0, in = 0;
  for (uint32_t i = 0; i < kCount; ++i) {
    const uint32_t looked = g_total[i].looked.exchange(0, std::memory_order_relaxed);
    const uint32_t same = g_total[i].same.exchange(0, std::memory_order_relaxed), data = g_total[i].data.exchange(0, std::memory_order_relaxed),
                   row = g_total[i].row.exchange(0, std::memory_order_relaxed);
    const uint64_t calls = g_calls[i].exchange(0, std::memory_order_relaxed);
    if (!looked) continue;
    n += std::snprintf(line + n, sizeof(line) - size_t(n), " | %08X %llu calls, %u looked at: same %.1f, same data %.1f, in a row %.1f", kSites[i].address,
                       static_cast<unsigned long long>(calls), looked, 100.0 * same / looked, 100.0 * data / looked, 100.0 * row / looked);
    if (++in == 6) {
      REXLOG_INFO("[repeat]{}", line);
      n = in = 0;
    }
  }
  if (in) REXLOG_INFO("[repeat]{}", line);
}

[[gnu::noinline]] void Look(Mine& m, uint32_t site, uint32_t nth, const PPCContext& ctx, const uint8_t* base) {
  const Site& s = kSites[site];
  if (!m.seen[site]) m.seen[site] = std::make_unique<Seen>();
  Seen& seen = *m.seen[site];
  if (nth == 0) {
    std::memset(&seen, 0, sizeof(seen));
    m.good_from = m.good_to = 0;
    g_calls[site].fetch_add(kPeriod, std::memory_order_relaxed);
  }
  const uint32_t r[8] = {ctx.r3.u32, ctx.r4.u32, ctx.r5.u32, ctx.r6.u32, ctx.r7.u32, ctx.r8.u32, ctx.r9.u32, ctx.r10.u32};
  uint64_t with = 1, data = 1;
  for (uint32_t k = 0; k < 8; ++k) {
    if (!(s.r >> k & 1)) continue;
    with = Mix(with, r[k] + (uint64_t(k) << 32));
    uint32_t pieces = s.pieces[k];
    // An address with memory to read: that memory. Anything else is a plain value.
    if (pieces && r[k] >= 0x10000u && r[k] < 0xE0000000u) {
      const uint8_t* const at = base + (r[k] & ~15u);
      while (pieces) {
        const uint32_t i = uint32_t(__builtin_ctz(pieces));
        pieces &= pieces - 1;
        const uint8_t* const p = at + 16 * i;
        if (!Readable(m, reinterpret_cast<uintptr_t>(p))) break;
        uint64_t w[2];
        std::memcpy(w, p, 16);
        data = Mix(Mix(data, w[0]), w[1]);
      }
      data = Mix(data, r[k] & 15u);
    } else {
      data = Mix(data, r[k] + (uint64_t(k) << 32));
    }
  }
  const uint64_t f[8] = {ctx.f1.u64, ctx.f2.u64, ctx.f3.u64, ctx.f4.u64, ctx.f5.u64, ctx.f6.u64, ctx.f7.u64, ctx.f8.u64};
  for (uint32_t k = 0; k < 8; ++k)
    if (s.f >> k & 1) data = Mix(data, f[k]);
  with = Mix(with, data);
  const uint32_t hd = uint32_t(data >> 32);
  Total& t = g_total[site];
  t.looked.fetch_add(1, std::memory_order_relaxed);
  if (Put(seen.with, uint32_t(with >> 32))) t.same.fetch_add(1, std::memory_order_relaxed);
  if (Put(seen.data, hd)) t.data.fetch_add(1, std::memory_order_relaxed);
  if (nth && seen.last == hd) t.row.fetch_add(1, std::memory_order_relaxed);
  seen.last = hd;
  if (nth == kWindow - 1) {
    const uint64_t now = armGetSystemTick();
    uint64_t next = g_next_report.load(std::memory_order_relaxed);
    if (now >= next && g_next_report.compare_exchange_strong(next, now + armNsToTicks(20'000'000'000ull)) && next) Report();
  }
}

}  // namespace

extern "C" uint64_t RexRepeatCall(uint32_t site, const PPCContext* ctx, const uint8_t* base) noexcept {
  const uint32_t on = g_on.load(std::memory_order_relaxed);
  if (on == 1) [[likely]] return 0;
  if (on == 0) {
    const bool wanted = REXCVAR_GET(wc14_repeat_census);
    g_on.store(wanted ? 2 : 1, std::memory_order_relaxed);
    REXLOG_INFO("[repeat] census of repeated work: {} ({} functions)", wanted ? "on" : "off", kCount);
    if (!wanted) return 0;
  }
  Mine* m = t_mine;
  if (!m) [[unlikely]] t_mine = m = new Mine();
  const uint32_t nth = m->calls[site]++ & (kPeriod - 1);
  if (nth < kWindow) [[unlikely]] Look(*m, site, nth, *ctx, base);
  return 0;
}
#endif
