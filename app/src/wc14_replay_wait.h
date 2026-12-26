// wc14-nx (2026-12-25, console run 61's hang; docs/wc14-notes.md): the rule of wc14_replay_wait.cpp, apart from the guest for its test
// (tools/tests/replay_wait_test.cpp).
#pragma once

#include <cstdint>

namespace wc14_replay_wait {

inline constexpr uint32_t kMost = 32;  // jobs looked at behind one another

// Takes `job` off a list whose only ways in and out are pop() (0: empty) and push(job). The ones in front of it go back in their order.
// False: it is not there (someone has it, or it is not due yet), and the list is as it was.
template <typename Pop, typename Push>
bool Take(uint32_t job, Pop&& pop, Push&& push) {
  uint32_t front[kMost];
  uint32_t n = 0;
  bool found = false;
  while (n < kMost) {
    const uint32_t got = pop();
    if (!got) break;
    if (got == job) {
      found = true;
      break;
    }
    front[n++] = got;
  }
  while (n) push(front[--n]);
  return found;
}

}  // namespace wc14_replay_wait
