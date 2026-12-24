// wc14-nx (2026-12-24): see wc14_match_speed.cpp.
#pragma once

struct Wc14MatchSpeedNow {
  float steps;     // match steps a second (30: full speed)
  float step_ms;   // what one takes, start to end
  float core_ms;   // of that, on a core; 0: not measured (PC)
};
// The last second's figures; false: no match is running. Any thread.
bool Wc14MatchSpeed(Wc14MatchSpeedNow& out);
