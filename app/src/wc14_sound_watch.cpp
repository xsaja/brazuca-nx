// wc14-nx (2026-12-27, docs/wc14-notes.md, run 68): where a short silence in the sound comes from, at the moment it happens. The
// profiler's count of silent gaps only says how many there were in ten seconds.
//
// The way of the sound: the game's thread mixes a block of 256 samples (sub_83930700; its output module "Dac0" leaves it in a buffer),
// puts it in a queue of XAudio's (a ring of blocks: 0 free, 1 filled, 2 handed over), and XAudio's own mixers play the queue and hand
// a frame to the output. Two measures of the same thing: every block as the game made it, and every frame as it is handed to the
// output. A run of 1 to 48 silent frames between two with sound (the profiler's rule) is told with what the game's blocks were doing just before:
//   MIXED:  the game's own mix had silent blocks                 (its voices had nothing: the decoder, the disk, or the game wants it)
//   PUT:    the mix had sound and the queue got a silent block   (the game's sub_8393EBA0 does that when a mix made no block)
//   DRY:    the queue ran out                                    (the sound's thread was late: how late, and on a core or waiting for one)
//   AFTER:  none of those: lost between the queue and the output
// Reads only. A block costs some hundred loads; a line is written when there was a silence, and one a minute.
#include "wc14_sound_watch.h"

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/memory/utils.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xmemory.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstring>
#include <thread>

#include "wc14_match_speed.h"

REXCVAR_DEFINE_BOOL(wc14_sound_watch, false, "wc14-nx/Debug",
                    "Writes to the log where each short silence in the sound came from: the game's own mix, its queue, its thread late, "
                    "or after it. Reads only")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_sound_watch_test, false, "wc14-nx/Debug",
                    "wc14_sound_watch: makes a silence of each kind in turn, one every 6 s (to test it; it is heard)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

extern "C" void RexAudioSetFrameTap(void (*tap)(size_t client, uint32_t* frame));  // sdk audio_system.cpp
extern "C" uint32_t RexXmaSlowAnswers();                                           // sdk xma_decoder.cpp

