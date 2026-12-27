"""banjo_deko3d_command_stage_poll_rest_us (wc14-nx, 2026-12-27): the worker's wait and the hand-over, taken as they are written in
banjo_renut_record.cpp, between two threads: every chunk is played once and in order, a hand-over that finds the worker asleep always
wakes it, and the looks and the wakes are few.   py -3 tools/tests/stage_rest_test.py [seconds a case]"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
src = (ROOT / "app/src/renut_engine/gpu/banjo_renut_record.cpp").read_text(encoding="utf8")
wait = re.search(r"      std::unique_lock lock\(g_mutex\);\n      std::chrono::steady_clock::time_point idle_since\{\};\n.*?\n      \}\n(?=      if \(g_queue\.empty\(\)\))", src, re.S)[0]
hand = re.search(r"      bool wake;\n      \{\n        std::lock_guard lock\(g_mutex\);\n        g_queue\.push_back\(c\);.*?\n      if \(wake\) \{.*?\n      \}\n", src, re.S)[0]
nap = "std::this_thread::sleep_for(std::chrono::microseconds(poll_us));"
assert wait.count(nap) == 1
wait = wait.replace(nap, "Nap(poll_us);")  # Windows rounds a sleep up to 15 ms: here it is as long as it says
code = r"""
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <mutex>
#include <random>
#include <thread>
struct Chunk { uint64_t n; std::chrono::steady_clock::time_point at; };
std::mutex g_mutex; std::condition_variable g_work; std::deque<Chunk*> g_queue;
bool g_worker_waiting = false, g_stop = false; uint64_t g_published = 0; std::atomic<uint64_t> g_wakes{0}; std::atomic<int> g_ab_off{0};
bool g_deko3d_stage = true; int poll_us = 200, rest_us = 400;
uint64_t played = 0, wrong = 0, late = 0; double worst = 0;
void Nap(double us) { const auto t = std::chrono::steady_clock::now() + std::chrono::duration<double, std::micro>(us); while (std::chrono::steady_clock::now() < t) std::this_thread::yield(); }
void Worker() {
  for (;;) {
    Chunk* c = nullptr;
    {
@WAIT@
      if (g_queue.empty()) return;
      c = g_queue.front(); g_queue.pop_front();
    }
    const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - c->at).count();
    worst = std::max(worst, us), late += us > 50000;
    wrong += c->n != played, ++played;
    delete c;
  }
}
void Publish(uint64_t n) {
  Chunk* c = new Chunk{n, std::chrono::steady_clock::now()};
@HAND@
}
int main(int argc, char** argv) {
  const double seconds = std::atof(argv[1]); rest_us = std::atoi(argv[2]);
  std::thread w(Worker); std::mt19937 r(7); uint64_t n = 0; const auto start = std::chrono::steady_clock::now();
  const auto until = Nap;
  while (std::chrono::steady_clock::now() - start < std::chrono::duration<double>(seconds)) {
    Publish(n++);
    switch (r() % 8) {  // bursts, gaps around the look and the rest, and long ones
      case 0: until(double(r() % 700)); break;
      case 1: until(rest_us + double(r() % 60) - 30.0); break;
      case 2: until(double(r() % 1500)); break;
      default: until(double(r() % 12)); break;
    }
  }
  { std::lock_guard l(g_mutex); g_stop = true; } g_work.notify_all(); w.join();
  std::printf("rest %d us: %llu handed over, %llu played, %llu out of order, %llu over 50 ms (worst %.1f ms), %llu wakes\n", rest_us,
              (unsigned long long)n, (unsigned long long)played, (unsigned long long)wrong, (unsigned long long)late, worst / 1000, (unsigned long long)g_wakes.load());
  return n != played || wrong || late;
}
""".replace("@WAIT@", wait).replace("@HAND@", hand)
out = ROOT / "out/t"
(out / "stage_rest_test.cpp").write_text(code, encoding="utf8")
subprocess.run(["clang++", "-std=c++20", "-O2", str(out / "stage_rest_test.cpp"), "-o", str(out / "stage_rest_test.exe")], check=True)
seconds = sys.argv[1] if len(sys.argv) > 1 else "8"
runs = [subprocess.Popen([str(out / "stage_rest_test.exe"), seconds, rest]) for rest in ("0", "1", "400")]
bad = any([r.wait(timeout=120) for r in runs])
print("FAILED" if bad else "ok")
sys.exit(bad)
