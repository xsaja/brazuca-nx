// wc14-nx (2026-12-27, asked for by players of 1.0.0): the match's "Classic" buttons where a Switch player expects them.
//
// The port reads the face buttons by letter, so the menus go as on any Switch game (A accepts, B goes back), but the 360's Classic then had
// pass on the right (A), shoot below (B), cross on top (X) and through ball on the left (Y). Here Classic is A shoot, B pass, X through
// ball, Y cross, and in defence likewise: every action keeps the PLACE it has on a 360 pad. Only that layout, only in the match.
//
// The game keeps a layout as 21 words, one for each action (0 ground pass, 1 lob, 2 shoot, 3 through ball, 4 first press, 5 stand tackle,
// 6 slide tackle, 7 keeper's rush...), each the number of a button (0 Y, 1 X, 2 B, 3 A...). A profile holds seven from +9200; number 0 is
// Classic, made by sub_82363708. sub_83068C10(profile, number, who) hands them out: to the match, to the screens and to the pictures of the
// prompts, which are asked for by action (sub_82D55640) and so follow by themselves. The change is made in the profile's own copy as it is
// handed out: comparing with both tables, it can be done any number of times, and a Classic read from an older save is changed as well.
// A saved profile always holds the game's own table (sub_83072F78 writes it), so it serves every version.
//
// Not with input_xbox_layout = true: there all the buttons already go by place.

#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/platform.h>
#include <rex/ppc/context.h>

#include <atomic>
#include <cstdint>
#include <cstring>

REXCVAR_DEFINE_BOOL(wc14_classic_switch, true, "Input",
                    "The match's Classic buttons at the places of the 360's pad: A shoots, B passes, X is the through ball, Y the cross; "
                    "the menus keep A to accept and B to go back. false: the 360's letters (A passes, B shoots). Nothing with "
                    "input_xbox_layout = true");
REXCVAR_DECLARE(bool, input_xbox_layout);

namespace {
constexpr uint32_t kActions = 21, kFaceActions = 8, kLayouts = 9200;
constexpr uint32_t kGame[kFaceActions] = {3, 1, 2, 0, 3, 2, 1, 0};  // pass A, lob X, shoot B, through Y; press A, tackle B, slide X, rush Y
constexpr uint32_t kRest[kActions - kFaceActions] = {4, 5, 5, 6, 7, 10, 12, 11, 13, 15, 16, 14, 9};  // the same in both

#if REX_PLATFORM_WIN32  // as REX_PHYS_HOST_OFFSET in the generated code's header
constexpr bool kPhysicalPage = true;
#else
constexpr bool kPhysicalPage = false;
#endif

uint8_t* Host(uint8_t* base, uint32_t at) { return base + at + (kPhysicalPage && at >= 0xE0000000u ? 0x1000u : 0u); }
uint32_t Load(const uint8_t* p) {
  uint32_t v;
  std::memcpy(&v, p, 4);
  return __builtin_bswap32(v);
}
void Store(uint8_t* p, uint32_t v) {
  v = __builtin_bswap32(v);
  std::memcpy(p, &v, 4);
}

// Classic at `p`: the Switch's (A <-> B, X <-> Y: the number's last bit) or the game's. Anything else there is left alone.
void Classic(uint8_t* p, bool to_switch) {
  const uint32_t now = Load(p) ^ kGame[0];
  if (now > 1 || now == uint32_t(to_switch)) return;
  for (uint32_t i = 0; i < kFaceActions; ++i) {
    if (Load(p + 4 * i) != (kGame[i] ^ now)) return;
  }
  for (uint32_t i = kFaceActions; i < kActions; ++i) {
    if (Load(p + 4 * i) != kRest[i - kFaceActions]) return;
  }
  for (uint32_t i = 0; i < kFaceActions; ++i) Store(p + 4 * i, kGame[i] ^ uint32_t(to_switch));
  static std::atomic<uint32_t> n{0};
  if (n.fetch_add(1, std::memory_order_relaxed) < 8) REXLOG_INFO("[wc14] Classic buttons: the {}", to_switch ? "Switch's" : "game's");
}
bool Wanted() { return REXCVAR_GET(wc14_classic_switch) && !REXCVAR_GET(input_xbox_layout); }
}  // namespace

// The layout number r4 of the profile r3.
REX_EXTERN(__imp__sub_83068C10);
REX_HOOK_RAW(sub_83068C10) {
  const uint32_t classic = ctx.r3.u32 + kLayouts;
  __imp__sub_83068C10(ctx, base);
  if (ctx.r3.u32 == classic) Classic(Host(base, classic), Wanted());
}

// The profile r3 written into a save.
REX_EXTERN(__imp__sub_83072F78);
REX_HOOK_RAW(sub_83072F78) {
  uint8_t* p = Host(base, ctx.r3.u32 + kLayouts);
  Classic(p, false);
  __imp__sub_83072F78(ctx, base);
  Classic(p, Wanted());
}
