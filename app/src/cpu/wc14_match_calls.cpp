// wc14-nx (2026-12-26): the match's hand natives that the localized copies call out of line (tools/match_natives.py, INNER): one body
// for the 106 copies that held the original inside them. A hot source (app/CMakeLists.txt): the copies' own compile options.
#include "cpu/banjo_hot_prelude.h"

namespace wc14::match {

[[gnu::hot, gnu::noinline]] double AngleOf(double in1, double in2) noexcept {
#if defined(WC14_SWITCH_FLOATS)
  if (On(kHeading)) [[likely]] {
    const float x = float(in1), z = float(in2);
    float angle;
    if (double(x) == in1 && double(z) == in2 && heading::Angle(x, z, angle)) [[likely]] return double(angle);
  }
#endif
  return heading::Whole(in1, in2);
}

}  // namespace wc14::match
