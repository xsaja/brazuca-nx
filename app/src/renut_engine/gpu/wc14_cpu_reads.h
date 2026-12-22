// wc14-nx (2026-12-13, from Street12-NX v0.91.0's street12_cpu_reads.h, GPL-3.0; FIFA Street 2012 on the same EA
// engine): which textures the game resolves into (D3DDevice_Resolve, the game thread; the render thread as it runs
// them) and which of them its CPU then locks to read (LockResource). Renut keeps resolves on the GPU, so a CPU read of a
// resolve destination reads whatever guest memory held: FIFA renders the venue's light probes at match load, resolves
// them down a k_8_8_8_8 chain, locks each level and builds the stadium's BC3 light map from the bytes (black without
// them: the ninth Switch run's black pitch and stands). Cheap: one table insert a resolve, one lookup a texture lock.
#pragma once

#include <atomic>
#include <chrono>
#include <cstdint>

namespace wc14::cpu_reads {

struct ResolveEntry {
  std::atomic<uint32_t> texture{0};
  std::atomic<uint32_t> resolves{0};          // asked for by the game thread
  std::atomic<uint64_t> last_us{0};
  std::atomic<uint32_t> locks_logged{0};
  std::atomic<uint32_t> written_resolves{0};  // the executed count its last write-back covered
  // Resolves the render thread has run (NoteResolveExecuted). A CPU read between the ask and the run would copy the old
  // image and mark the new resolve written (Street12-NX's stale probe records): the write-back compares this count, on
  // the render thread, after every job queued before the lock.
  std::atomic<uint32_t> executed_resolves{0};
};
constexpr uint32_t kSlots = 4096;
inline ResolveEntry g_entries[kSlots];

inline uint64_t NowUs() {
  return uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(
                      std::chrono::steady_clock::now().time_since_epoch())
                      .count());
}

inline ResolveEntry *Find(uint32_t texture, bool insert) {
  if (!texture)
    return nullptr;
  uint32_t h = (texture >> 4) * 0x9E3779B1u;
  for (uint32_t i = 0; i < 64; ++i) {
    ResolveEntry &e = g_entries[(h + i) & (kSlots - 1)];
    uint32_t t = e.texture.load(std::memory_order_acquire);
    if (t == texture)
      return &e;
    if (t == 0) {
      if (!insert)
        return nullptr;
      uint32_t expected = 0;
      if (e.texture.compare_exchange_strong(expected, texture) || expected == texture)
        return &e;
    }
  }
  return nullptr;
}

// The render thread, as it runs a resolve into 'texture'.
inline void NoteResolveExecuted(uint32_t texture) {
  if (ResolveEntry *e = Find(texture, true))
    e->executed_resolves.fetch_add(1, std::memory_order_release);
}

// The game thread, as it asks for a resolve into 'texture'.
inline void NoteResolve(uint32_t texture) {
  if (ResolveEntry *e = Find(texture, true)) {
    e->resolves.fetch_add(1, std::memory_order_relaxed);
    e->last_us.store(NowUs(), std::memory_order_relaxed);
  }
}

// wc14-nx (2026-12-13, the empty stands): the crowd's pixel sampler (sub_82FDDA58) reads a resolved 256x256 surface by
// address, not through a texture lock. The game thread notes each k_8_8_8_8 level-0 resolve's physical extent and
// texture header here, so a read by address finds the texture to write back (FindByRange). The last 64.
struct RangeEntry {
  std::atomic<uint32_t> base{0}, bytes{0}, texture{0};
};
constexpr uint32_t kRanges = 64;
inline RangeEntry g_ranges[kRanges];
inline std::atomic<uint32_t> g_range_next{0};

inline void NoteResolveRange(uint32_t texture, uint32_t base, uint32_t bytes) {
  for (uint32_t i = 0; i < kRanges; ++i)  // the same texture again: its slot
    if (g_ranges[i].texture.load(std::memory_order_relaxed) == texture) {
      g_ranges[i].base.store(base, std::memory_order_relaxed);
      g_ranges[i].bytes.store(bytes, std::memory_order_release);
      return;
    }
  RangeEntry &e = g_ranges[g_range_next.fetch_add(1, std::memory_order_relaxed) % kRanges];
  e.bytes.store(0, std::memory_order_relaxed);
  e.base.store(base, std::memory_order_relaxed);
  e.texture.store(texture, std::memory_order_relaxed);
  e.bytes.store(bytes, std::memory_order_release);
}

inline uint32_t FindByRange(uint32_t pa) {
  for (uint32_t i = 0; i < kRanges; ++i) {
    const uint32_t bytes = g_ranges[i].bytes.load(std::memory_order_acquire);
    const uint32_t base = g_ranges[i].base.load(std::memory_order_relaxed);
    if (bytes && pa - base < bytes)
      return g_ranges[i].texture.load(std::memory_order_relaxed);
  }
  return 0;
}

}  // namespace wc14::cpu_reads
