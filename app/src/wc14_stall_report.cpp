// wc14-nx (2026-12-24): what the stall watchdog adds to its dump for this game (profiler/stall_watch_switch.cpp), to find out why
// no frame comes any more, as once in run 58 (every worker asleep and the main thread waiting for a job): the game's job pools and
// the top of every guest thread's stack, as raw words. It runs only in a dump: nothing here costs a frame.
#include <rex/system/kernel_state.h>
#include <rex/system/xthread.h>

#include <switch.h>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

namespace {

constexpr uint32_t kPools = 0x83CE8DB0u;  // title update 1: the object whose first words are the pools' handles

struct Guest {
  uint8_t* base;
  uintptr_t from = 0, to = 0;  // memory known to be there

  bool There(uint32_t at, uint32_t bytes) {
    const uintptr_t p = uintptr_t(base) + at;
    if (at < 0x1000u || (at & 3u)) return false;
    if (p >= from && p + bytes <= to) return true;
    MemoryInfo info;
    u32 page;
    if (R_FAILED(svcQueryMemory(&info, &page, p)) || !(info.perm & Perm_R)) return false;
    from = info.addr, to = info.addr + info.size;
    return p + bytes <= to;
  }
  uint32_t operator()(uint32_t at) {
    uint32_t v = 0;
    if (There(at, 4)) std::memcpy(&v, base + at, 4);
    return __builtin_bswap32(v);
  }
};

void Words(std::string& out, Guest& g, const char* name, uint32_t at, uint32_t n) {
  char text[32];
  if (name) out += ' ', out += name;
  for (uint32_t i = 0; i < n && g.There(at + 4 * i, 4); ++i)
    out.append(text, size_t(std::snprintf(text, sizeof text, " %X", g(at + 4 * i))));
}

// The jobs of a list (linked at +40), each with its first words.
void Jobs(std::string& out, Guest& g, const char* name, uint32_t head) {
  char text[48];
  uint32_t n = 0;
  for (uint32_t job = g(head); job && n < 24; job = g(job + 40), ++n) {
    out.append(text, size_t(std::snprintf(text, sizeof text, "[stall]     %s %08X:", name, job)));
    Words(out, g, nullptr, job, 24);
    out += '\n';
  }
}

void Pool(std::string& out, Guest& g, uint32_t i, uint32_t pool) {
  char text[96];
  out.append(text, size_t(std::snprintf(text, sizeof text, "[stall]   job pool %u at %08X:", i, pool)));
  Words(out, g, "queue", pool + 128, 10);
  Words(out, g, "first asleep", g(pool + 164), 6);
  Words(out, g, "| free places", pool + 256, 1);
  Words(out, g, "| jobs", pool + 640, 1);
  Words(out, g, "asleep", pool + 768, 2);
  Words(out, g, "first", g(pool + 772), 6);
  Words(out, g, "| others", pool + 1024, 1);
  Words(out, g, "asleep", pool + 1152, 2);
  Words(out, g, "first", g(pool + 1156), 6);
  Words(out, g, "| counter", pool + 3088, 2);
  Words(out, g, "| flags", pool + 4000, 1);
  Words(out, g, "| settings", pool + 4040, 8);
  out += '\n';
  Jobs(out, g, "job", pool + 640);
  Jobs(out, g, "other", pool + 1024);
  const uint32_t places = g(pool + 140), size = g(pool + 144);
  uint32_t shown = 0;
  for (uint32_t k = 0; k < size && k < 512 && shown < 24; ++k)
    if (const uint32_t job = g(places + 8 * k)) {
      out.append(text, size_t(std::snprintf(text, sizeof text, "[stall]     place %u (%X) %08X:", k, g(places + 8 * k + 4), job)));
      Words(out, g, nullptr, job, 24);
      out += '\n';
      ++shown;
    }
  out += "[stall]     workers:";
  Words(out, g, nullptr, g(pool + 4096), 128);
  out += '\n';
}

}  // namespace

// Appends to `out`. The pools first: the threads' list is behind the object table's lock, which a stuck thread could hold.
void Wc14StallPools(std::string& out) {
  auto* const ks = rex::system::kernel_state();
  if (!ks || !ks->memory()) return;
  Guest g{ks->memory()->virtual_membase()};
  const uint32_t all = g(kPools);
  for (uint32_t i = 0; i < 6; ++i)
    if (const uint32_t pool = g(g(all + 4 * i))) Pool(out, g, i, pool);
}
void Wc14StallStacks(std::string& out) {
  auto* const ks = rex::system::kernel_state();
  if (!ks || !ks->memory() || !ks->object_table()) return;
  Guest g{ks->memory()->virtual_membase()};
  for (const auto& t : ks->object_table()->GetObjectsByType<rex::system::XThread>()) {
    if (!t->is_guest_thread() || !t->thread_state() || !t->thread_state()->context()) continue;
    const auto& ctx = *t->thread_state()->context();
    char text[64];
    out.append(text, size_t(std::snprintf(text, sizeof text, "[stall]   stack of guest %08X from %08X:", t->handle(), ctx.r1.u32)));
    Words(out, g, nullptr, ctx.r1.u32, 96);
    out += '\n';
  }
}