namespace {
constexpr uint32_t kDac = 0x83932680;  // the output module's process function
constexpr size_t kWords = 6 * 256;     // a block of six channels
constexpr uint32_t kLongest = 48;      // frames; longer is silence that is meant (as sdk switch_audio_system.cpp's NoteGuestGap)
constexpr uint32_t kRing = 64;         // blocks kept: 340 ms

uint64_t NowNs() {
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}
uint8_t* Host(uint32_t address) { return REX_KERNEL_MEMORY()->TranslateVirtual<uint8_t*>(address); }
uint32_t L32(uint32_t a) { return rex::memory::load_and_swap<uint32_t>(Host(a)); }
uint32_t L16(uint32_t a) { return rex::memory::load_and_swap<uint16_t>(Host(a)); }

bool Silent(const uint32_t* words) {  // +-0, big-endian; a block with sound ends it at once
  for (size_t i = 0; i < kWords; ++i)
    if (words[i] & 0xFFFFFF7Fu) return false;
  return true;
}
float Peak(const uint32_t* words) {
  float peak = 0.0f;
  for (size_t i = 0; i < kWords; ++i) {
    const float v = std::fabs(rex::memory::load_and_swap<float>(words + i));
    if (v > peak) peak = v;
  }
  return peak;
}

// Runs of 1 to kLongest silent ones between two with sound.
struct Runs {
  bool sounding = false;
  uint32_t run = 0;
  uint64_t first = 0;
  // The length of the run that this one ends; 0: none ends here.
  uint32_t Note(bool silent, uint64_t now) {
    if (!silent) {
      const uint32_t n = run;
      run = 0, sounding = true;
      return n;
    }
    if (sounding || run) {
      if (!run) first = now;
      sounding = false;
      if (++run > kLongest) run = 0;
    }
    return 0;
  }
};

struct Gap {
  uint64_t first, back;  // ns: the first silent frame, the first with sound again
  uint32_t frames;
  float peak;  // of the frame it came back with
};
// The output's side writes, the sound's thread reads.
Gap g_gaps[8];
std::atomic<uint32_t> g_gap_in{0}, g_gap_out{0}, g_gaps_lost{0};
std::atomic<uint32_t> g_frames{0}, g_silent_frames{0};
std::atomic<int> g_test_frames{0};
Runs g_output_runs[4];

// A frame as the game's mixer hands it over, one at a time (the SDK's lock).
void Tap(size_t client, uint32_t* frame) {
  if (client >= 4) return;
  if (g_test_frames.load(std::memory_order_relaxed) > 0) {
    g_test_frames.fetch_sub(1, std::memory_order_relaxed);
    std::memset(frame, 0, kWords * 4);
  }
  const bool silent = Silent(frame);
  const uint64_t now = NowNs();
  Runs& r = g_output_runs[client];
  const uint64_t first = r.first;
  g_frames.fetch_add(1, std::memory_order_relaxed);
  if (silent) g_silent_frames.fetch_add(1, std::memory_order_relaxed);
  if (const uint32_t n = r.Note(silent, now)) {
    const uint32_t in = g_gap_in.load(std::memory_order_relaxed);
    if (in - g_gap_out.load(std::memory_order_acquire) >= 8) {
      g_gaps_lost.fetch_add(1, std::memory_order_relaxed);
    } else {
      g_gaps[in % 8] = {first, now, n, Peak(frame)};
      g_gap_in.store(in + 1, std::memory_order_release);
    }
  }
}

struct Block {
  uint64_t start = 0, end = 0;  // ns
  uint32_t core_us = 0;
  uint16_t voices = 0;
  int8_t core = -1, queued = -1;  // queued: blocks XAudio still had when this one began
  bool silent = false, none = false, put = false;  // none: the mix made no block; put: the queue's last one was silent, the mix's was not
  uint8_t slow = 0;                                // the decoder's answers over 5 ms since the block before
};
// The sound's thread alone.
struct Watch {
  std::thread::id thread;
  uint32_t dac = 0, slot = 0, voices = 0;  // slot: voice * 16 + module of the output module
  Block ring[kRing];
  uint64_t blocks = 0;
  Block now;
  Runs mix_runs;
  uint32_t slow_seen = 0;
  // since the last minute's line
  uint32_t silent = 0, none = 0, put = 0, mix_gaps = 0, out_gaps = 0;
  int low = 127;
  uint64_t longest = 0, line_at = 0;
  uint32_t why[4] = {};  // since the start
  uint32_t told = 0;
  uint64_t test_at = 0;
  int test_kind = 0, test_blocks = 0;
};
Watch g;

// The output module among the voices being mixed: its process function tells it.
uint32_t Module(uint32_t list, uint32_t slot, uint32_t voices, uint32_t first) {
  const uint32_t i = slot / 16, m = slot % 16;
  if (i < first || i >= first + voices) return 0;
  const uint32_t voice = L32(L32(list + 8) + 8 * i);
  if (!voice || m >= *Host(voice + 88)) return 0;
  const uint32_t kinds = L32(voice + 24), kind = kinds ? L32(kinds + 8 * m) : 0;
  return kind && L32(kind + 8) == kDac ? L32(voice + 4 * (m + 26)) : 0;
}
uint32_t FindDac(uint32_t list) {
  const uint32_t voices = L16(list + 40), first = L16(list + 42);
  g.voices = voices;
  if (const uint32_t dac = Module(list, g.slot, voices, first)) return dac;
  for (uint32_t i = first; i < first + std::min(voices, 1024u); ++i)
    for (uint32_t m = 0; m < 16; ++m)
      if (const uint32_t dac = Module(list, i * 16 + m, voices, first)) {
        g.slot = i * 16 + m;
        return dac;
      }
  return 0;
}

const char* const kWhy[4] = {"MIXED silent by the game", "PUT silent in the queue by the game", "DRY queue, the sound's thread late",
                             "AFTER the queue"};

void Tell(const Gap& gap) {
  // The blocks that could have been playing then: the queue is some 50 ms.
  const uint64_t from = gap.first - 150'000'000ull;
  uint32_t n = 0, silent = 0, none = 0, put = 0, slow = 0;
  int low = 127, voices_low = 1 << 20, voices_high = 0;
  uint64_t longest = 0, long_wait = 0, long_work = 0, long_end = 0;
  uint32_t long_core_us = 0;
  int long_core = -1;
  const Block* before = nullptr;
  for (uint64_t k = g.blocks > kRing ? g.blocks - kRing : 0; k < g.blocks; ++k) {
    const Block& b = g.ring[k % kRing];
    if (b.end >= from && b.start <= gap.back) {
      ++n, silent += b.silent, none += b.none, put += b.put, slow += b.slow;
      if (b.queued >= 0) low = std::min<int>(low, b.queued);
      voices_low = std::min<int>(voices_low, b.voices), voices_high = std::max<int>(voices_high, b.voices);
      if (before && b.end - before->end > longest) {
        longest = b.end - before->end, long_wait = b.start - before->end, long_work = b.end - b.start, long_end = b.end;
        long_core_us = b.core_us, long_core = b.core;
      }
    }
    before = &b;
  }
  const int why = silent ? 0 : put || none ? 1 : low == 0 || longest > 40'000'000ull ? 2 : 3;
  ++g.why[why], ++g.told;
  if (g.told > 200) return;  // the counts go on in the minute's line
  const auto ms = [](uint64_t ns) { return double(ns) * 1e-6; };
  REXLOG_INFO("[wc14] silence {}: {} frames ({:.0f} ms), {}{}. In the {} blocks of the game before it: {} silent, {} not made, {} put silent; the "
              "queue's lowest {}; the longest from one block to the next {:.1f} ms ({:.1f} waiting to begin, {:.1f} of work, {:.1f} of it on core {}), {:.0f} ms "
              "before; {} to {} voices; slow answers of the decoder {}; it came back at {:.0f} dB",
              g.told, gap.frames, ms(gap.back - gap.first), kWhy[why], Wc14MatchBusy() ? ", in the match" : "", n, silent, none, put,
              low == 127 ? -1 : low, ms(longest), ms(long_wait), ms(long_work), double(long_core_us) * 1e-3, long_core,
              gap.first > long_end ? ms(gap.first - long_end) : -ms(long_end - gap.first), voices_low == 1 << 20 ? 0 : voices_low, voices_high, slow,
              gap.peak > 0.0f ? 20.0 * std::log10(double(gap.peak)) : -200.0);
}

bool On() {
  static const bool on = [] {
    if (!REXCVAR_GET(wc14_sound_watch)) return false;
    RexAudioSetFrameTap(Tap);
    REXLOG_INFO("[wc14] sound watch: on{}", REXCVAR_GET(wc14_sound_watch_test) ? ", MAKING SILENCES TO TEST IT" : "");
    return true;
  }();
  return on;
}

// wc14_sound_watch_test: one silence of each kind in turn.
void Test(uint64_t now) {
  if (!g.dac) return;
  if (!g.test_at) g.test_at = now;
  if (now - g.test_at < 6'000'000'000ull) return;
  g.test_at = now;
  const int kind = g.test_kind++ % 4;
  REXLOG_INFO("[wc14] sound watch test: {}", kWhy[kind]);
  if (kind == 0) g.test_blocks = 3;
  if (kind == 1) {  // the queue's last filled block
    const uint32_t blocks = L32(g.dac + 272), at = L32(g.dac + 268);
    if (blocks) std::memset(Host(L32(g.dac + 408) + 6144 * ((at + blocks - 1) % blocks)), 0, 6144);
  }
  if (kind == 2) std::this_thread::sleep_for(std::chrono::milliseconds(150));
  if (kind == 3) g_test_frames.store(2, std::memory_order_relaxed);
}
}  // namespace

void Wc14SoundBlockBegin(uint32_t list, uint32_t caller) {
  if (!On()) return;
  if (g.thread == std::thread::id()) {
    g.thread = std::this_thread::get_id();
    REXLOG_INFO("[wc14] sound watch: the game's blocks come from {:08X}", caller);
  }
  if (g.thread != std::this_thread::get_id()) return;
  static const bool test = REXCVAR_GET(wc14_sound_watch_test);
  if (test) Test(NowNs());
  g.now = {};
  if (g.dac = FindDac(list); g.dac) {
    const uint32_t blocks = L32(g.dac + 272), states = L32(g.dac + 280);
    if (blocks && blocks <= 64 && states) {
      int queued = 0;
      for (uint32_t i = 0; i < blocks; ++i) queued += L32(states + 4 * i) == 2;
      g.now.queued = int8_t(queued);
      // What the queue got after the last mix, against that mix.
      if (g.blocks) {
        const Block& last = g.ring[(g.blocks - 1) % kRing];
        const uint32_t at = L32(g.dac + 268), ring = L32(g.dac + 408);
        g.now.put = !last.silent && ring && Silent(reinterpret_cast<const uint32_t*>(Host(ring + 6144 * ((at + blocks - 1) % blocks))));
      }
    }
  }
  g.now.voices = uint16_t(g.voices);
  g.now.start = NowNs();
}

void Wc14SoundBlockEnd(uint64_t core_ns, int core) {
  if (!On() || g.thread != std::this_thread::get_id()) return;
  Block& b = g.now;
  b.end = NowNs(), b.core_us = uint32_t(core_ns / 1000), b.core = int8_t(core);
  if (g.dac) {
    uint8_t* const mix = Host(L32(g.dac + 404));
    if (g.test_blocks > 0) --g.test_blocks, std::memset(mix, 0, 6144);
    b.none = L32(g.dac + 420) == 0;
    b.silent = !b.none && Silent(reinterpret_cast<const uint32_t*>(mix));
  }
  const uint32_t slow = RexXmaSlowAnswers();
  b.slow = uint8_t(std::min<uint32_t>(slow - g.slow_seen, 255)), g.slow_seen = slow;
  if (g.blocks) g.longest = std::max(g.longest, b.end - g.ring[(g.blocks - 1) % kRing].end);
  g.silent += b.silent, g.none += b.none, g.put += b.put;
  if (b.queued >= 0) g.low = std::min<int>(g.low, b.queued);
  if (g.dac && g.mix_runs.Note(b.silent || b.none, b.end)) ++g.mix_gaps;
  g.ring[g.blocks++ % kRing] = b;

  for (uint32_t out = g_gap_out.load(std::memory_order_relaxed); out != g_gap_in.load(std::memory_order_acquire); ++out) {
    ++g.out_gaps;
    Tell(g_gaps[out % 8]);
    g_gap_out.store(out + 1, std::memory_order_release);
  }

  if (!g.line_at) g.line_at = b.end;
  if (b.end - g.line_at >= 60'000'000'000ull) {
    REXLOG_INFO("[wc14] sound watch, {:.0f} s: the game's blocks {} silent, {} not made, {} put silent, {} short silences; at the output {} of {} frames silent, {} "
                "short silences ({} not told); the queue's lowest {}, the longest from one block to the next {:.1f} ms | since the start: {} mixed, {} put, {} dry, {} after",
                double(b.end - g.line_at) * 1e-9, g.silent, g.none, g.put, g.mix_gaps, g_silent_frames.exchange(0, std::memory_order_relaxed),
                g_frames.exchange(0, std::memory_order_relaxed), g.out_gaps, g_gaps_lost.exchange(0, std::memory_order_relaxed), g.low == 127 ? -1 : g.low,
                double(g.longest) * 1e-6, g.why[0], g.why[1], g.why[2], g.why[3]);
    g.line_at = b.end, g.silent = g.none = g.put = g.mix_gaps = g.out_gaps = 0, g.low = 127, g.longest = 0;
  }
}
