#!/usr/bin/env python3
"""wc14-nx (2026-12-24): the natives of app/src/cpu/hot/wc14_step_natives.h (Heading, Squeeze, Changes, Fades, Way) against the generated
sub_825AFB18, sub_8240E788, sub_825A0CE0, sub_83808690 and sub_8355EDF0 and all they call, on the PC, bit for bit (guest_pair.py).

A real match's calls (out/capt4, out/t/capt4.py) if they are there, those with changes, and invented ones: directions of every size
and on the angles where the original changes its formula; blocks from 16 bytes to 200 KB, alike, repeating and random (so the
compressor's 16-bit places move on); numbers of every kind for the curves. Compared: the result, all guest memory but the dead stack
and the compressor's work memory, that a declined call wrote nothing, and that the pages the original marks are marked.
Run: py -E tools/tests/step_natives_test.py [seed]
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261224

MAIN = r'''
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x140000u, kSp = kAt + 0x13F000u, kDead = kAt + 0x138000u;
static std::vector<uint8_t> before(kSize), want(kSize);
static float AsF(uint32_t u) { float f; std::memcpy(&f, &u, 4); return f; }
static uint32_t AsU(float f) { uint32_t u; std::memcpy(&u, &f, 4); return u; }
static uint64_t AsD(double d) { uint64_t u; std::memcpy(&u, &d, 8); return u; }
static PPCContext c0, c1;
static int g_fail;
static void Start() {
  std::memset(&c0, 0, sizeof(c0));
  c0.fpscr.InitHost(); c0.fpscr.enableFlushModeUnconditional();
  c0.r1.u64 = kSp; c0.r13.u64 = kAt;
}
using Fn = void (*)(PPCContext&, uint8_t*);
struct Sum { const char* name; uint64_t ran, left, odd_left, bad, cards, t0, t1, n; };
static void Say(const Sum& s) {
  std::printf("%-8s compared %llu, different %llu, left to the generated code %llu (and %llu meant to be); pages not marked %llu; cycles a call %llu -> %llu\n",
              s.name, s.ran, s.bad, s.left, s.odd_left, s.cards, s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  g_fail |= s.bad || s.cards;
}
// Both over the memory [lo, hi) of the guest; `skip`: a part whose contents nobody reads after the call.
template <class N>
static bool Both(Sum& s, Fn original, N native, uint32_t used, uint32_t skip, uint32_t skip_n, bool odd, bool result) {
  uint8_t* const m = M(kAt);
  c1 = c0;
  std::memcpy(before.data(), m, used); std::memset(g_base, 1, 0x100000);
  g_who = "original"; uint64_t q = __rdtsc(); original(c0, g_base); const uint64_t q0 = __rdtsc() - q;
  std::memcpy(want.data(), m, used); static std::vector<uint8_t> marks(0x100000); std::memcpy(marks.data(), g_base, 0x100000);
  std::memcpy(m, before.data(), used); std::memset(g_base, 1, 0x100000);
  c1.fpscr.disableFlushModeUnconditional();
  g_who = "native"; q = __rdtsc(); const bool ok = native(c1, g_base); const uint64_t q1 = __rdtsc() - q;
  if (!ok) {
    ++(odd ? s.odd_left : s.left);
    if (std::memcmp(m, before.data(), used)) ++s.bad, std::printf("%s: a declined call wrote\n", s.name);
    return false;
  }
  ++s.ran; s.t0 += q0, s.t1 += q1, ++s.n;
  if (skip_n) std::memcpy(want.data() + (skip - kAt), m + (skip - kAt), skip_n);
  bool same = !std::memcmp(m, want.data(), used) && c1.r1.u64 == kSp && (!result || c1.r3.u64 == c0.r3.u64);
  for (uint32_t p = kAt >> 12; p < (kAt + used) >> 12; ++p)
    if (marks[p] == 0 && g_base[p] != 0 && !(skip_n && p >= skip >> 12 && p < (skip + skip_n) >> 12)) { ++s.cards; break; }
  if (!same && ++s.bad < 5) {
    uint32_t i = 0; while (i < used && m[i] == want[i]) ++i;
    std::printf("%s: call %llu, r3 %llX for %llX, first other byte at +%X: %02X for %02X\n", s.name, s.ran, c1.r3.u64, c0.r3.u64, i, i < used ? m[i] : 0, i < used ? want[i] : 0);
  }
  return true;
}

static void Headings(const std::vector<uint8_t>& calls, uint32_t ms) {
  Sum s{"heading"}; uint64_t real = 0, whole = 0, whole_n = 0, whole_bad = 0;
  const auto one = [&](double x, double z, bool odd) {
    Start(); c0.f1.f64 = x; c0.f2.f64 = z; c1 = c0;
    uint64_t q = __rdtsc(); __imp__sub_825AFB18(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    c1.fpscr.enableFlushModeUnconditional();  // the angle as a function of its own (AngleOf), what it leaves included
    q = __rdtsc(); const double all = ::wc14::match::heading::Whole(x, z); const uint64_t q2 = __rdtsc() - q;
    if (q2 < 20000) whole += q2, ++whole_n;
    if (AsD(all) != AsD(c0.f1.f64) && !(x != x && z != z && all != all && c0.f1.f64 != c0.f1.f64) && ++whole_bad < 12)  // of two NaNs, either std::printf("whole %a %a: %a (%llX) for %a (%llX)\n", x, z, all, AsD(all), c0.f1.f64, AsD(c0.f1.f64));
    c1.fpscr.disableFlushModeUnconditional();
    q = __rdtsc(); const bool ok = ::wc14::match::Heading(c1); const uint64_t q1 = __rdtsc() - q;
    if (!ok) { ++(odd ? s.odd_left : s.left); if (AsD(c1.f1.f64) != AsD(x)) ++s.bad; return; }
    ++s.ran; if (q0 < 20000 && q1 < 20000) s.t0 += q0, s.t1 += q1, ++s.n;
    if (AsD(c0.f1.f64) != AsD(c1.f1.f64) && ++s.bad < 8) std::printf("heading %a %a: %a for %a\n", x, z, c1.f1.f64, c0.f1.f64);
  };
  for (size_t i = 0; i + 8 <= calls.size(); i += 8) { float v[2]; std::memcpy(v, calls.data() + i, 8); one(v[0], v[1], false); ++real; }
  const Sum r = s;
  std::printf("  the game's own: %llu, left %llu, different %llu\n", real, r.left, r.bad);
  static const float turn[] = {1.0f, 0x1.bb67aep+0f, 0x1.126146p-2f, 0x1p-12f, 0x1.279a74p-1f, 0x1.ddb3d8p+1f, 0x1p-126f, 0x1p126f, 0};
  const DWORD t = GetTickCount();
  while (GetTickCount() - t < ms) for (int k = 0; k < 4096; ++k) {
    const uint32_t kind = R(12); float x, z; bool odd = false;
    if (kind < 5) x = (Un() - 0.5f) * 130, z = (Un() - 0.5f) * 90;
    else if (kind < 7) { x = (Un() - 0.5f) * 100; z = AsU(x * turn[R(8)]) ? AsF(AsU(x * turn[R(8)]) + R(7) - 3) : 0; }
    else if (kind == 7) x = R(2) ? 0.0f : -0.0f, z = R(3) ? Un() - 0.5f : R(2) ? 0.0f : -0.0f;
    else if (kind == 8) z = R(2) ? 0.0f : -0.0f, x = Un() - 0.5f;
    else if (kind == 9) x = std::ldexp(Un() - 0.5f, int(R(120)) - 60), z = std::ldexp(Un() - 0.5f, int(R(120)) - 60);
    else if (kind == 10) x = AsF((R(2) << 31) | (64 + R(128)) << 23 | 0x7FFFFF), z = AsF((R(2) << 31) | (64 + R(128)) << 23 | (R(2) ? 0x7FFFFF : R(1 << 23))), odd = true;
    else x = AsF(uint32_t(rng())), z = AsF(uint32_t(rng())), odd = true;
    one(x, z, odd);
  }
  for (float x : {0.0f, -0.0f, 1.0f, -1.0f, 1e-40f, __builtin_inff(), -__builtin_inff(), __builtin_nanf("")}) for (float z : {0.0f, -0.0f, 1.0f, -1.0f, 1e-40f, __builtin_inff(), __builtin_nanf("")}) one(x, z, true);
  one(0.1, 0.2, true);  // not floats
  Say(s);
  std::printf("  the angle's own function: %llu, different %llu, %.0f cycles\n", whole_n, whole_bad, double(whole) / double(whole_n ? whole_n : 1));
  g_fail |= whole_bad != 0;
#if defined(TEST_SWITCH)
  g_fail |= r.left || s.ran < 100000 || s.left * 20 > s.ran;
#endif
}

static uint32_t g_len;
static void Replays(const std::vector<uint8_t>& calls, uint32_t ms) {
  Sum s{"replay"}; std::vector<std::vector<uint8_t>> real;
  for (size_t i = 0; i + 4 <= calls.size();) { uint32_t n; std::memcpy(&n, &calls[i], 4); real.emplace_back(calls.begin() + i + 4, calls.begin() + i + 4 + n); i += 4 + n; }
  constexpr uint32_t self = kAt + 0x100, src = kAt + 0x1000, out = kAt + 0x48000, work = kAt + 0xA0000;
  uint64_t in_bytes = 0, out_bytes = 0;
  const auto one = [&](const uint8_t* p, uint32_t n, uint32_t level, bool odd) {
    std::memset(M(kAt), 0xCD, 0x1000); for (uint32_t i = out; i < out + n + n / 64 + 256; i += 4) W(i, uint32_t(i * 2654435761u));
    const uint32_t from = src + R(8), to = out + R(8);
    std::memcpy(M(from), p, n);
    W(self + 16, level); W(self + 20, n); W(self + 40, from); W(self + 44, to);
    Start(); c0.r3.u64 = self; c0.r4.u64 = work;
    if (Both(s, __imp__sub_8240E788, [](PPCContext& c, uint8_t* b) { return ::wc14::match::Squeeze(c, b); }, kDead - kAt, work, 0x20000, odd, false)) in_bytes += n, out_bytes += L(self + 24);
  };
  for (auto& r : real) one(r.data(), uint32_t(r.size()), 2, false);
  std::printf("  the game's own: %llu, left %llu, different %llu; %.1f %% of their size; cycles %llu -> %llu\n", s.ran, s.left, s.bad, 100.0 * out_bytes / (in_bytes | 1), s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  const DWORD t = GetTickCount(); std::vector<uint8_t> v;
  for (uint32_t it = 0; GetTickCount() - t < ms; ++it) {
    const uint32_t kind = it % 10; v.clear();
    if (kind < 3 && !real.empty()) {  // a real one, changed here and there, sometimes two in a row (over 131,072 bytes)
      v = real[R(uint32_t(real.size()))]; if (kind == 2) { const auto& w = real[R(uint32_t(real.size()))]; v.insert(v.end(), w.begin(), w.end()); }
      for (uint32_t k = R(2000); k; --k) v[R(uint32_t(v.size()))] = uint8_t(rng());
    } else {
      v.resize(kind < 6 ? 16 + R(600) : 16 + R(kind == 9 ? 200000 : 20000));
      const uint32_t of = R(3) ? 1 + R(6) : 256, behind = 1 + R(R(3) ? 40 : 20000);
      for (uint32_t i = 0; i < v.size(); ++i) v[i] = i >= behind && R(40) ? v[i - behind] : uint8_t(R(of) * 17);
    }
    const bool odd = R(30) == 0;
    one(v.data(), uint32_t(v.size()), odd ? 1 + R(6) : 2, odd);
  }
  Say(s); g_fail |= s.left || s.ran < 40;
}

static void Changed(const std::vector<uint8_t>& calls, uint32_t ms) {
  Sum s{"changes"}; constexpr uint32_t was = kAt + 0x1000, now = kAt + 0x31000, out = kAt + 0x61000;
  const auto one = [&](const uint8_t* a, const uint8_t* b, uint32_t n, bool odd) {
    for (uint32_t i = out; i < out + n + n / 8 + 64; i += 4) W(i, uint32_t(i * 2654435761u));
    const uint32_t p = was + R(16), q = now + R(16), o = out + R(16);
    std::memcpy(M(p), a, n); std::memcpy(M(q), b, n);
    Start(); c0.r3.u64 = p; c0.r4.u64 = q; c0.r5.u64 = n; c0.r6.u64 = o;
    Both(s, __imp__sub_825A0CE0, [](PPCContext& c, uint8_t* b) { return ::wc14::match::Changes(c, b); }, 0x91000, 0, 0, odd, true);
  };
  size_t i = 0;
  for (; i + 4 <= calls.size();) { uint32_t n; std::memcpy(&n, &calls[i], 4); one(&calls[i + 4], &calls[i + 4 + n], n, false); i += 4 + 2 * size_t(n); }
  std::printf("  the game's own: %llu, left %llu, different %llu; cycles %llu -> %llu\n", s.ran, s.left, s.bad, s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  std::vector<uint8_t> a, b; const DWORD t = GetTickCount();
  while (GetTickCount() - t < ms) {
    const uint32_t n = R(8) ? 64 + R(R(4) ? 400 : 40000) : 1 + R(63), rate = R(4) ? 1 + R(100) : 2000; a.resize(n); b.resize(n);
    for (uint32_t k = 0; k < n; ++k) a[k] = uint8_t(rng()), b[k] = R(rate) ? a[k] : uint8_t(rng());
    if (R(4) == 0) b[n - 1] = a[n - 1]; else if (R(4) == 0) b[n - 1] = a[n - 1] + 1;
    one(a.data(), b.data(), n, n < 64);
  }
  Say(s); g_fail |= s.left || s.ran < 100;
}

static void Curves(const std::vector<uint8_t>& calls, uint32_t ms) {
  Sum s{"fades"};
  uint64_t firsts = 0;
  const auto one = [&](const std::vector<uint32_t>& data, uint32_t whole, uint32_t scale, uint32_t kind, bool ready, bool odd) {
    constexpr uint32_t self = kAt + 0x100, a = kAt + 0x200, b = kAt + 0x300, owner = kAt + 0x2000, shape = kAt + 0x2800, what = kAt + 0x400, from = kAt + 0x3000, res = kAt + 0x500, to = kAt + 0x9000;
    const uint32_t n = uint32_t(data.size()), up = 1 + R(9), in = 32 * (1 + R(4)), behind = 32 * (1 + R(4));
    for (uint32_t i = kAt; i < kAt + 0x10000; i += 4) W(i, uint32_t(i * 2654435761u));
    W(self, res); W(self + 4, a); W(self + 8, b); W(self + 32, 0x40); W(a + 8, owner); W(b, what - 0x40); W(owner, up); W(owner + 8, kAt + 0x600); W(owner + 12, 16);
    W(owner - (up << 5) + 48, n << 16); W(what, from); W(what + 4, whole); W(what + 8, kind); W(what + 12, scale);
    W(from + 28, in << 16); W(res, to); W(res + 4, ready ? 0x01000000u : 0); W(to + 28, behind << 16);
    for (uint32_t i = 0; i < n; ++i) W(from + in + 4 * i, data[i]);
    if (!ready) {  // its first use: the pose's own shape, which says how many numbers are set to 0.0 first (mostly the call's own number)
      const uint32_t own = 1 + R(9), all = R(3) ? n : R(2) ? n + R(40) : R(n + 1);
      if (all == n && R(2)) W(to + 20, owner); else W(to + 20, shape), W(shape, own), W(shape - (own << 5) + 48, all << 16);
      ++firsts;
    }
    Start(); c0.r3.u64 = self;
    Both(s, __imp__sub_83808690, [](PPCContext& c, uint8_t* b) { return ::wc14::match::Fades(c, b); }, 0x10000, 0, 0, odd, false);
  };
  std::vector<uint32_t> d; uint64_t cut = 0; std::vector<std::vector<uint32_t>> real;
  for (size_t i = 0; i + 16 <= calls.size();) {
    uint32_t h[4]; std::memcpy(h, &calls[i], 16); d.resize(h[0]); for (uint32_t k = 0; k < h[0]; ++k) d[k] = BE(&calls[i + 16 + 4 * k]);
    one(d, h[1], h[2], h[3], true, false); one(d, h[1], h[2], h[3], false, false); if (real.size() < 50) real.push_back(d); i += 16 + 4 * size_t(h[0]);
  }
  std::printf("  the game's own: %llu, left %llu, different %llu; cycles %llu -> %llu\n", s.ran, s.left, s.bad, s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  static const uint32_t odd_ones[] = {0, 0x80000000, 0x00000001, 0x80000001, 0x7F800000, 0xFF800000, 0x7F7FFFFF, 0x7E800000, 0x7E7FFFFF, 0x3FFFFFFF, 0x7FC00000, 0xFFC00000};
  const DWORD t = GetTickCount();
  while (GetTickCount() - t < ms) {
    d.resize(1 + R(R(3) ? 60 : 1000)); const float whole = R(6) ? Un() * 3 : R(2) ? 0.0f : -Un(), scale = R(6) ? Un() * 3 : R(2) ? 1.0f : -Un(); const bool wild = R(4) == 0;
    for (auto& x : d) x = wild && R(4) == 0 ? odd_ones[R(12)] : R(3) ? AsU(Un() * 4) : R(2) ? AsU(whole / (Un() + 1e-3f)) : AsU((Un() - 0.3f) * 1000);
    one(d, AsU(whole), AsU(scale), R(4), R(3) == 0, false);
  }
  Say(s); std::printf("  first uses of a result: %llu\n", (unsigned long long)firsts); g_fail |= s.left || s.ran < 1000 || firsts < 500;
}
static void Ways(const std::vector<uint8_t>& calls, uint32_t ms) {
  Sum s{"lanes"}; constexpr uint32_t from = kAt + 0x100, to = kAt + 0x120, list = kAt + 0x200, men = kAt + 0x1000;
  struct Call { uint32_t n; float f1, f2; uint32_t near_; uint32_t a[4], b[4]; };  // then 368 bytes a player
  const auto one = [&](const Call& c, const uint8_t* players, bool odd) {
    std::memset(M(kAt), 0, 0x1000);
    for (int k = 0; k < 4; ++k) W(from + 4 * k, c.a[k]), W(to + 4 * k, c.b[k]);
    for (uint32_t i = 0; i < c.n; ++i) W(list + 4 * i, men + 384 * i), std::memcpy(M(men + 384 * i), players + 368 * i, 368);
    Start(); c0.r3.u64 = from; c0.r4.u64 = to; c0.r6.u64 = list; c0.r7.u64 = c.n; c0.r8.u64 = c.near_; c0.f1.f64 = c.f1; c0.f2.f64 = c.f2;
    c1 = c0; std::memcpy(before.data(), M(kAt), 0x8000);
    uint64_t q = __rdtsc(); __imp__sub_8355EDF0(c0, g_base); const uint64_t q0 = __rdtsc() - q;
    c1.fpscr.disableFlushModeUnconditional();
    q = __rdtsc(); const bool ok = ::wc14::match::Way(c1, g_base); const uint64_t q1 = __rdtsc() - q;
    if (std::memcmp(before.data(), M(kAt), 0x8000)) ++s.bad;
    if (!ok) { ++(odd ? s.odd_left : s.left); if (AsD(c1.f1.f64) != AsD(c.f1)) ++s.bad; return; }
    ++s.ran; if (q0 < 100000 && q1 < 100000) s.t0 += q0, s.t1 += q1, ++s.n;
    if (AsD(c0.f1.f64) != AsD(c1.f1.f64) && ++s.bad < 6) std::printf("lanes %u: %a for %a\n", c.n, c1.f1.f64, c0.f1.f64);
  };
  struct Kept { Call c; const uint8_t* p; }; std::vector<Kept> real;
  for (size_t i = 0; i + sizeof(Call) <= calls.size();) { Call c; std::memcpy(&c, &calls[i], sizeof c); real.push_back({c, &calls[i + sizeof c]}); one(c, real.back().p, false); i += sizeof c + 368 * size_t(c.n); }
  std::printf("  the game's own: %llu, left %llu, different %llu; cycles %llu -> %llu\n", (unsigned long long)real.size(), s.left, s.bad, s.t0 / (s.n | 1), s.t1 / (s.n | 1));
  const DWORD t = GetTickCount(); std::vector<uint8_t> v; const Sum r = s;
  const auto put = [](uint8_t* p, float f) { const uint32_t u = __builtin_bswap32(AsU(f)); std::memcpy(p, &u, 4); };
  while (GetTickCount() - t < ms) {
    Call c{}; const float tight = R(2) ? 8 : 60; c.n = R(23); c.f1 = R(3) ? Un() * 12 : 0; c.f2 = R(3) ? Un() * 12 : 6; c.near_ = R(3) ? R(2) : 0x100;
    float a[3] = {(Un() - .5f) * 100, Un(), (Un() - .5f) * 60}; for (int k = 0; k < 3; ++k) c.a[k] = AsU(a[k]), c.b[k] = AsU(R(40) ? a[k] + (Un() - .5f) * 40 : a[k]);
    v.assign(368 * c.n + 1, 0);
    for (uint32_t i = 0; i < c.n; ++i) for (int k = 0; k < 3; ++k) {
      const float at = a[k] + (Un() - .5f) * tight; uint8_t* p = v.data() + 368 * i + 4 * k;
      put(p + 16, at); put(p + 32, at + (Un() - .5f)); put(p + 48, at + (Un() - .5f)); put(p + 352, R(4) ? (Un() - .5f) * 2 : 0);
    }
    one(c, v.data(), false);
  }
  Say(s);
#if defined(TEST_SWITCH)
  g_fail |= r.left || s.ran < 1000 || s.left * 50 > s.ran;
#endif
}
int main(int argc, char** argv) {
  if (!Memory(kAt, kSize) || argc < 6) return 2;
  const std::vector<uint8_t> image(M(kImage), M(kImage) + kImageSize);
  const uint32_t ms = @MS@ / 5;
  Headings(File(argv[1]), ms); std::fflush(stdout);
  Replays(File(argv[2]), ms); std::fflush(stdout);
  Changed(File(argv[3]), ms); std::fflush(stdout);
  Curves(File(argv[4]), ms); std::fflush(stdout);
  Ways(File(argv[5]), ms);
  if (std::memcmp(image.data(), M(kImage), kImageSize)) std::puts("the image was written"), g_fail = 1;
  std::puts(g_fail ? "FAILED" : "OK");
  return g_fail;
}
'''

w4 = lambda b, o: struct.unpack_from('>I', b, o)[0]
F1 = 0x158  # where the register block keeps f1; f2 comes after


def records(name):
    path = gp.ROOT + '/out/capt4/%s.bin' % name
    if not os.path.exists(path):
        return
    b, o = open(path, 'rb').read(), 0
    while o + 16 + 0x300 <= len(b) and b[o:o + 4] == b'REC1':
        n = struct.unpack_from('<I', b, o + 12)[0]
        regs, o, blocks = b[o + 16:o + 16 + 0x300], o + 16 + 0x300, []
        for _ in range(n):
            a, size = struct.unpack_from('<II', b, o)
            blocks.append((a, b[o + 8:o + 8 + size]))
            o += 8 + size
        yield regs, blocks


def main():
    pairs, wide = b'', 0
    for r, _ in records('atan'):  # f1 and f2: doubles that hold floats
        x = struct.unpack_from('<2d', r, F1)
        if any(v == v and struct.unpack('<f', struct.pack('<f', v))[0] != v for v in x):
            wide += 1
            continue
        pairs += struct.pack('<2f', *x)
    print('directions that are not floats:', wide)
    replays = b''.join(struct.pack('<I', len(b[1][1])) + b[1][1] for _, b in records('pack'))
    deltas = b''.join(struct.pack('<I', len(b[0][1])) + b[0][1] + b[1][1] for _, b in list(records('delta'))[:60] if len(b) == 2)
    fades = b''
    for _, b in list(records('blend'))[:400]:
        n, p = struct.unpack_from('>H', b[4][1], 48)[0], b[5][1]
        fades += struct.pack('<4I', n, w4(p, 4), w4(p, 12), w4(p, 8)) + b[9][1][:4 * n]
    lanes = b''
    for r, b in records('lane'):  # f1 and f2, r8, the two places, the players
        n = len(b) - 3
        f = struct.unpack_from('<2d', r, F1)
        lanes += struct.pack('<I2fI', n, *f, struct.unpack_from('<I', r, 8 * 8)[0]) + b''.join(struct.pack('<4I', *struct.unpack('>4I', x[1][:16])) for x in b[:2]) + b''.join(x[1][:368] for x in b[3:])
    print(lanes.count(b'') and sum(1 for _ in records('lane')), 'ways,', len(pairs) // 8, 'directions,', len(replays) >> 10, 'KB of replays,', len(deltas) >> 10, 'KB of states,', len(fades) >> 10, 'KB of numbers')
    files = {'heading.bin': pairs, 'replay.bin': replays, 'changes.bin': deltas, 'fades.bin': fades, 'lanes.bin': lanes}
    return gp.both(MAIN, ['825AFB18', '8240E788', '825A0CE0', '83808690', '8355EDF0'], SEED, files)


sys.exit(main())
