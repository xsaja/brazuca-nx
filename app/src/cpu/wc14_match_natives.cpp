// wc14-nx (2026-12-24): the keys and the counters of the match's hand natives (cpu/hot/wc14_curve_natives.h, wc14_pose_natives.h).
#include <cstdint>

#include <rex/cvar.h>
#include <rex/logging.h>

REXCVAR_DEFINE_BOOL(wc14_hand_curves, true, "Katamari/Enhancements",
                    "Hand-written native of a player's plan of a run (sub_82955020, 14 % of a core in the match): the pieces of the speed "
                    "curve side by side; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_pose, true, "Katamari/Enhancements",
                    "Hand-written native of a skeleton's pose (sub_825A5448, 8 % of a core in the match): four bones side by side, each "
                    "joined to its parent at once; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14::match {

// As in cpu/hot/wc14_curve_natives.h.
enum : uint32_t { kCurves = 0, kPose = 1, kCount = 2 };
constexpr uint32_t kReasons = 8, kSlots = 8;
struct alignas(64) TallyOf {
  uint32_t calls, declined, why[kReasons];
};
extern uint8_t g_on[kCount];
bool Read(uint32_t which);
extern TallyOf g_tally[kCount][kSlots];
void ReportTally(uint32_t which, uint32_t slot);

uint8_t g_on[kCount] = {};
TallyOf g_tally[kCount][kSlots] = {};

// Several threads may come here at the first call: each stores the same value.
bool Read(uint32_t which) {
  const bool on = which == kCurves ? bool(REXCVAR_GET(wc14_hand_curves)) : bool(REXCVAR_GET(wc14_hand_pose));
  if (g_on[which] == 0) REXLOG_INFO("[hot] match native {}: {}", which == kCurves ? "wc14_hand_curves" : "wc14_hand_pose", on ? "ON" : "off");
  g_on[which] = on ? 2 : 1;
  return on;
}

// At 4096 calls of a thread and at each doubling: a native that declines most of its calls shows in the first minute.
void ReportTally(uint32_t which, uint32_t slot) {
  const TallyOf t = g_tally[which][slot];
  const double part = 100.0 * t.declined / t.calls;
  if (which == kCurves)
    REXLOG_INFO("[hot] match native speed plan (82955020), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, address {}, "
                "points {}, shape {}, inputs {}, outside {}, tie {}, lost {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2],
                t.why[3], t.why[4], t.why[5], t.why[6], t.why[7]);
  else
    REXLOG_INFO("[hot] match native skeleton pose (825A5448), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, other {}, "
                "address {}, shape {}, order {}, overlap {}, mask {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3],
                t.why[4], t.why[5], t.why[6]);
}

}  // namespace wc14::match
