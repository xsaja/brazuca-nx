// wc14-nx (2026-12-27; after JohnJames29's NX Controller Integration Guide): where the console's controllers screen (pair a pad, change
// the players' order, one Joy-Con each) comes from: the first time the side selection opens on a television or a table, where who plays
// with what is decided, and the "Controllers" row of the port's menu. Not from L+R+ZR any more (input_lr_zr_controllers): the match uses
// those three at once. In handheld mode with the Joy-Cons on, it never opens by itself.
//
// No thread of its own: std::thread::detach() throws "Function not implemented" on the Switch, which nothing catches. Build 68 did that and
// closed at the side selection, docked, both times (2026-12-27).
#include "wc14_controllers.h"

#include <rex/cvar.h>
#include <rex/logging.h>

#include <atomic>
#include <chrono>
#include <cstdint>

REXCVAR_DEFINE_BOOL(wc14_controllers_on_sides, true, "Input",
                    "The console's controllers screen opens the first time the side selection does, unless the console is played in "
                    "handheld mode. false: only from the port's menu");

#if defined(__SWITCH__)
extern "C" void rex_input_show_controller_applet();  // the SDK's switch_input_driver.cpp
extern "C" bool rex_input_switch_in_handheld();
#endif

namespace {
std::atomic<int64_t> g_due{0};  // steady clock, ms; 0: nothing asked for

int64_t NowMs() {
  return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
}  // namespace

void Wc14OpenControllers(int delay_ms, const char* why) {
  REXLOG_INFO("[wc14] controllers screen asked for ({})", why);
  g_due.store(NowMs() + delay_ms, std::memory_order_release);
}

void Wc14ControllersTick() {
  int64_t due = g_due.load(std::memory_order_relaxed);
  if (!due || NowMs() < due || !g_due.compare_exchange_strong(due, 0, std::memory_order_acq_rel)) return;
  REXLOG_INFO("[wc14] controllers screen: opening");
#if defined(__SWITCH__)
  rex_input_show_controller_applet();  // queued to the UI thread; this one goes on
#endif
}

void Wc14SidesLoaded() {
  static std::atomic<bool> asked{false};
  if (!REXCVAR_GET(wc14_controllers_on_sides)) return;
#if defined(__SWITCH__)
  if (rex_input_switch_in_handheld()) return;
#endif
  if (!asked.exchange(true)) Wc14OpenControllers(900, "side selection");
}
