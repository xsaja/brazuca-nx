// katamari-nx (2026-10-30): the keys of banjo-nx files this port does not build, because their code is written for
// N&B's addresses (cpu/banjo_reverb_native.cpp, cpu/banjo_xaudio_native.cpp, cpu/banjo_hot_guest.cpp,
// renut_engine/hooks.cpp, renut_engine/frameHooks.cpp). banjo-nx's enhancement table (cpu/banjo_enhancements.cpp) and
// Renut's renderer still read them by name, so they are defined here, off: nothing in this build uses their code.
// Each comes back with its own file once it has been moved to Beautiful Katamari's functions (docs/katamari-notes.md).

#include <rex/cvar.h>
#include <rex/logging.h>  // pgr3-nx (2026-12-01): renutSetPresentationInterval's line

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <thread>

#include "profiler/profiler.h"
#include "renut_engine/display_sync.h"
#include "wc14_wake_boost.h"  // and wc14_frame_priority.h

// N&B's XAudio natives (its reverb and sample-rate converter at N&B's addresses).
REXCVAR_DEFINE_BOOL(banjo_native_reverb, false, "Katamari/Not built", "N&B's native XAudio reverb (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_native_reverb_verify, false, "Katamari/Not built", "Verify mode of the above (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_native_xaudio_src, false, "Katamari/Not built", "N&B's native XAudio SRC (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_native_xaudio_src_verify, false, "Katamari/Not built", "Verify mode of the above (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

// The official handheld configuration with the memory at 1600 MHz (0x92220007) in place of the one at 1331.2 (from PES18-NX, which has it on:
// its GPU went from 16.5 to 14.8 ms a frame in a heavy match). Read once at the start by renut_app.h.
REXCVAR_DEFINE_BOOL(wc14_handheld_ram_1600, true,  // on since run 70: 28.91 -> 29.84 steps a second
                    "wc14-nx/Pacing",
                    "Handheld: the console's own profile with the GPU at 460.8 MHz and the memory at 1600 MHz (more room for the GPU, more "
                    "battery used). false: memory at 1331.2 MHz. Started docked: asked for the moment the console is undocked")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

// The hand-written natives' keys and banjo_hot_count are cpu/banjo_hot_guest.cpp's (Katamari's natives: memset and the
// matrix routines, cpu/hot/banjo_hand_natives.h).

// renut_engine/hooks.cpp's MSAA switch: N&B's own key, read only by its mid-asm hooks at N&B's render-target setup
// (hooks.cpp, which this port does not build). Renut's renderer reads msaa_level (1/2/4) instead (vivapinata-nx's note,
// 2026-11-12; docs/katamari-notes.md, run emu3_nomsaa). Kept so the tomls that name it still load.
REXCVAR_DEFINE_BOOL(disable_msaa, false, "Katamari/Graphics",
                    "Not read in this port (N&B's key): msaa_level sets the samples (4, 2 or 1)");

// The frame cap (renut_engine/frameHooks.cpp's limiter, not built here because of its N&B hooks).
// pgr3-nx (2026-12-01, the city runs against the emulated GPU): "Game", the default here, paces as the game's own
// presentation interval asks (D3DPRESENT_PARAMETERS.PresentationInterval at CreateDevice, d3d/hooks/device.cpp:
// renutSetPresentationInterval): PGR3 asks for D3DPRESENT_INTERVAL_TWO, 30 fps on the 360, and Renut ignored it, so the
// game ran at the display's refresh or faster (72-98 game frames a second in a PC race) and its speed motion blur,
// which follows the camera's movement in a frame, was a half to a third of the console's (Tokyo at 101 mph: none
// visible; the emulated GPU's reference blurred). Interval 1 or immediate (Geometry Wars, Katamari): as "Off".
REXCVAR_DEFINE_STRING(frame_cap, "Game", "Katamari/Performance",
                      "Frame rate cap: Game (the default: the game's own presentation interval, PGR3's 30 fps as on "
                      "the Xbox 360), Off (no cap: up to the display's refresh; smoother, PGR3's motion blur weaker) or "
                      "a number of frames a second")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

// pgr3-nx (2026-12-01): the game's presentation interval (D3DPRESENT_INTERVAL_*: 1 one refresh, 2 two, 4 three, 8 four,
// 0x80000000 immediate), set at its CreateDevice; frame_cap "Game" paces 60 / refreshes a second (0: no cap).
static std::atomic<int> g_game_interval_fps{0};
void renutSetPresentationInterval(uint32_t interval) {
  const int fps = interval == 2 ? 30 : interval == 4 ? 20 : interval == 8 ? 15 : 0;
  // Port 496 (hardened): the first call is always logged (a game asking for one refresh or immediate says so too).
  static std::atomic<bool> logged{false};
  if (g_game_interval_fps.exchange(fps, std::memory_order_relaxed) != fps || fps ||
      !logged.exchange(true, std::memory_order_relaxed))
    REXLOG_INFO("[renut] the game's presentation interval {:08X}: frame_cap \"Game\" paces {}", interval,
                fps ? std::to_string(fps) + " frames a second" : std::string("as \"Off\" (the display's refresh)"));
}
namespace {
// frame_cap's value as frames a second; -1 for "Game" (the game's interval, read at each frame), -3 for "Auto".
int FrameCapSetting() {
  const std::string &v = REXCVAR_GET(frame_cap);
  if (v == "Game" || v == "game")
    return -1;
  if (v == "Auto" || v == "auto")
    return -3;
  return v.empty() || v == "Off" ? 0 : std::atoi(v.c_str());
}
}  // namespace

// katamari-nx (2026-11-02, the user's request: a 30 fps cap in katamari.toml, off by default): renutFrameLimit of
// renut_engine/frameHooks.cpp, called at the end of the game's Swap (d3d/hooks/device.cpp). With the display's refresh
// known (the Switch) a frame is released at a refresh plus the measured phase (renut_engine/display_sync.h), else on its
// own timer; a late frame goes at once. Off, it returns at the first test and starts no thread.
// blur-nx (2026-11-18, the game menu): the cap chosen in the menu, from the next frame (-1: frame_cap's, read at start).
// The key itself stays as read (a string another thread would be writing); the menu writes the player's file.
static std::atomic<int> g_frame_cap_live{-1};
// wc14-nx (2026-12-19, the user: gameplay at 60, cutscenes and the heavy camera shots locked to 30, as the official
// Legacy editions on the Switch): frame_cap "Auto". The cap it decided (60 or 30), from the game thread's limiter.
static std::atomic<int> g_auto_cap_fps{60};
// pgr3-nx (2026-12-01): -2 is "Game" (the game's presentation interval). wc14-nx: -3 is "Auto".
void BlurSetFrameCapLive(int fps) {
  g_frame_cap_live.store(fps == -2 || fps == -3 ? fps : fps < 0 ? 0 : fps, std::memory_order_relaxed);
}
// The mode in force: -1 "Game", -3 "Auto", 0 off, else frames a second.
static int FrameCapMode() {
  const int live = g_frame_cap_live.load(std::memory_order_relaxed);
  if (live >= 0)
    return live;
  if (live == -2)
    return -1;
  if (live == -3)
    return -3;
  return FrameCapSetting();
}
int BlurFrameCapNow() {
  const int mode = FrameCapMode();
  if (mode == -3)
    return g_auto_cap_fps.load(std::memory_order_relaxed);
  return mode < 0 ? g_game_interval_fps.load(std::memory_order_relaxed) : mode;
}
// The game menu's row (game_menu.cpp): "Auto" or "Game" while one of them is in force; empty otherwise.
const char *BlurFrameCapModeName() {
  const int mode = FrameCapMode();
  return mode == -3 ? "Auto" : mode == -1 ? "Game" : "";
}

// wc14-nx (2026-12-19): the presentation interval the game's device holds now (D3DRS_PRESENTINTERVAL, device word
// 0x36B0), from Renut's Swap hook at every frame (d3d/hooks/device.cpp). The 360's D3D paces each swap by it; the reference
// port's notes (docs/wc14-reference-fixes.md) have the game asking for interval 2 (30 fps) in cutscenes and many menus.
static std::atomic<uint32_t> g_frame_interval_word{1};
void renutNoteFrameInterval(uint32_t interval) {
  const uint32_t was = g_frame_interval_word.exchange(interval, std::memory_order_relaxed);
  if (was != interval) {
    static std::atomic<uint32_t> changes{0};
    const uint32_t n = changes.fetch_add(1, std::memory_order_relaxed) + 1;
    if (n <= 64 || (n & 0xFF) == 0)
      REXLOG_INFO("[wc14] the game's presentation interval now {:08X} (was {:08X}; change {})", interval, was, n);
  }
}

// wc14-nx (2026-12-17, console pruebas 31 and 32): the numeric cap releases each frame no sooner than the previous release
// plus a frame, so a frame that ends early after a slow one waits: in the match the game thread slept 200-300 ms a second
// in the limiter while the game made 51-56 frames a second (its frames 7 to 35 ms), time the game could have used to
// catch up. With this many frames of debt allowed, the releases follow a schedule of one frame every 1 / cap seconds: a
// frame behind it goes at once (a fast frame makes up for a slow one, so the game keeps the cap's rate on average), one
// ahead of it waits as before (on the display's refresh grid). Further behind than that (a load, a scene change) the
// schedule starts again from the present: no burst. 0: as before.
REXCVAR_DEFINE_INT32(frame_cap_catch_up, 0, "Katamari/Performance",
                     "With a numeric frame_cap: how many frames behind its schedule the game may catch up (a frame "
                     "that ends early after a slow one goes at once instead of waiting a whole frame after the slow "
                     "one's release; the cap's rate kept on average). 0: as before (each frame a whole frame after the "
                     "previous release)")
    .range(0, 8)
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
std::atomic<uint64_t> g_frame_cap_caught_up{0};  // frames released at once to catch up (the 10 s report)

// Port 742 (blacklight_reswitch; renut_lsfg_low_latency, taken with the base sync of 2026-12-13): the rate LSFG holds
// the game to (30, 25 or 20; 0: none), from lsfg_present.cpp at each frame it shows.
std::atomic<int> g_renut_lsfg_hold_fps{0};

// wc14-nx (2026-12-19): frame_cap "Auto" (the user: as the official Legacy editions on the Switch, gameplay at 60, the
// cutscenes and the heavy shots, the pro camera's and a free kick's views of the stands, locked to 30). 30 when:
//  - the game asks for a presentation interval of 2 or more (renutNoteFrameInterval: its cutscenes and menus), or
//  - with wc14_auto_cap_drop_ms set (off since 2026-12-22, below), the game cannot hold 60: the last 30 frames' mean own
//    time (from the last release to this call, the limiter's wait left out) over it. The pro camera's wide shots of the stands in console prueba 48: ~1,250
//    draws a frame against ~530, 34-36 fps (28 ms frames) for minutes. A normal match there: 59 fps, frames of 7 to 35
//    ms around a mean of ~17 (frame_cap_catch_up evens them out), so the test is on the mean, not on single frames.
// Console prueba 49: in every wide shot (over 800 draws) the game itself asked for interval 2, and the load test's six
// drops of the match were all at the normal camera (400-527 draws), 29 s at 30 that should have been at 60; and the return
// asked a mean under 17.5 ms after the game's own interval too, so the match stayed at 30 after a pro camera shot. So the
// load test is off by default, and the end of the game's interval 2 is the return, at that frame.
// Back to 60 once the interval is 1 again; after a drop by load, after wc14_auto_cap_hold_s at 30 with the last 60
// frames' mean own time under wc14_auto_cap_return_ms. A drop again within 2 s of a return doubles the hold (at most 8x),
// back to 1x after 30 s at 60. A 30 fps frame is two refreshes: no tearing, even pacing (frame_cap_catch_up keeps its
// schedule across the switch).
REXCVAR_DEFINE_DOUBLE(wc14_auto_cap_drop_ms, 0.0, "wc14-nx/Pacing",
                      "frame_cap \"Auto\": the last 30 frames' mean time (the limiter's wait left out) over this locks "
                      "the game to 30 (20 ms: under 50 fps). 0: only the game's presentation interval does")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_DOUBLE(wc14_auto_cap_return_ms, 17.5, "wc14-nx/Pacing",
                      "frame_cap \"Auto\": back to 60 when the last 60 frames' mean time (the limiter's wait left out) is "
                      "under this")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_DOUBLE(wc14_auto_cap_hold_s, 3.0, "wc14-nx/Pacing",
                      "frame_cap \"Auto\": a drop to 30 by load lasts at least this many seconds")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_auto_cap_follow_interval, true, "wc14-nx/Pacing",
                    "frame_cap \"Auto\": the game's own presentation interval 2 (its cutscenes) locks to 30 too")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace {
struct AutoCap {
  bool low = false, by_interval = false;
  double work_ms[60] = {};
  uint32_t work_at = 0, work_count = 0;
  uint64_t low_since_ns = 0, high_since_ns = 0;
  int hold_scale = 1;
  uint64_t drops_load = 0, drops_interval = 0, returns = 0, frames_low = 0, frames = 0;
};
AutoCap g_auto;

// The game thread, at each frame's limiter call: own_ms the frame's own time. Returns the cap for this frame.
int AutoCapDecide(double own_ms, uint64_t now_ns) {
  static const double drop_ms = REXCVAR_GET(wc14_auto_cap_drop_ms);
  static const double return_ms = REXCVAR_GET(wc14_auto_cap_return_ms);
  static const uint64_t hold_ns = uint64_t(std::max(0.5, REXCVAR_GET(wc14_auto_cap_hold_s)) * 1e9);
  static const bool follow = REXCVAR_GET(wc14_auto_cap_follow_interval);
  AutoCap &a = g_auto;
  ++a.frames;
  a.work_ms[a.work_at] = own_ms;
  a.work_at = (a.work_at + 1) % 60;
  if (a.work_count < 60)
    ++a.work_count;
  const auto mean_of_last = [&](uint32_t n) {  // the last n frames' mean own time (n <= work_count)
    double sum = 0;
    for (uint32_t i = 1; i <= n; ++i)
      sum += a.work_ms[(a.work_at + 60 - i) % 60];
    return n ? sum / n : 0.0;
  };
  const uint32_t interval = g_frame_interval_word.load(std::memory_order_relaxed);
  const bool wants_30 = follow && interval >= 2 && interval != 0x80000000u;
  if (!a.low) {
    if (a.high_since_ns && now_ns - a.high_since_ns > 30'000'000'000ull)
      a.hold_scale = 1;
    const double mean30 = a.work_count >= 30 ? mean_of_last(30) : 0.0;
    const bool load = drop_ms > 0.0 && mean30 > drop_ms;
    if (wants_30 || load) {
      if (load && !wants_30 && a.high_since_ns && now_ns - a.high_since_ns < 2'000'000'000ull)
        a.hold_scale = std::min(8, a.hold_scale * 2);  // dropped again right after a return
      a.low = true;
      a.by_interval = wants_30;
      a.low_since_ns = now_ns;
      ++(wants_30 ? a.drops_interval : a.drops_load);
      REXLOG_INFO("[wc14] frame_cap Auto: 30 ({}; the last 30 frames' mean {:.1f} ms, interval {:08X}, hold x{})",
                  wants_30 ? "the game's presentation interval" : "load", mean30, interval, a.hold_scale);
    }
  } else {
    ++a.frames_low;
    if (wants_30) {
      a.by_interval = true;
      a.low_since_ns = now_ns;  // the hold counts from the end of the game's request
    } else {
      const double mean = mean_of_last(a.work_count);
      const uint64_t hold = hold_ns * uint64_t(a.hold_scale);
      if (a.by_interval || (now_ns - a.low_since_ns >= hold && a.work_count == 60 && mean < return_ms)) {
        a.low = false;
        a.by_interval = false;
        a.work_count = 0;  // the next drop is judged on frames made at 60
        a.high_since_ns = now_ns;
        ++a.returns;
        REXLOG_INFO("[wc14] frame_cap Auto: 60 (the last 60 frames' mean {:.1f} ms; drops so far {} by load, {} by the "
                    "game's interval; {} of {} frames at 30)", mean, a.drops_load, a.drops_interval, a.frames_low,
                    a.frames);
      }
    }
  }
  const int fps = a.low ? 30 : 60;
  g_auto_cap_fps.store(fps, std::memory_order_relaxed);
  return fps;
}
}  // namespace

void renutFrameLimit() {
  using clock = std::chrono::steady_clock;
  static const int configured = FrameCapSetting();
  const int live = g_frame_cap_live.load(std::memory_order_relaxed);
  const int mode = live >= 0 ? live : live == -2 ? -1 : live == -3 ? -3 : configured;
  // wc14-nx (2026-12-19): the frame's own time for frame_cap "Auto": from the previous call's return to this call.
  static clock::time_point own_start{};
  const clock::time_point own_end = clock::now();
  int fps = mode >= 0 ? mode : mode == -1 ? g_game_interval_fps.load(std::memory_order_relaxed) : 60;  // "Game"
  if (mode == -3) {
    const double own_ms =
        own_start == clock::time_point{} ? 0.0 : std::chrono::duration<double, std::milli>(own_end - own_start).count();
    fps = AutoCapDecide(own_ms, uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
                                             own_end.time_since_epoch()).count()));
  }
  Wc14FramePriorityTick(uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(own_end.time_since_epoch()).count()), own_start == clock::time_point{} ? 0 : uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(own_end - own_start).count()), fps); struct OwnStartAtExit {  // every return below: the next frame's own time starts here
    clock::time_point &at;
    ~OwnStartAtExit() { at = clock::now(); }
  } own_start_at_exit{own_start};
  // Port 742: LSFG's 25 x2 / 20 x2, the game at that rate at most (a lower cap stays).
  if (const int held = g_renut_lsfg_hold_fps.load(std::memory_order_relaxed); held > 0 && (fps <= 0 || fps > held))
    fps = held;
  // pacman-nx (2026-11-03, pacman_vblank_display_sync, futari-nx's): with no frame cap the display's refresh starts the
  // game's next frame (display_sync.h). The game's speed follows its frames.
  if (fps <= 0) {
    static const bool pacing = banjo::display_sync::FramePacingOn();
    if (pacing)
      banjo::display_sync::WaitForFrameStart();
    return;
  }
  // sa2-nx (2026-10-28, sa2_renut_queue_drain): this release a refresh later, once, when the display thread asks.
  static const bool drain = banjo::display_sync::QueueDrainOn();
  const bool hold = drain && banjo::display_sync::TakeHold();
  constexpr uint64_t kRefreshNs = 16'666'667ull;
  banjo::display_sync::Start();
  static clock::time_point next = clock::now();
  static uint64_t previous_release = 0;
  const clock::time_point wait_start = clock::now();
  clock::time_point now = wait_start;
  const auto frame = std::chrono::duration_cast<clock::duration>(std::chrono::duration<double>(1.0 / fps));
  constexpr auto kTail = std::chrono::microseconds(400);
  // wc14-nx (2026-12-24, console run 53): the wait at a raised priority, to wake on time with the cores full
  // (wc14_wake_boost.cpp). A yield then gives the core to nobody below it, so the last stretch is short.
  static uint64_t waits = 0, late_waits = 0, late_ns = 0, late_worst_ns = 0;  // the game thread's own
  const auto wait_until = [&](clock::time_point target) {
    now = clock::now();
    if (now >= target)
      return;
    const int own_priority = Wc14WakeBoostBegin();
    const clock::duration tail = own_priority >= 0 ? clock::duration(std::chrono::microseconds(100)) : clock::duration(kTail);
    for (;;) {
      if (target - now > tail)
        std::this_thread::sleep_for(target - now - tail);
      else
        std::this_thread::yield();
      now = clock::now();
      if (now >= target)
        break;
    }
    const int64_t woke = std::chrono::duration_cast<std::chrono::nanoseconds>(now - target).count(); Wc14WakeBoostEnd(own_priority);
    const uint64_t late = uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(clock::now() - target).count());
    ++waits, Wc14FramePriorityWake(woke, int64_t(late));
    if (late > 2'000'000) {
      ++late_waits;
      late_ns += late;
      late_worst_ns = std::max(late_worst_ns, late);
    }
  };
  // wc14-nx (2026-12-17): frame_cap_catch_up. 'due' is this frame's time on the schedule (the previous one's plus a frame).
  static const int catch_up = REXCVAR_GET(frame_cap_catch_up);
  static uint64_t due = 0;
  if (catch_up > 0 && !hold) {
    const uint64_t now_ns = uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(now.time_since_epoch()).count());
    const uint64_t frame_ns = uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(frame).count());
    due = due ? due + frame_ns : now_ns;
    static uint32_t frames = 0;
    if (++frames % 600 == 0)
      REXLOG_INFO("[renut] frame_cap_catch_up {}: {} frames released at once to catch up so far", catch_up,
                  g_frame_cap_caught_up.load(std::memory_order_relaxed));
    if (frames % 600 == 0) {
      REXLOG_INFO("[wc14] limiter waits of the last 600 frames: {}, {} woke over 2 ms late ({:.1f} ms in all, the worst "
                  "{:.1f} ms)", waits, late_waits, late_ns * 1e-6, late_worst_ns * 1e-6);
      waits = late_waits = late_ns = late_worst_ns = 0;
    }
    if (now_ns >= due) {
      if (now_ns - due > uint64_t(catch_up) * frame_ns)
        due = now_ns;  // too far behind: the schedule starts again from the present
      else
        g_frame_cap_caught_up.fetch_add(1, std::memory_order_relaxed);
      previous_release = 0;  // off the grid: the next frame ahead of the schedule finds it again
      next = now;
      banjo::profiler::RecordLimiterWait(std::chrono::duration<double, std::milli>(clock::now() - wait_start).count());
      return;
    }
    previous_release = due - frame_ns;  // ahead of the schedule: released at the grid's point at or before 'due'
  }
  bool anchored = false;
  uint64_t release = banjo::display_sync::NextRelease(
      uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(now.time_since_epoch()).count()), previous_release,
      uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(frame).count()), &anchored);
  if (release && hold)
    release += kRefreshNs;
  if (release) {
    previous_release = release;
    next = clock::time_point(std::chrono::duration_cast<clock::duration>(std::chrono::nanoseconds(release)));
    wait_until(next);
    banjo::display_sync::NoteRelease(release, anchored);
    if (catch_up > 0 && !hold && release < due)
      due = release;  // wc14-nx: the schedule follows the grid's release (never later than 'due')
  } else if (catch_up > 0 && !hold) {
    // wc14-nx: no grid (the display's refresh not known yet): the schedule's own time.
    next = clock::time_point(std::chrono::duration_cast<clock::duration>(std::chrono::nanoseconds(due)));
    wait_until(next);
    previous_release = 0;
  } else {
    previous_release = 0;
    next += frame;
    if (next <= now)
      next = now;  // a slow frame: from the present, no burst to catch up
    else
      wait_until(next);
  }
  banjo::profiler::RecordLimiterWait(std::chrono::duration<double, std::milli>(clock::now() - wait_start).count());
}

