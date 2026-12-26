// wc14-nx (2026-12-26, docs/wc14-notes.md, run 63): how much of the sound's work core 3 takes. The rule alone, without the system, for
// its test (tools/tests/core_balance_test.cpp); wc14_core_balance.cpp asks it.
//
// Core 3 is the system's: a good half of it goes to Horizon while a match is played. The rule never asks how much that is, on this
// console or another: it only looks at what is left idle there, takes a little more while there is plenty, gives back at once when
// there is not, and lets go of all of it when the sound was late.
#pragma once

#include <algorithm>
#include <cstdint>

namespace wc14 {

struct CoreBalanceRule {
  static constexpr int kParts = 16;                    // the share is in sixteenths of the sound's blocks
  static constexpr uint64_t kLook = 250'000'000ull;    // ns between two looks
  static constexpr uint64_t kHold = 5'000'000'000ull;  // nothing on core 3 after the sound was late; twice as long each time, to 80 s
  static constexpr uint64_t kForget = 60'000'000'000ull;  // that long without trouble: one time less

  double reserve = 6.0;  // points of core 3 that stay idle
  int most = kParts / 2;

  int share = 0;
  uint32_t backs = 0, stops = 0;  // for the log: looks that took some away, and all of it

  // idle: core 3's idle share since the last look, 0 to 100; load: the sound's work, points of a core; trouble: a gap in the sound
  // or a block of it late since then; busy: the match is being calculated (else the other cores have room of their own).
  void Look(uint64_t now, double idle, double load, bool trouble, bool busy) {
    if (trouble && share > 0) {
      stop_until_ = now + (kHold << std::min(level_, 4));
      level_ = std::min(level_ + 1, 5);
      calm_since_ = now;
      share = 0;
      ++stops;
      return;
    }
    if (level_ > 0 && now - calm_since_ >= kForget) --level_, calm_since_ = now;
    if (!busy || now < stop_until_) {
      share = 0;
      return;
    }
    const double part = std::max(load, 8.0) / kParts;  // what one sixteenth weighs on core 3
    if (idle < reserve) {
      const int less = std::min(share, 1 + int((reserve - idle) / part));
      share -= less;
      backs += less > 0;
    } else if (idle > reserve + 1.5 * part && share < most) {
      ++share;
    }
  }

  // The next block: true, on core 3. The blocks that go are spread evenly.
  bool Next() {
    turn_ += share;
    if (turn_ < kParts) return false;
    turn_ -= kParts;
    return true;
  }

 private:
  int turn_ = 0, level_ = 0;
  uint64_t stop_until_ = 0, calm_since_ = 0;
};

}  // namespace wc14
