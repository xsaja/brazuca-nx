// wc14-nx (2026-12-27; after JohnJames29's NX Controller Integration Guide): where the console's controllers screen (pair a pad, change
// the players' order, one Joy-Con each) comes from: the first time the side selection opens on a television or a table, where who plays
// with what is decided, and the "Controllers" row of the port's menu. Not from L+R+ZR any more (input_lr_zr_controllers): the match uses
// those three at once. In handheld mode with the Joy-Cons on, it never opens by itself.
#include "wc14_controllers.h"

#include <rex/cvar.h>
#include <rex/logging.h>

#include <atomic>
#include <chrono>
#include <thread>

REXCVAR_DEFINE_BOOL(wc14_controllers_on_sides, true, "Input",
                    "The console's controllers screen opens the first time the side selection does, unless the console is played in "
                    "handheld mode. false: only from the port's menu");

#if defined(__SWITCH__)
extern "C" void rex_input_show_controller_applet();  // the SDK's switch_input_driver.cpp
extern "C" bool rex_input_switch_in_handheld();
#endif

void Wc14OpenControllers(int delay_ms, const char* why) {
  REXLOG_INFO("[wc14] controllers screen asked for ({})", why);
#if defined(__SWITCH__)
  std::thread([delay_ms] {
    std::this_thread::sleep_for(std::chrono::milliseconds(delay_ms));
    rex_input_show_controller_applet();
  }).detach();
#else
  (void)delay_ms;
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
