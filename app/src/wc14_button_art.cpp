// wc14-nx (2026-12-27): the button pictures of a Switch controller. The game's prompts (platform/proxy/art/*.big), the pads of the
// side selection and the pictures of the pad are an Xbox 360's. Its loader of textures from memory (sub_836DB1E0: object, data, size)
// gets each as an XPR2 file; the ones that tools/wc14_button_art.py drew over are known by a hash of their texels, and the blocks that
// change are written into that file before the game makes the texture out of it. Nothing on disk is touched, and a game file with other
// pictures (another disc, a mod) is left alone. A B X Y say the button that is pressed (2026-12-27): their own letter when the buttons go
// by letter (input_xbox_layout = false), the letter the Switch has at that place when they go by position (kByPosition: A <-> B, X <-> Y).

#include "wc14_controllers.h"

#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/platform.h>
#include <rex/ppc/context.h>

#include <atomic>
#include <cstdint>
#include <cstring>

REXCVAR_DEFINE_BOOL(wc14_switch_buttons, true, "Input",
                    "The game's button pictures with the names and the pad of a Switch (L R ZL ZR + -). false: the Xbox 360's, as on "
                    "the disc. Takes effect as each picture is loaded");
#if REX_PLATFORM_WIN32
// The Switch's input driver has the option (switch_input_driver.cpp); here it only changes the pictures, to look at them on the PC.
REXCVAR_DEFINE_BOOL(input_xbox_layout, false, "Input", "The button pictures by position (PC: the pictures only)");
#endif

namespace {
struct Block {
  uint32_t at;
  uint64_t alpha, colour;
};
struct Picture {
  uint64_t hash;
  uint32_t bytes;
  const Block* blocks;
  uint32_t count;
};
#if __has_include("wc14_button_art.inc")  // made from the user's own copy of the game (tools/wc14_button_art.py --write), not in git
#include "wc14_button_art.inc"
#else
constexpr Block kNoBlock[1] = {};
constexpr Picture kPictures[] = {{0, 0, kNoBlock, 0}};  // none: the pictures of the disc
constexpr Picture kByPosition[] = {{0, 0, kNoBlock, 0}};
constexpr uint64_t kSidesPad = 0;
#endif

#if REX_PLATFORM_WIN32  // as REX_PHYS_HOST_OFFSET in the generated code's header
constexpr bool kPhysicalPage = true;
#else
constexpr bool kPhysicalPage = false;
#endif

uint64_t Load(const uint8_t* p) {
  uint64_t v;
  std::memcpy(&v, p, 8);
  return __builtin_bswap64(v);
}
void Store(uint8_t* p, uint64_t v) {
  v = __builtin_bswap64(v);
  std::memcpy(p, &v, 8);
}
uint32_t Load32(const uint8_t* p) { return uint32_t(Load(p) >> 32); }

void Redraw(uint8_t* file, uint32_t size) {
  if (size < 64 || std::memcmp(file, "XPR2", 4) != 0) return;
  const uint32_t head = Load32(file + 4), bytes = Load32(file + 8);
  if (head > size || bytes > size || uint64_t(12) + head + bytes > size) return;
  bool known = false;
  for (const Picture& p : kPictures) known |= p.bytes == bytes;
  if (!known) return;
  uint8_t* texels = file + 12 + head;
  uint64_t h = 0xCBF29CE484222325ULL;
  for (uint32_t i = 0; i < bytes; i += 8) {
    h = (h ^ Load(texels + i)) * 0x100000001B3ULL;
    h ^= h >> 29;
  }
  // Looked up by name: the option belongs to the Switch's input driver.
  const Picture* place = nullptr;
  for (const Picture& p : kByPosition) {
    if (p.hash == h && p.bytes == bytes && rex::cvar::GetFlagByName("input_xbox_layout") == "true") place = &p;
  }
  for (const Picture& own : kPictures) {
    if (own.hash != h || own.bytes != bytes) continue;
    const Picture& p = place ? *place : own;
    if (h == kSidesPad) Wc14SidesLoaded();
    if (!REXCVAR_GET(wc14_switch_buttons)) return;
    for (uint32_t i = 0; i < p.count; ++i) {
      Store(texels + p.blocks[i].at * 16, p.blocks[i].alpha);
      Store(texels + p.blocks[i].at * 16 + 8, p.blocks[i].colour);
    }
    static std::atomic<uint32_t> n{0};
    const uint32_t k = n.fetch_add(1, std::memory_order_relaxed) + 1;
    if (k <= 60) REXLOG_INFO("[wc14] button picture {:016X} drawn as a Switch's ({} blocks{}), number {}", h, p.count,
                              place ? ", by position" : "", k);
    return;
  }
}
}  // namespace

REX_EXTERN(__imp__sub_836DB1E0);
REX_HOOK_RAW(sub_836DB1E0) {
  if (ctx.r4.u32 && ctx.r5.u32) Redraw(base + ctx.r4.u32 + (kPhysicalPage && ctx.r4.u32 >= 0xE0000000u ? 0x1000u : 0u), ctx.r5.u32);
  __imp__sub_836DB1E0(ctx, base);
}