// banjo-nx's PM4 renderer's D3D-level fast paths (me/banjo_d3d_clear.h, me/banjo_d3d_native.h, defined there because
// banjo_me_hooks.cpp includes them): its hooks are N&B's, so off here (masseffect_renderer_native stays false anyway).
REXCVAR_DEFINE_BOOL(banjo_d3d_api_clear, false, "Katamari/Not built", "banjo-nx's PM4 renderer: Clear markers (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_d3d_api_resolve, false, "Katamari/Not built", "banjo-nx's PM4 renderer: Resolve markers (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_d3d_native_draw_indexed, false, "Katamari/Not built", "banjo-nx's PM4 renderer: native DrawIndexed (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(banjo_d3d_native_draw_vertices, false, "Katamari/Not built", "banjo-nx's PM4 renderer: native DrawVertices (not in this port)")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

// Game frames presented (banjo-nx counted them in banjo_me_hooks.cpp's Swap hook): Renut's Present hook counts them
// here (d3d/hooks/draw.cpp); the captures' video waits on it.
std::atomic<uint64_t> g_banjo_game_frames{0};


// g_banjo_store_cards (whether the generated code marks the store cards) is cpu/banjo_hot_guest.cpp's again.

// renut_engine/cvar_menu.cpp's toml writer (N&B's in-game settings menu, not built): the keyboard controls dialog
// calls it after a rebind. Not written here: the toml a test or the user wrote stays as it is.
void RenutSaveConfig() {}
