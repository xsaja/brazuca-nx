// Test of sdk/src/filesystem/write_behind.cpp alone (built against stub headers, tools/write_behind_test.sh): a fake SD
// card that stops answering, random writes and reads against a plain copy, truncation, errors, reopening.
#include "../sdk/src/filesystem/write_behind.cpp"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <random>

using namespace rex::filesystem;
using namespace std::chrono;

struct FakeCard {
  std::mutex mutex;  // one request at a time, as the card
  std::vector<uint8_t> bytes;
  std::atomic<int> stall_ms{0};   // the next write takes this long
  std::atomic<int> write_us{0};   // every write
  std::atomic<bool> full{false};
  std::atomic<int> writes{0}, reads{0}, open{0};
} g_card;

struct FakeHandle : FileHandle {
  FakeHandle(const std::filesystem::path& p) : FileHandle(p) { ++g_card.open; }
  ~FakeHandle() override { --g_card.open; }
  bool Read(size_t at, void* to, size_t n, size_t* got) override {
    std::lock_guard lock(g_card.mutex);
    ++g_card.reads;
    *got = at < g_card.bytes.size() ? std::min(n, g_card.bytes.size() - at) : 0;
    std::memcpy(to, g_card.bytes.data() + at, *got);
    return true;
  }
  bool Write(size_t at, const void* from, size_t n, size_t* put) override {
    std::lock_guard lock(g_card.mutex);
    ++g_card.writes;
    if (const int ms = g_card.stall_ms.exchange(0)) std::this_thread::sleep_for(milliseconds(ms));
    if (g_card.write_us) std::this_thread::sleep_for(microseconds(g_card.write_us));
    if (g_card.full) return *put = 0, false;
    if (g_card.bytes.size() < at + n) g_card.bytes.resize(at + n);
    std::memcpy(g_card.bytes.data() + at, from, n);
    *put = n;
    return true;
  }
  bool SetLength(size_t n) override {
    std::lock_guard lock(g_card.mutex);
    g_card.bytes.resize(n);
    return true;
  }
  void Flush() override {}
};
std::unique_ptr<FileHandle> FileHandle::OpenExisting(const std::filesystem::path& p, uint32_t, bool) {
  return std::make_unique<FakeHandle>(p);
}

