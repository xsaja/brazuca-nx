// wc14-nx (2026-12-24): see wc14_match_speed.cpp.
#pragma once

struct Wc14MatchSpeedNow {
  float steps;     // match steps a second (30: full speed)
  float step_ms;   // what one takes, start to end
  float core_ms;   // of that, on a core; 0: not measured (PC)
  bool raised;     // wc14_match_priority is in force
};
// The last second's figures; false: no match is running. Any thread.
bool Wc14MatchSpeed(Wc14MatchSpeedNow& out);

// wc14_match_priority, from the game's limiter (wc14_frame_limiter.cpp): the calling thread is the match's and runs raised now.
// Its own priority comes back here a second after the last step (a menu, a load).
extern "C" bool Wc14MatchPriorityOn();

// wc14_core_balance.cpp: the match is being calculated and fills the cores (this last second), and it is a turn with the balance.
bool Wc14MatchBusy();
