#!/usr/bin/env python3
"""wc14-nx (2026-12-24): the natives of app/src/cpu/hot/wc14_mixer_natives.h (Send, ReadBus, Scale, Shape, Meter, Copy) against the
generated sub_83927698, sub_83928410, sub_83903B08, sub_83911270, sub_83916C60 and sub_8246BA20 and all they call, on the PC, bit for
bit (guest_pair.py).

A real match's sends and bus reads (out/capt5, out/t/capt5.py), if they are there, and invented ones of every shape: channels,
strides, gains (0, denormal, infinite), voices held and let go, buses empty, full and with the tail of a click, samples of every kind.
Shape is called inside the whole envelope, where tools/audio_natives.py puts it. Compared: r1, r3, the flush mode each leaves (entered
in either), all guest memory but the dead stack, the same memory at every call of the lock with its address, that a declined call wrote
nothing, and that the pages the original marks are marked. An empty bus is answered without its lock: that is the one difference
allowed (and the page of the lock's flag, which ends as it was, may then stay unmarked). Two NaNs are equal whatever their payload.
The times are of a second run of both on the same memory, with a lock that only counts.
Run: py -E tools/tests/mixer_natives_test.py [seed]
"""
import concurrent.futures as cf, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261224

MAIN = r'''
namespace wc14::audio { uint8_t g_on[kCount] = {2, 2, 2, 2, 2, 2}; bool Read(uint32_t) { return true; } TallyOf g_tally[kTallies]; void ReportTally(uint32_t) {} }
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x30000u, kSp = kAt + 0x2F000u, kDead = kAt + 0x2C000u;
constexpr uint32_t kSelf = kAt + 0x1000u, kVoice = kAt + 0x3000u, kMixer = kAt + 0x4000u, kSetA = kAt + 0xC000u, kSetB = kAt + 0xC020u;
constexpr uint32_t kBufA = kAt + 0x10000u, kBufB = kAt + 0x18000u, kBus = kAt + 0x20000u;
static std::vector<uint8_t> before(kSize), want(kSize);
static PPCContext c0, c1;
static int g_fail;
static float g_level = 1.0f; static uint32_t g_odd = 0;  // the block's loudness; one sample in g_odd is anything
static float Sample() {
  if (g_odd && R(g_odd) == 0) {
    const uint32_t k = R(4), u = k == 0 ? uint32_t(rng()) : k == 1 ? (uint32_t(rng()) & 0x807FFFFFu) : k == 2 ? 0x7F800000u | (R(2) << 31) : R(2) << 31;
    float f; std::memcpy(&f, &u, 4); return f;
  }
  return (Un() * 2 - 1) * g_level;
}
static void Fill(uint32_t a, uint32_t n) { for (uint32_t i = 0; i < n; ++i) F(a + 4 * i, Sample()); }
static void Loudness() {
  const uint32_t k = R(10);
  g_level = k == 0 ? 0.0f : k == 1 ? 1e-20f : k == 2 ? 1e-38f : k == 3 ? 30000.0f : k < 7 ? Un() * 0.2f : Un() * 1.5f;
  g_odd = R(12) == 0 ? 20 + R(3000) : 0;
}
static float Gain() { const uint32_t k = R(12); return k == 0 ? 0.0f : k == 1 ? 1.0f : k == 2 ? 1e-40f : k == 3 ? -Un() : k == 4 && R(8) == 0 ? __builtin_inff() : Un() * 1.2f; }
// What the lock saw: which call, where, and all the memory of the test.
static std::vector<uint64_t> g_locks;
static std::vector<std::pair<uint32_t, uint32_t>> g_seen;  // (address, bytes) of a captured call; empty: the sandbox
static uint64_t Hash(uint32_t a, uint32_t n) {
  uint64_t h = n;
  for (uint32_t i = 0; i < n; i += 4) {
    uint32_t w = L(a + i); if ((w & 0x7FFFFFFFu) > 0x7F800000u) w = 0x7FC00000u;
    h = (h ^ w) * 0x9E3779B97F4A7C15ull; h ^= h >> 29;
  }
  return h;
}
static bool g_timing = false;
static void Lock(unsigned kind, PPCContext& ctx) {
  if (g_timing) return;
  g_locks.push_back(kind); g_locks.push_back(ctx.r3.u32); g_locks.push_back(ctx.r1.u32);
  if (g_seen.empty()) g_locks.push_back(Hash(kAt, kDead - kAt));
  else for (auto& [a, n] : g_seen) g_locks.push_back(Hash(a, n));
}
static void Start() {
  std::memset(&c0, 0, sizeof(c0));
  c0.fpscr.InitHost(); R(2) ? c0.fpscr.enableFlushModeUnconditional() : c0.fpscr.disableFlushModeUnconditional();
  c0.r1.u64 = kSp; c0.r3.u64 = kSelf; c0.r4.u64 = kMixer; c0.r13.u64 = kAt;
}
using Fn = void (*)(PPCContext&, uint8_t*);
struct Sum { const char* name; uint64_t ran, left, bad, cards, unlocked, t0, t1, n; };
static void Say(const Sum& s, uint64_t least) {
  std::printf("%-10s compared %llu, different %llu, left to the generated code %llu; pages not marked %llu; without the lock %llu; cycles a call %llu -> %llu\n",
              s.name, s.ran, s.bad, s.left, s.cards, s.unlocked, s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  g_fail |= s.bad || s.cards || s.ran < least;
}
static bool Nan(uint32_t v) { return (v & 0x7FFFFFFFu) > 0x7F800000u; }
template <class N>
static bool Both(Sum& s, Fn original, N native) {
  uint8_t* const m = M(kAt);
  const auto mode = [](PPCContext& c) { const uint32_t v = c.fpscr.csr & c.fpscr.FlushMask; if ((c.fpscr.getcsr() & c.fpscr.FlushMask) != v) std::printf("the host's mode is not the context's\n"), std::exit(5); return v; };
  static PPCContext cs; cs = c1 = c0; std::memcpy(before.data(), m, kSize); std::memset(g_base, 1, 0x100000);
  g_locks.clear(); g_who = s.name; uint64_t q = 0; original(c0, g_base);
  const uint32_t mode0 = mode(c0); const std::vector<uint64_t> locks = std::move(g_locks); g_locks.clear();
  std::memcpy(want.data(), m, kSize); uint8_t marks[kSize >> 12]; std::memcpy(marks, g_base + (kAt >> 12), sizeof marks);
  std::memcpy(m, before.data(), kSize); std::memset(g_base, 1, 0x100000);
  c1.fpscr.setcsr(c1.fpscr.csr); const bool ok = native(c1, g_base);
  if (!ok) {
    ++s.left; if (std::memcmp(m, before.data(), kSize)) ++s.bad, std::printf("%s: a declined call wrote\n", s.name);
    return false;
  }
  const uint32_t mode1 = mode(c1);
  ++s.ran;
  const char* wrong = c1.r1.u64 != kSp ? "r1" : c1.r3.u64 != c0.r3.u64 ? "r3" : mode0 != mode1 ? "the flush mode" : nullptr;
  bool unlocked = false;
  if (locks != g_locks) { if (g_locks.empty() && locks.size() == 8 && c1.r3.u64 == 0) ++s.unlocked, unlocked = true; else if (!wrong) wrong = "the lock's calls"; }
  uint32_t at = 0;
  if (std::memcmp(m, want.data(), kDead - kAt))
    for (uint32_t i = 0; i < kDead - kAt && !at; i += 4) { const uint32_t a = BE(m + i), b = BE(want.data() + i); if (a != b && !(Nan(a) && Nan(b))) at = i, wrong = "memory"; }
  for (uint32_t p = 0; p < sizeof marks; ++p) if (marks[p] == 0 && g_base[(kAt >> 12) + p] != 0 && p < (kDead - kAt) >> 12 && !(unlocked && !std::memcmp(m + p * 4096, before.data() + p * 4096, 4096))) { if (++s.cards < 4) std::printf("%s: page %X not marked\n", s.name, p); break; }
  if (wrong && ++s.bad < 6) std::printf("%s, call %llu: %s; +%X: %08X for %08X; r3 %llX for %llX; channels %u\n", s.name, s.ran, wrong, at, BE(m + at), BE(want.data() + at), c1.r3.u64, c0.r3.u64, M(kSelf + 45)[0]);
  if (s.ran % 4 == 0) {
    static PPCContext t0, t1; g_timing = true; std::memcpy(m, before.data(), kSize); t0 = cs; t0.fpscr.setcsr(t0.fpscr.csr); q = __rdtsc(); original(t0, g_base); q = __rdtsc() - q;
    std::memcpy(m, before.data(), kSize); t1 = cs; t1.fpscr.setcsr(t1.fpscr.csr); uint64_t z = __rdtsc(); native(t1, g_base); z = __rdtsc() - z; g_timing = false;
    if (q < 200000 && z < 200000) s.t0 += q, s.t1 += z, ++s.n;
  }
  return true;
}
#define HOLD(c, b) [&](bool on) { on ? __imp__RtlEnterCriticalSection(c, b) : __imp__RtlLeaveCriticalSection(c, b); }
static bool NativeSend(PPCContext& c, uint8_t* b) { return ::wc14::audio::Send(c, b, HOLD(c, b)); }
static bool NativeRead(PPCContext& c, uint8_t* b) { return ::wc14::audio::ReadBus(c, b, HOLD(c, b)); }
static uint32_t Count() { return R(10) == 0 ? 1 + R(8) : R(2) ? 6 : R(2) ? 2 : R(2) ? 4 : 1; }
static uint32_t Sets(uint32_t align) {  // the mixer's two channel sets
  const uint32_t step = R(12) ? 256 : 256 + (align / 4) * R(4);
  W(kMixer + 30860, kSetA); W(kMixer + 30864, kSetB); W(kSetA + 4, kBufA + align * R(4)); W(kSetB + 4, kBufB + align * R(4)); W(kSetA + 12, step); W(kSetB + 12, step);
  return step;
}

static void Sends(uint32_t ms) {
  Sum s{"send"}; const DWORD t = GetTickCount();
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    std::memset(M(kAt), 0, 0xD000); Loudness();
    for (uint32_t i = 0; i < 200; i += 4) W(kSelf + i, uint32_t(rng()));
    const uint32_t n = R(60) ? Count() : R(10), out = R(3) ? 6 : R(60) ? Count() : R(10), step = Sets(R(30) ? 128 : 16);
    const float gain = Gain();
    W(kSelf + 16, kVoice); M(kSelf + 45)[0] = uint8_t(n); F(kSelf + 52, gain); W(kSelf + 64, R(12) ? kVoice + 0x400 : 0); W(kSelf + 72, kBus + (R(30) ? 0 : 16 * R(9))); M(kSelf + 76)[0] = uint8_t(out);
    M(kSelf + 77)[0] = R(40) == 0; F(kSelf + 124, R(12) ? gain : Gain()); M(kSelf + 128)[0] = R(14) == 0; M(kSelf + 129)[0] = R(20) == 0;
    M(kVoice + 92)[0] = R(20) ? 0 : R(5); M(kVoice + 96)[0] = R(20) == 0; M(kVoice + 97)[0] = R(2);
    Fill(kBufA, step * 8 + 128); Fill(kBus, 256 * 9); W(L(kSelf + 72) + out * 1024, R(9)); Loudness();
    Start(); c0.r5.u64 = R(20) == 0;
    Both(s, __imp__sub_83927698, NativeSend);
  }
  Say(s, 2000);
}
static void Reads(uint32_t ms) {
  Sum s{"bus read"}; const DWORD t = GetTickCount();
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    std::memset(M(kAt), 0, 0xD000); Loudness();
    for (uint32_t i = 0; i < 200; i += 4) W(kSelf + i, uint32_t(rng()));
    const uint32_t n = R(60) ? Count() : R(10); Sets(R(4) ? 128 : 16);
    W(kSelf + 16, kVoice); M(kSelf + 46)[0] = uint8_t(R(15) ? n : R(9)); W(kSelf + 64, kBus + (R(30) ? 0 : 16 * R(9))); M(kSelf + 68)[0] = uint8_t(n); M(kSelf + 69)[0] = R(40) == 0;
    M(kVoice + 97)[0] = R(6) ? 0 : R(3); M(kVoice + 98)[0] = uint8_t(rng());
    Fill(kBufB, 256 * 9); Fill(kBus, 257 * 9); W(L(kSelf + 64) + n * 1024, (R(3) ? 1 + R(20) : 0) | (R(20) == 0 ? 0x80000000u : 0));
    Start(); Both(s, __imp__sub_83928410, NativeRead);
  }
  Say(s, 2000); g_fail |= s.unlocked < 500;
}
static void Scales(uint32_t ms) {
  Sum s{"gain"}; const DWORD t = GetTickCount();
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    Loudness(); Fill(kBufA, 2100); Fill(kBufB, 2100);
    Start(); c0.r3.u64 = (R(4) ? kBufB : kBufA) + 128 * R(4) + (R(40) ? 0 : 16 * R(8)); c0.r4.u64 = kBufA + 16 * R(12); c0.r7.u64 = R(3) ? 256 : 32 * (3 + R(50)) + R(4) * (R(9) == 0);
    c0.f1.f64 = Gain(); c0.f2.f64 = R(4) == 0 ? 0.0 : double(float((Gain() - c0.f1.f64) / 64));
    // the original ends only where its pointers meet: whole blocks, more than two
    if (((c0.r7.u32 << 2) & ~15u & 127u) || c0.r7.u32 < 96) continue;
    Both(s, __imp__sub_83903B08, [](PPCContext& c, uint8_t* b) { return ::wc14::audio::Scale(c, b); });
  }
  Say(s, 2000);
}
static void Shapes(uint32_t ms) {
  Sum s{"envelope"}; const DWORD t = GetTickCount(); auto& n = ::wc14::audio::g_tally[::wc14::audio::kTShape];
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    std::memset(M(kAt), 0, 0xD000); Loudness(); const uint32_t step = Sets(R(2) ? 128 : 16);
    Fill(kBufA, step * 8 + 64); Fill(kBufB, 300);
    M(kSelf + 45)[0] = uint8_t(R(40) ? Count() : 0); M(kSelf + 124)[0] = R(9) == 0; M(kSelf + 125)[0] = R(3) ? 2 : R(3); M(kSelf + 126)[0] = R(4) ? 0 : R(3); M(kSelf + 127)[0] = R(2);
    const double now = 100 * double(Un()); const uint64_t u = std::bit_cast<uint64_t>(now), u2 = std::bit_cast<uint64_t>(R(3) ? now + (Un() - 0.5) * 0.01 : 0.0);
    W(kMixer + 30848, uint32_t(u >> 32)); W(kMixer + 30852, uint32_t(u)); for (uint32_t a : {56u, 80u}) { W(kSelf + a, uint32_t(u2 >> 32)); W(kSelf + a + 4, uint32_t(u2)); }
    F(kSelf + 64, Un() * 0.05f); F(kSelf + 68, Un()); W(kSelf + 72, R(3)); W(kSelf + 76, R(2)); F(kSelf + 88, Un() * 0.05f);
    const uint32_t len = 1 + R(R(2) ? 400 : 5000); W(kSelf + 92, len); W(kSelf + 96, R(20) == 0 ? uint32_t(-int(R(300))) : R(len));
    F(kSelf + 100, Un()); F(kSelf + 104, Un()); F(kSelf + 108, R(3) ? Un() : 1.0f); F(kSelf + 112, 0); F(kSelf + 116, 1); F(kSelf + 120, 48000);
    Start(); Both(s, __imp__sub_83911270, [](PPCContext& c, uint8_t* b) { WithShape(c, b); return true; });
  }
  std::printf("  of them %u times the last loop was asked, %u left to the generated code\n", n.calls, n.declined);
  Say(s, 2000); g_fail |= n.calls < 2000 || n.declined * 4 > n.calls;
}
static void Meters(uint32_t ms) {
  Sum s{"meter"}; const DWORD t = GetTickCount();
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    std::memset(M(kAt), 0, 0xD000); Loudness(); const uint32_t n = R(40) ? Count() : R(10), step = Sets(R(2) ? 128 : 16), kept = R(40) ? 1 + R(20) : R(3);
    Fill(kBufA, step * 8 + 64); for (uint32_t i = 240; i < 368; i += 4) F(kSelf + i, Un() * 0.1f);
    M(kSelf + 46)[0] = uint8_t(n); W(kSelf + 372, kept); const uint32_t a = 388 + 4 * R(20), b = a + 4 * kept * n + 4 * R(9), at = kept ? R(3) ? R(kept) : kept - 1 : 0;
    M(kSelf + 380)[0] = uint8_t(a >> 8); M(kSelf + 381)[0] = uint8_t(a); M(kSelf + 382)[0] = uint8_t(b >> 8); M(kSelf + 383)[0] = uint8_t(b); M(kSelf + 385)[0] = uint8_t(at);
    for (uint32_t i = 0; i < kept * n; ++i) F(kSelf + a + 4 * i, Un() * 0.1f), F(kSelf + b + 4 * i, Un());
    if (kept == 0) continue;  // (the original traps)
    Start(); c0.r4.u64 = kSetA; Both(s, __imp__sub_83916C60, [](PPCContext& c, uint8_t* b) { return ::wc14::audio::Meter(c, b); });
  }
  Say(s, 2000);
}
static void Copies(uint32_t ms) {
  Sum s{"copy"}; const DWORD t = GetTickCount(); g_level = 1; g_odd = 0; Fill(kBufA, 4000);
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    Start(); const uint32_t n = R(3) ? 4 * R(600) : R(5000);
    c0.r3.u64 = kBufB + 4 * R(64) + (R(9) == 0 ? R(4) : 0); c0.r4.u64 = kBufA + 4 * R(64) + (R(9) == 0 ? R(4) : 0); c0.r5.u64 = n;
    Both(s, __imp__sub_8246BA20, [](PPCContext& c, uint8_t* b) { return ::wc14::audio::Copy(b, c.r3.u32, c.r4.u32, c.r5.u32); });
  }
  Say(s, 2000);
}
// The game's own calls: r1, r3, r4, r5 and the blocks, each where it was. The bus of a send was not saved: made up here.
static void Real(const char* name, const std::vector<uint8_t>& f, bool send) {
  Sum s{name}; const auto u = [&](size_t i) { uint32_t v; std::memcpy(&v, &f[i], 4); return v; };
  const auto commit = [](uint32_t a, uint32_t n) { return VirtualAlloc(g_base + (a & ~0xFFFu), ((a & 0xFFFu) + n + 0xFFFu) & ~0xFFFu, MEM_COMMIT, PAGE_READWRITE) != nullptr; };
  uint64_t empty = 0; std::vector<std::vector<uint8_t>> was, orig;
  for (size_t i = 0; i + 20 <= f.size();) {
    const uint32_t r1 = u(i), r3 = u(i + 4), r4 = u(i + 8), r5 = u(i + 12), n = u(i + 16); i += 20; g_seen.clear(); bool ok = commit(r1 - 0x2000, 0x2100);
    for (uint32_t k = 0; k < n; ++k) { const uint32_t a = u(i), z = u(i + 4); i += 8; ok = ok && commit(a, z); if (ok) std::memcpy(M(a), &f[i], z), g_seen.push_back({a, z & ~3u}); i += z; }
    if (!ok) { std::printf("%s: no memory for a call\n", name); g_fail = 1; return; }
    if (send && L(r3 + 64)) { const uint32_t bus = L(r3 + 72), z = M(r3 + 76)[0] * 1024 + 4; commit(bus, z + 256); g_level = 0.3f; g_odd = 0; Fill(bus, z / 4); W(bus + z - 4, R(4)); g_seen.push_back({bus, z}); }
    if (!send) { const uint32_t to = L(L(r4 + 30864) + 4), z = M(r3 + 46)[0] * 1024; commit(to, z); g_seen.push_back({to, z}); }
    Start(); c0.r1.u64 = r1; c0.r3.u64 = r3; c0.r4.u64 = r4; c0.r5.u64 = r5; c1 = c0;
    const auto take = [&](auto& v) { v.clear(); for (auto& [a, z] : g_seen) v.emplace_back(M(a), M(a) + z); };
    take(was); g_locks.clear(); g_who = name; send ? __imp__sub_83927698(c0, g_base) : __imp__sub_83928410(c0, g_base); take(orig);
    const std::vector<uint64_t> locks = std::move(g_locks); g_locks.clear();
    for (size_t k = 0; k < g_seen.size(); ++k) std::memcpy(M(g_seen[k].first), was[k].data(), was[k].size());
    c1.fpscr.setcsr(c1.fpscr.csr); const bool done = send ? NativeSend(c1, g_base) : NativeRead(c1, g_base);
    if (!done) { ++s.left; continue; }
    ++s.ran; bool same = c0.r3.u64 == c1.r3.u64 && c1.r1.u64 == r1 && ((c0.fpscr.csr ^ c1.fpscr.csr) & c0.fpscr.FlushMask) == 0;
    if (locks != g_locks) { if (g_locks.empty() && !send && c1.r3.u64 == 0) ++s.unlocked; else same = false; }
    for (size_t k = 0; k < g_seen.size(); ++k) same = same && !std::memcmp(M(g_seen[k].first), orig[k].data(), orig[k].size());
    if (!same && ++s.bad < 4) std::printf("%s: a call differs (r3 %llX for %llX)\n", name, c1.r3.u64, c0.r3.u64);
  }
  g_seen.clear(); Say(s, 0);
  g_fail |= s.left * 50 > s.ran + s.left;  // the game's own must nearly all be done
}
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize)) return 2;
  const uint32_t ms = @MS@;
  if (argc > 2) { Real("real send", File(argv[1]), true); Real("real read", File(argv[2]), false); }
  Sends(ms * 3 / 10); Reads(ms * 2 / 10); Scales(ms / 10); Shapes(ms * 2 / 10); Meters(ms / 10); Copies(ms / 20);
  std::printf("flush modes proved wrongly: %llu\n", g_flow_wrong); std::puts(g_fail || g_flow_wrong ? "FAILED" : "OK"); return g_fail || g_flow_wrong;
}
'''


