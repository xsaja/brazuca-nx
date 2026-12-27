// wc14-nx (2026-12-24): the keys and the counters of the match's hand natives (cpu/hot/wc14_curve_natives.h, wc14_pose_natives.h,
// wc14_step_natives.h).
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
REXCVAR_DEFINE_BOOL(wc14_hand_heading, true, "Katamari/Enhancements",
                    "Hand-written native of the angle of a direction (sub_825AFB18, 3 % of a core in the match): divisions instead of four "
                    "estimates refined in a row; the same number")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_lanes, true, "Katamari/Enhancements",
                    "Hand-written native of how free a way between two places is of players (sub_8355EDF0, 2 % of a core in the match): the "
                    "angle first, the distance only of those it leaves; the same number")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_replay, true, "Katamari/Enhancements",
                    "Hand-written natives of the replay's recording (sub_8240E788, its compressor, and sub_825A0CE0, what changed since the "
                    "last picture; 4 % of a core in the match): eight bytes at a time; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_fades, true, "Katamari/Enhancements",
                    "Hand-written native of a list of numbers through a curve (sub_83808690, 2 % of a core in the match); the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_bones, true, "Katamari/Enhancements",
                    "Hand-written natives of the matrices the models are drawn with (sub_82FF6B78 and sub_82FF6CA0, 3.5 % of a core in the "
                    "match): the skins' matrices asked for in time; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_runs, true, "Katamari/Enhancements",
                    "Hand-written native of how a player gets to a place far off (sub_8328FE28, 3 % of a core in the match): one number "
                    "where the game holds four; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);
REXCVAR_DEFINE_BOOL(wc14_hand_moves, true, "Katamari/Enhancements",
                    "Hand-written native of which animations fit what a player wants to do (sub_82F63E40, 1.4 % of a core in the match): a "
                    "block nothing of which fits any more is left there; the same bytes")
    .lifecycle(rex::cvar::Lifecycle::kInitOnly);

namespace wc14::match {

// As in cpu/hot/wc14_curve_natives.h.
enum : uint32_t { kCurves = 0, kPose, kHeading, kReplay, kFades, kLanes, kBones, kRuns, kMoves, kCount };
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
  static constexpr const char* kKey[kCount] = {"wc14_hand_curves", "wc14_hand_pose", "wc14_hand_heading", "wc14_hand_replay", "wc14_hand_fades",
                                                 "wc14_hand_lanes",  "wc14_hand_bones", "wc14_hand_runs", "wc14_hand_moves"};
  const bool on = which == kCurves    ? bool(REXCVAR_GET(wc14_hand_curves))
                  : which == kPose    ? bool(REXCVAR_GET(wc14_hand_pose))
                  : which == kHeading ? bool(REXCVAR_GET(wc14_hand_heading))
                  : which == kReplay  ? bool(REXCVAR_GET(wc14_hand_replay))
                  : which == kFades   ? bool(REXCVAR_GET(wc14_hand_fades))
                                      : which == kLanes ? bool(REXCVAR_GET(wc14_hand_lanes))
                                      : which == kBones ? bool(REXCVAR_GET(wc14_hand_bones))
                                      : which == kRuns  ? bool(REXCVAR_GET(wc14_hand_runs))
                                      : bool(REXCVAR_GET(wc14_hand_moves));
  if (g_on[which] == 0) REXLOG_INFO("[hot] match native {}: {}", kKey[which], on ? "ON" : "off");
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
  else if (which == kPose)
    REXLOG_INFO("[hot] match native skeleton pose (825A5448), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, other {}, "
                "address {}, shape {}, order {}, overlap {}, mask {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3],
                t.why[4], t.why[5], t.why[6]);
  else if (which == kHeading)  // only what it leaves is counted
    REXLOG_INFO("[hot] match native heading (825AFB18), thread {}: {} calls left to the generated code", slot, t.declined);
  else if (which == kReplay)
    REXLOG_INFO("[hot] match native replay (8240E788, 825A0CE0), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, "
                "address {}, level {}, length {}, overlap {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3], t.why[4]);
  else if (which == kLanes)
    REXLOG_INFO("[hot] match native lanes (8355EDF0), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, address {}, "
                "inputs {}, angle {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3]);
  else if (which == kBones)
    REXLOG_INFO("[hot] match native bones (82FF6B78, 82FF6CA0), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, "
                "other {}, address {}, overlap {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3]);
  else if (which == kRuns)
    REXLOG_INFO("[hot] match native runs (8328FE28), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, address {}, "
                "inputs {}, table {}, angle {}, near {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3], t.why[4], t.why[5]);
  else if (which == kMoves)
    REXLOG_INFO("[hot] match native moves (82F63E40), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, address {}, "
                "shape {}, space {}, table {}, overlap {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3], t.why[4], t.why[5]);
  else
    REXLOG_INFO("[hot] match native fades (83808690), thread {}: {} calls, {} left to the generated code ({:.2f} %): off {}, address {}, "
                "not ready {}, kind {}, overlap {}", slot, t.calls, t.declined, part, t.why[0], t.why[1], t.why[2], t.why[3], t.why[4]);
}

}  // namespace wc14::match
