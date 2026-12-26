// wc14-nx (2026-12-26): app/src/wc14_core_balance_rule.h on a made-up core 3: what the system takes there changes from one quarter of a
// second to the next, and the sound's blocks that go there take what is idle.
//   clang++ -std=c++20 -O2 -I app/src tools/tests/core_balance_test.cpp -o out/t/core_balance_test.exe && out/t/core_balance_test.exe
#include <cstdio>
#include <functional>
#include <random>

#include "wc14_core_balance_rule.h"

using wc14::CoreBalanceRule;
static int failed = 0;
static void Check(bool ok, const char* what) {
  std::printf("%s %s\n", ok ? "  ok  " : "  FAIL", what);
  failed += !ok;
}

struct Result {
  double idle = 0, share = 0, low = 100, full = 0;  // means; the lowest idle; looks with under 1 % idle, %
  int last = 0;
};
// others(t): points of core 3 that are not the sound's, at second t. load: the sound's.
static Result Run(CoreBalanceRule& r, double seconds, double load, const std::function<double(double)>& others,
                  const std::function<bool(double)>& trouble = [](double) { return false; }, uint64_t from = 0, bool busy = true) {
  Result out;
  int n = 0;
  for (double t = 0; t < seconds; t += 0.25, ++n) {
    int there = 0;
    for (int b = 0; b < 47; ++b) there += r.Next();  // 187.5 blocks a second
    const double idle = std::max(0.0, 100.0 - others(t) - load * there / 47.0);
    r.Look(from + uint64_t((t + 0.25) * 1e9), idle, load, trouble(t), busy);
    out.idle += idle, out.share += r.share, out.low = std::min(out.low, idle), out.full += idle < 1.0;
  }
  out.idle /= n, out.share /= n, out.full *= 100.0 / n, out.last = r.share;
  return out;
}

int main() {
  std::mt19937 g(7);
  std::normal_distribution<double> noise(0.0, 2.5);
  {
    CoreBalanceRule r;
    const Result a = Run(r, 60, 31, [&](double) { return 92.0 + noise(g); });
    std::printf("run 63 as it was (92 taken): share %.1f of 16, idle %.1f, under 1 %% idle %.1f %% of the looks\n", a.share, a.idle, a.full);
    Check(a.share < 2.0 && a.idle > 4.5, "a full core 3 gets next to nothing");
  }
  {
    CoreBalanceRule r;
    const Result a = Run(r, 60, 31, [&](double) { return 82.0 + noise(g); });
    std::printf("with the decoder lighter (82 taken): share %.1f of 16, idle %.1f, under 1 %% idle %.1f %%\n", a.share, a.idle, a.full);
    Check(a.share > 3.0 && a.idle > 5.0 && a.full < 2.0, "with room it takes a fifth or more and keeps the reserve");
  }
  {
    CoreBalanceRule r;
    const Result a = Run(r, 60, 31, [&](double) { return 50.0 + noise(g); });
    Check(a.last == r.most && a.share > 7.0, "an empty core 3: half of the blocks, never more");
  }
  {
    CoreBalanceRule r;
    int at = -1;
    double low = 0;
    Run(r, 40, 31, [&](double t) {
      if (t >= 20.5 && at < 0) at = r.share;  // two looks after the system wakes up at 20 s
      low += t >= 20.5 && 100 - (t >= 20 ? 95.0 : 60.0) - 31 * r.share / 16.0 < 0;
      return t >= 20 ? 95.0 : 60.0;
    });
    std::printf("the system takes 35 points more at 20 s: share %d half a second later, %.0f looks past full\n", at, low);
    Check(at == 0 && low == 0, "it lets go within half a second");
  }
  {
    CoreBalanceRule r;
    double back = -1;
    Run(r, 30, 31, [&](double t) {
      if (t > 10.5 && r.share > 0 && back < 0) back = t;
      return 60.0;
    }, [](double t) { return t == 10.0; });
    std::printf("the sound late at 10 s: nothing until %.2f s\n", back);
    Check(back >= 15.0 && back < 16.5 && r.stops == 1, "late sound: all back, five seconds");
    CoreBalanceRule q;
    double time_on = 0;
    Run(q, 300, 31, [&](double) { return time_on += q.share > 0, 60.0; }, [&](double) { return q.share >= 2; });
    std::printf("a console where it always makes the sound late: %u tries in 5 minutes, %.1f %% of the time\n", q.stops, 100 * time_on / 1200);
    Check(q.stops <= 12 && time_on / 1200 < 0.05, "it stops trying");
  }
  {
    CoreBalanceRule r;
    const Result a = Run(r, 10, 31, [&](double) { return 40.0; }, [](double) { return false; }, 0, false);
    Check(a.share == 0.0, "outside a match: nothing");
  }
  {
    CoreBalanceRule r;
    r.share = 5;
    int n = 0, together = 0, run = 0;
    for (int i = 0; i < 1600; ++i) {
      const bool there = r.Next();
      n += there, run = there ? run + 1 : 0, together = std::max(together, run);
    }
    Check(n == 500 && together == 1, "5 of 16: 500 of 1,600 blocks, never two together");
  }
  std::printf(failed ? "FAIL\n" : "OK\n");
  return failed;
}