def real(name):
    """The saved calls of out/capt5 as the program reads them: r1, r3, r4, r5, the number of blocks, the blocks."""
    path = gp.ROOT + '/out/capt5/%s.bin' % name
    if not os.path.exists(path):
        return b''
    b, at, out = open(path, 'rb').read(), 0, []
    while at + 24 <= len(b):
        n = struct.unpack_from('<I', b, at + 12)[0]
        at += 24
        x = b[at:at + 0x300]
        at += 0x300
        r = lambda k: struct.unpack_from('<Q', x, {1: 16, 2: 24, 3: 0}.get(k, k * 8))[0] & 0xFFFFFFFF
        out.append(struct.pack('<5I', r(1), r(3), r(4), r(5), n))
        for _ in range(n):
            size = struct.unpack_from('<I', b, at + 4)[0]
            out.append(b[at:at + 8 + size])
            at += 8 + size
    return b''.join(out)


def main():
    have, lost = gp.originals(('83927698', '83928410', '83903B08', '83911270', '83916C60', '8246BA20'))
    for k, n in ((1, 'RtlEnterCriticalSection'), (2, 'RtlLeaveCriticalSection')):
        lost.discard(n)
        have[n] = 'static void Lock(unsigned, PPCContext&);\nextern "C" REX_FUNC(__imp__%s) { Lock(%d, ctx); }\n' % (n, k)
    # The envelope once more with its last loop asked for as tools/audio_natives.py does in the copy that runs.
    t = have['sub_83911270']
    at = t.index('loc_839114C4:')
    line = '\tif (cr0.eq) goto loc_8391156C;'
    assert t.count(line, at) == 1
    t = t[:at] + t[at:].replace(line, '\tif (cr0.eq || ::wc14::audio::Shape(ctx, base, r31.u32, r28.u32, r29.u32, r11.u32)) goto loc_8391156C;')
    ours = 'static ' + t.replace('DEFINE_REX_FUNC(sub_83911270)', 'REX_FUNC(WithShape)') + '\n'
    print(len(have), 'functions; without a definition:', sorted(lost))
    files = {n + '.bin': real(n) for n in ('send', 'submix')}
    files = files if all(files.values()) else {}
    flavours = ([], ['-DTEST_FUSED'], ['-DTEST_SWITCH'])
    with cf.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda e: (e, *gp.run(ours + MAIN, have, lost, SEED, e, files)), flavours))
    for e, rc, text in res:
        print('==', {'': 'unfused', '-DTEST_FUSED': 'fused', '-DTEST_SWITCH': "the Switch's floats"}[''.join(e)], 'exit', rc)
        print(text)
    return int(any(rc for _, rc, _ in res))


if __name__ == '__main__':
    sys.exit(main())