#define CHECK(x) \
  do { if (!(x)) { std::printf("FAILED line %d: %s\n", __LINE__, #x); std::exit(1); } } while (0)

const std::filesystem::path kPath = "C:/user/cache_drive/replay0.bin";
std::unique_ptr<FileHandle> Open(const std::filesystem::path& p = kPath) {
  return WrapWriteBehind(p, FileHandle::OpenExisting(p, 3));
}
void Drain() {
  while (g_card.open) std::this_thread::sleep_for(milliseconds(1));
}

int main() {
  SetWriteBehindRoot("C:/user/cache_drive");
  size_t n = 0;
  { auto other = Open("C:/user/save.bin"); CHECK(!other->deferred()); }
  { auto other = Open("C:/user/cache_drive_2/x.bin"); CHECK(!other->deferred()); }

  // The match: 30 writes a second of 60 KB while the card stops for 3 s. No write may take long.
  {
    auto f = Open();
    CHECK(f->deferred() && f->SetLength(64 << 20));
    std::vector<uint8_t> frame(60000), back(60000);
    double worst = 0;
    for (int i = 0; i < 150; ++i) {
      if (i == 20) g_card.stall_ms = 3000;
      std::fill(frame.begin(), frame.end(), uint8_t(i + 1));
      const auto t0 = steady_clock::now();
      CHECK(f->Write(size_t(i) * 60000, frame.data(), frame.size(), &n) && n == frame.size());
      if (i >= 10) {  // the replay of what just happened, with the card stopped
        CHECK(f->Read(size_t(i - 10) * 60000, back.data(), back.size(), &n) && n == back.size());
        CHECK(back[0] == uint8_t(i - 9) && back[59999] == uint8_t(i - 9));
      }
      worst = std::max(worst, duration<double, std::milli>(steady_clock::now() - t0).count());
      std::this_thread::sleep_for(milliseconds(33));
    }
    std::printf("card stopped 3 s: the slowest write + read of a frame %.2f ms; %d reads of the card, warnings %d\n",
                worst, int(g_card.reads), g_warns);
    CHECK(worst < 30 && g_card.reads == 0 && g_warns >= 1);
  }
  Drain();
  for (int i = 0; i < 150; ++i) CHECK(g_card.bytes[size_t(i) * 60000 + 59999] == uint8_t(i + 1));
  CHECK(ReadWriteBehindStats().waiting == 0);

  // Emptied while the card is stopped: nothing old comes back.
  {
    auto f = Open();
    std::vector<uint8_t> a(1 << 20, 0xAA), back(1 << 20);
    g_card.stall_ms = 100;
    f->Write(0, a.data(), a.size(), &n);
    std::this_thread::sleep_for(milliseconds(20));
    DiscardWriteBehind(kPath);
    f->SetLength(0);
    f->SetLength(4 << 20);
    CHECK(f->Read(0, back.data(), back.size(), &n) && n == back.size());
    for (uint8_t b : back) CHECK(b == 0);
  }
  Drain();

  // Random writes, reads, lengths and reopenings against a plain copy, with a small memory so that it fills.
  std::mt19937 rng(7);
  for (int round = 0; round < 40; ++round) {
    S().limit = round % 2 ? 4 : 64;
    g_card.write_us = round % 3 ? 200 : 0;
    g_card.bytes.assign(3 << 20, 0);
    std::vector<uint8_t> copy(3 << 20, 0), data(700000), back(700000);
    auto f = Open();
    size_t cursor = 0;
    for (int i = 0; i < 400; ++i) {
      const uint32_t what = rng() % 100;
      if (what < 60) {
        size_t len = 1 + rng() % (rng() % 8 ? 9000 : 600000);
        if (rng() % 4 == 0) cursor = rng() % copy.size();
        for (size_t k = 0; k < len; k += 97) data[k] = uint8_t(rng());
        CHECK(f->Write(cursor, data.data(), len, &n) && n == len);
        if (copy.size() < cursor + len) copy.resize(cursor + len);
        std::memcpy(copy.data() + cursor, data.data(), len);
        cursor += len;
        if (cursor > (6u << 20)) cursor = 0;
      } else if (what < 96) {
        const size_t at = rng() % (copy.size() + 1000), len = 1 + rng() % 700000;
        CHECK(f->Read(at, back.data(), len, &n));
        CHECK(n == (at < copy.size() ? std::min(len, copy.size() - at) : 0));
        CHECK(!n || !std::memcmp(back.data(), copy.data() + at, n));
      } else if (what < 98) {
        const size_t len = rng() % (5 << 20);
        CHECK(f->SetLength(len));
        copy.resize(len);
      } else if (what < 99) {
        f.reset();
        f = Open();
      } else {
        RetireWriteBehind(kPath, true);
        if (rng() % 2) f = Open();
      }
    }
    f.reset();
    Drain();
    CHECK(g_card.bytes == copy);
    CHECK(S().in_use == 0 && S().files.empty());
  }
  std::printf("random: 40 rounds equal; the game waited %d times with 1 MB of memory\n",
              int(ReadWriteBehindStats().waits));

  // A full card: the error reaches the game, and nothing hangs.
  {
    S().limit = 128;
    g_card.write_us = 0;
    g_card.full = true;
    auto f = Open();
    std::vector<uint8_t> a(kBlock, 1);
    bool failed = false;
    for (int i = 0; i < 50 && !failed; ++i) {
      failed = !f->Write(size_t(i) * kBlock, a.data(), a.size(), &n);
      std::this_thread::sleep_for(milliseconds(2));
    }
    CHECK(failed);
    g_card.full = false;
  }
  Drain();
  CHECK(S().in_use == 0 && S().files.empty());
  std::printf("all right\n");
  std::fflush(stdout);
  std::_Exit(0);
}
