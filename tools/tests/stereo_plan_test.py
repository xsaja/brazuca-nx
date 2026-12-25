#!/usr/bin/env python3
"""wc14-nx (2026-12-25): the sound mixed in stereo (wc14_audio_stereo): app/src/cpu/wc14_stereo_plan.h and Wc14StereoVoice
(app/src/cpu/wc14_audio_calls.cpp, its text as it is) with the game's own classes of module and channel table (TU1's image).

1. Every voice of a match (CHAINS, from the PC's memory; a character is the channels that leave a module): what becomes 2, what must stay.
   The game's list is never written, r1 and the caller's memory come back as they were, a list that is not one is left alone.
2. The balance: 4, 6 and 8 channels of noise into 2 by the game's own mixer (sub_8391F6D8) with the table as StereoOn writes it, against
   the way it was: 6 and 8 channels to the end, the output's six, and the Switch's fold (sdk/include/rex/audio/downmix.h).
Run: py -E tools/tests/stereo_plan_test.py [seed]
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guest_pair as gp

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261225
TYPES = dict(Co10=0x83c61514, Dac0=0x83c617cc, Del0=0x83c61890, GaF0=0x83c61f88, Gai0=0x83c61d9c, HI20=0x83c62180, HS20=0x83c6221c, LF60=0x83c6266c,
             LI20=0x83c626e0, LS20=0x83c6277c, MCG0=0x83c63510, MtP0=0x83c6335c, PI20=0x83c638a4, PPl0=0x83c63694, Pau0=0x83c637e0, Pn21=0x83c636f8,
             RM10=0x83c63dd0, Rch0=0x83c638f0, Rou0=0x83c63ebc, Rsp0=0x83c63964, SaP0=0x83c640a4, Sen0=0x83c64148, Sub0=0x83c642e4, Uma0=0x83c6441c,
             VuM0=0x83c6452c)
CHAINS = [  # (modules, their channels, what they must become)
    ('Sub0 Dac0', '80', '20'), ('Sub0 GaF0 Sen0', '888', '222'), ('Sub0 LF60 Sen0', '666', '222'), ('Sub0 VuM0', '11', '11'),
    ('Sub0 Gai0 LI20 PI20 PI20 HI20 Sen0', '4444444', '2222222'), ('Sub0 HI20 VuM0 Sen0 Sen0', '88888', '22222'),
    ('Sub0 Sen0 VuM0', '666', '222'), ('Sub0 Gai0 VuM0 Sen0 Sen0', '66666', '22222'), ('Sub0 Gai0 Sen0 Sen0 VuM0', '66666', '22222'),
    ('Sub0 LI20 Sen0 Sen0 Sen0', '66666', '22222'), ('Sub0 Gai0 Co10 VuM0 Sen0', '66666', '22222'),
    ('Sub0 VuM0 Sen0 Sen0 Sen0 Sen0', '666666', '222222'), ('Sub0 Gai0 HI20 VuM0 LI20 Sen0 Sen0 Sen0 Sen0', '666666666', '222222222'),
    ('SaP0 Rch0 Rsp0 GaF0 Sen0', '46666', '42222'), ('SaP0 Rch0 Rsp0 GaF0 Sen0', '44444', '42222'),
    ('SaP0 Rch0 Rsp0 Pau0 GaF0 Sen0', '166666', '111111'),
    # as they are: they name channels one by one, make them from one, or are written to by number
    ('Sub0 Co10 MCG0 VuM0 Sen0 Sen0 Sen0', '6666666', '6666666'), ('Sub0 MCG0 VuM0 Sen0 Sen0', '66666', '66666'),
    ('Sub0 Sen0 Sen0 Sen0', '6666', '6666'), ('Sub0 GaF0 Sen0', '666', '666'), ('Sub0 Sen0 Sen0 Sen0 Sen0 Sen0 Sen0 Sen0 Sen0 Sen0 Sen0', '66666666666', '66666666666'),
    ('Sub0 VuM0 Sen0', '888', '888'), ('Sub0 PI20 Gai0 VuM0 Sen0', '66666', '66666'), ('Sub0 Gai0 VuM0 Rou0 Rou0 Rou0 Rou0', '6666666', '6666666'),
    ('Sub0 Gai0 LS20 PI20 PI20 HS20 Co10 VuM0 Sen0 Sen0 Rou0 Rou0', '666666666666', '666666666666'), ('Sub0 HS20 VuM0 Rou0', '1111', '1111'),
    ('Sub0 Gai0 Uma0 Sen0 Sen0', '66666', '66666'), ('Sub0 RM10 MtP0 HI20 LI20 Sen0', '116666', '116666'),
    ('Sub0 Del0 MtP0 HI20 LI20 Sen0', '118888', '118888'), ('Sub0 Pn21 Gai0 VuM0 Sen0 Sen0 Sen0', '6666666', '6666666'),
    ('Sub0 Gai0 Co10 Sen0 Sen0', '22222', '22222'), ('SaP0 Rsp0 Pn21 Sen0', '1166', '1166'), ('SaP0 Rch0 Rsp0 Pau0 GaF0 Sen0', '222222', '222222'),
    ('SaP0 Rch0 Rsp0 Pau0 GaF0 Sen0', '666666', '666666'), ('PPl0 Rch0 Rsp0 Pau0 GaF0 Sen0', '666666', '666666'),
    ('SaP0 Rch0 Rsp0 Pau0 Pn21 Sen0', '211122', '211122'), ('SaP0 Rsp0 Pn21 Sen0', '2266', '2266'),
]
MAIN = r'''
#include <atomic>
#include "cpu/hot/wc14_audio_natives.h"
#include "cpu/wc14_stereo_plan.h"
namespace wc14::audio { uint8_t g_on[kCount]; bool Read(uint32_t) { return false; } TallyOf g_tally[kTallies]; void ReportTally(uint32_t) {}
static bool g_stereo = true; bool StereoOn() { return g_stereo; } static uint32_t g_voices, g_changed; void StereoReport(uint32_t v, uint32_t c) { g_voices = v, g_changed = c; } }
constexpr uint32_t kAt = 0xA1000000u, kSize = 0x40000u, kSp = kAt + 0x3F000u, kList = kAt + 0x1000u;
static uint32_t g_n, g_list, g_r1, g_made; static uint8_t g_got[24 * 12];
extern "C" bool Wc14StereoVoice(PPCContext& ctx, uint8_t* base);
extern "C" REX_FUNC(__imp__sub_8393AC80) {  // as the generated one: asks first; its body here notes what it was given
  if (Wc14StereoVoice(ctx, base)) return;
  ++g_made, g_n = ctx.r4.u32, g_list = ctx.r5.u32, g_r1 = ctx.r1.u32; std::memcpy(g_got, base + g_list, g_n * 12);
  std::memset(base + g_r1 - 192, 0xEE, 192); ctx.r3.u64 = 0x1234;
}
@HOOK@
struct Chain { const char *tags, *was, *want; };
static const Chain kChains[] = {@CHAINS@};
static const struct { const char* tag; uint32_t at; } kTypes[] = {@TYPES@};
int main() {
  if (!Memory(kAt, kSize)) return 1;
  int bad = 0; uint8_t* const m = M(kAt); static PPCContext c; std::vector<uint8_t> before(kSize);
  for (const auto& t : kTypes) if (std::memcmp(M(t.at + 44), t.tag, 4)) ++bad, std::printf("the image has no %s at %08X\n", t.tag, t.at);
  uint32_t made = 0;
  for (uint32_t pass = 0; pass < 2; ++pass) for (const Chain& k : kChains) {
    ::wc14::audio::g_stereo = pass == 0;
    const uint32_t n = uint32_t(std::strlen(k.was));
    for (uint32_t i = 0; i < kSize; i += 4) W(kAt + i, uint32_t(rng()));
    for (uint32_t i = 0; i < n; ++i) for (const auto& t : kTypes) if (!std::memcmp(t.tag, k.tags + 5 * i, 4)) W(kList + 12 * i + 4, t.at), M(kList + 12 * i)[8] = k.was[i] - '0';
    std::memcpy(before.data(), m, kSize); std::memset(&c, 0, sizeof(c)); c.r1.u64 = kSp; c.r3.u64 = kAt; c.r4.u64 = n; c.r5.u64 = kList; g_made = 0;
    __imp__sub_8393AC80(c, g_base);
    const char* want = pass ? k.was : k.want; bool wrong = g_made != 1 || g_n != n || c.r1.u64 != kSp || c.r3.u64 != 0x1234;
    for (uint32_t i = 0; i < n && !wrong; ++i) {
      wrong |= g_got[12 * i + 8] != want[i] - '0'; g_got[12 * i + 8] = M(kList + 12 * i)[8]; wrong |= std::memcmp(g_got + 12 * i, before.data() + (kList - kAt) + 12 * i, 12) != 0;
    }
    wrong |= std::memcmp(m, before.data(), kSp - 4096 - kAt) || std::memcmp(m + (kSp - kAt), before.data() + (kSp - kAt), 4096);  // all but the dead stack
    if (g_r1 != kSp && g_list < g_r1) wrong = true;  // the copy must stand over what the callee uses
    if (wrong) ++bad, std::printf("wrong: %s %s -> %s\n", k.tags, k.was, k.want);
    ++made;
  }
  ::wc14::audio::g_stereo = true;
  for (uint32_t n : {0u, 25u, 0xFFFFFFFFu}) { std::memset(&c, 0, sizeof(c)); c.r1.u64 = kSp; c.r4.u64 = n; c.r5.u64 = kList; if (Wc14StereoVoice(c, g_base)) ++bad, std::printf("took a list of %u\n", n); }
  std::printf("voices made %u, wrong %d\n", made, bad);
  // 2. the balance
  using namespace ::wc14::audio;
  constexpr uint32_t kIn = kAt + 0x8000, kOut2 = kAt + 0x10000, kPi = kAt + 0x100, kPo = kAt + 0x140;
  static float in[8][256]; double worst = 0, loud = 0;
  const auto mix = [&](uint32_t from, uint32_t to, const float (*x)[256], float (*y)[256]) {
    for (uint32_t i = 0; i < from; ++i) { W(kPi + 4 * i, kIn + 1024 * i); for (uint32_t s = 0; s < 256; ++s) F(kIn + 1024 * i + 4 * s, x[i][s]); }
    for (uint32_t i = 0; i < to; ++i) { W(kPo + 4 * i, kOut2 + 1024 * i); std::memset(M(kOut2 + 1024 * i), 0x55, 1024); }
    std::memset(&c, 0, sizeof(c)); c.fpscr.InitHost(); c.r1.u64 = kSp; c.r3.u64 = kPo; c.r4.u64 = kPi; c.r5.u64 = kPi; c.r6.u64 = to; c.r7.u64 = from; c.r8.u64 = 256; c.f1.f64 = 1;
    __imp__sub_8391F6D8(c, g_base);
    for (uint32_t i = 0; i < to; ++i) for (uint32_t s = 0; s < 256; ++s) y[i][s] = G(kOut2 + 1024 * i + 4 * s);
  };
  for (const auto& p : kStereoSurrounds) if (*M(kStereoPairs + p.at) != p.was) ++bad, std::printf("the table is not the known one at %u\n", p.at);
  for (uint32_t it = 0; it < 300; ++it) {
    const uint32_t n = it % 3 == 0 ? 4 : it % 3 == 1 ? 6 : 8; static float six[8][256], two[8][256], back[8][256];
    for (auto& a : in) { const float g = Un(); for (float& v : a) v = (Un() - 0.5f) * g; }
    if (n == 6) std::memcpy(six, in, sizeof(six)); else mix(n, 6, in, six);
    for (const auto& p : kStereoSurrounds) *M(kStereoPairs + p.at) = p.was | 0x40;
    mix(n, 2, in, two); mix(2, 6, two, back);  // the output module makes its six again
    for (const auto& p : kStereoSurrounds) *M(kStereoPairs + p.at) = p.was;
    for (uint32_t s = 0; s < 256; ++s) for (uint32_t side = 0; side < 2; ++side) {
      const float k = 0.70710678f, was = six[side * 2][s] + k * six[1][s] + k * six[3 + side][s], now = back[side * 2][s] + k * back[1][s] + k * back[3 + side][s];
      worst = std::max(worst, double(std::fabs(was - now))), loud = std::max(loud, double(std::fabs(was)));
    }
  }
  // a sound of one channel, and the same alone in the centre of six: the same everywhere
  for (uint32_t to : {1u, 2u, 4u, 6u, 8u}) for (uint32_t pass = 0; pass < 2; ++pass) {
    static float one[8][256], a[8][256], b[8][256];
    for (const auto& p : kStereoSurrounds) *M(kStereoPairs + p.at) = p.was | (pass ? 0x40 : 0);
    for (float& v : one[0]) v = Un() - 0.5f;
    mix(1, to, one, a); std::memcpy(one[1], one[0], 1024); std::memset(one[0], 0, 1024); mix(6, to, one, b); std::memset(one, 0, sizeof(one));
    for (uint32_t i = 0; i < to; ++i) for (uint32_t s = 0; s < 256; ++s) if (a[i][s] != b[i][s]) { ++bad, std::printf("one channel into %u differs\n", to); i = to; break; }
  }
  std::printf("the balance: 300 blocks, largest sample %.3f, largest difference %.6f\n", loud, worst);
  if (!(worst < 3e-4) || !(loud > 0.5)) ++bad;
  std::puts(bad ? "FAILED" : "OK");
  return bad != 0;
}
'''

if __name__ == '__main__':
    src = open(gp.ROOT + '/app/src/cpu/wc14_audio_calls.cpp', encoding='utf-8').read().replace('\r\n', '\n')
    hook = src[src.index('extern "C" bool Wc14StereoVoice'):]
    main = MAIN.replace('@HOOK@', hook).replace('@CHAINS@', ', '.join('{"%s", "%s", "%s"}' % c for c in CHAINS))
    main = main.replace('@TYPES@', ', '.join('{"%s", 0x%08Xu}' % t for t in TYPES.items()))
    have, lost = gp.originals(['8391F6D8'])
    rc, text = gp.run(main, have, lost, SEED, [])
    print(text)
    sys.exit(rc)
