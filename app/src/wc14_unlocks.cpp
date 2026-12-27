// wc14-nx (2026-12-27, the user: "que cada quien desbloquee solo lo que quiera"): what the game keeps locked, one setting for each kind; the
// menu has them on their own tab (game_menu.cpp). docs/wc14-notes.md, "What is locked in the game and by what".
//
// The EA SPORTS Football Club catalogue asked EA's servers what the player had bought there. Without them the answer is no for ever, for
// things that are on the disc. The last phases of the World Cup in the quick match open by playing them.
//
// Nothing is written in the save: the game asks, and here the answer is yes while the setting is on. Off, everything is as it was.
#include "wc14_unlocks.h"

#include <rex/cvar.h>
#include <rex/hook.h>
#include <rex/logging.h>
#include <rex/ppc/context.h>

#include <atomic>
#include <cstdint>

#include "renut_pch.h"

#define WC14_UNLOCK(name, text) REXCVAR_DEFINE_BOOL(name, false, "wc14-nx/Unlocks", text)
WC14_UNLOCK(wc14_unlock_phases, "The quick match can be played as any phase of the World Cup, the final too, without having played them");
WC14_UNLOCK(wc14_unlock_classic_kits, "The 24 classic kits of the catalogue");
WC14_UNLOCK(wc14_unlock_teams, "The three World Teams of Kick Off: Adidas All-Star, Adidas Next Gen and Classic XI");
WC14_UNLOCK(wc14_unlock_balls, "The balls of past World Cups of the catalogue");
WC14_UNLOCK(wc14_unlock_campaigns, "Story of Qualifying: the campaigns of England, France, Italy, Germany, Spain and the United States");
WC14_UNLOCK(wc14_unlock_celebrations, "The goal celebrations of the catalogue");
REXCVAR_DEFINE_BOOL(wc14_unlock_log, false, "wc14-nx/Debug", "Writes to the log each thing the game asks whether it is unlocked, once");

const Wc14UnlockRow kWc14UnlockRows[] = {
    {"wc14_unlock_phases",
     {"Knockout phases in Kick Off", "Fases finales en partido rápido"},
     {"Kick Off can be played as any phase of the World Cup, the final too. Without this they open by playing the tournament.",
      "En partido rápido puedes elegir cualquier fase del Mundial, también la final. Sin esto se abren jugando el torneo."}},
    {"wc14_unlock_classic_kits",
     {"Classic kits", "Uniformes clásicos"},
     {"24 kits of other times, from 1915 to 2010: Brazil 1970, Argentina 1978, Holland 1974... They were bought in EA's catalogue, which is closed.",
      "24 uniformes de otras épocas, de 1915 a 2010: Brasil 1970, Argentina 1978, Holanda 1974... Se compraban en el catálogo de EA, que ya cerró."}},
    {"wc14_unlock_teams",
     {"World Teams", "Equipos especiales"},
     {"Kick Off's three teams of stars: Adidas All-Star, Adidas Next Gen and Classic XI. They were bought in EA's catalogue.",
      "Los tres equipos de estrellas de partido rápido: Adidas All-Star, Adidas Next Gen y Classic XI. Se compraban en el catálogo de EA."}},
    {"wc14_unlock_balls",
     {"Classic balls", "Balones clásicos"},
     {"The balls of 7 past World Cups, from 1974 to 2006. Chosen in Game Settings, Match, Ball.",
      "Los balones de 7 Mundiales, de 1974 a 2006. Se eligen en Ajustes del juego, Partido, Balón."}},
    {"wc14_unlock_campaigns",
     {"Qualifying campaigns", "Campañas de clasificación"},
     {"Story of Qualifying: the campaigns of England, France, Italy, Germany, Spain and the USA. Each one's matches still open in order.",
      "Historia de la clasificación: las campañas de Inglaterra, Francia, Italia, Alemania, España y EE. UU. Los partidos de cada una se "
      "siguen abriendo en orden."}},
    {"wc14_unlock_celebrations",
     {"Goal celebrations", "Celebraciones de gol"},
     {"The goal celebrations that were in the catalogue.", "Las celebraciones de gol que estaban en el catálogo."}},
};
const int kWc14UnlockRowCount = int(sizeof(kWc14UnlockRows) / sizeof(kWc14UnlockRows[0]));

REX_EXTERN(__imp__sub_826338E0);
REX_EXTERN(__imp__sub_82E7BFA8);
REX_EXTERN(__imp__sub_8307F1D0);
REX_EXTERN(__imp__sub_827AFA28);

namespace {
// Whether the setting of that catalogue number is on. The numbers are `powid` in the disc's tables teamkits and teamballs, and
// `catalogId` in data/challenges/*/region_info.json. The catalogue's other things (coins, slots of the online modes) stay as they are;
// its 23 boots (632-645, 668, 669) are marked `isembargoed` too, and the list of boots leaves those out before asking.
bool Opened(int32_t n) {
  if (n >= 600 && n <= 605) return REXCVAR_GET(wc14_unlock_campaigns);
  if (n == 611 || n == 612 || n == 621) return REXCVAR_GET(wc14_unlock_teams);
  if (n >= 613 && n <= 620) return REXCVAR_GET(wc14_unlock_balls);
  if ((n >= 646 && n <= 667) || (n >= 670 && n <= 672)) return REXCVAR_GET(wc14_unlock_classic_kits);
  return false;
}

// wc14_unlock_log: a question of each kind and number, the first time and when its answer changes.
void Note(const char* what, int32_t kind, int32_t n, bool game, bool now) {
  if (!REXCVAR_GET(wc14_unlock_log)) return;
  static std::atomic<uint32_t> seen[1024];
  const uint32_t key = (uint32_t(kind & 0xFFF) << 20 | uint32_t(n & 0xFFFF) << 4 | uint32_t(game) << 1 | uint32_t(now)) + 4;
  for (uint32_t i = 0, at = (key * 2654435761u) >> 22; i < 1024; ++i, at = (at + 1) % 1024) {
    uint32_t was = 0;
    if (seen[at].compare_exchange_strong(was, key, std::memory_order_relaxed)) break;
    if (was == key) return;
  }
  REXLOG_INFO("[wc14] unlock: {} {}/{}: the game says {}, answered {}", what, kind, n, game ? "open" : "locked", now ? "open" : "locked");
}
}  // namespace

// (service, key {number, -, kind}): the catalogue's one question. Kind 1: a catalogue number, for the kits and balls.
// Kind 2 (type, number): the created player's things, against the profile; only told. Asked through the service's own table alone, so no
// call of the generated code goes around this hook (tools/direct_calls.py; the two functions below it are called directly).
REX_HOOK_RAW(sub_826338E0) {
  const int32_t n = int32_t(ctx.r4.u64 >> 32), second = ctx.r4.s32, kind = int32_t(ctx.r5.u64 >> 32);
  __imp__sub_826338E0(ctx, base);
  const bool game = (ctx.r3.u32 & 0xFF) != 0;
  if (kind == 1) {
    if (!game && Opened(n)) ctx.r3.u64 = 1;
    Note("catalogue", 0, n, game, (ctx.r3.u32 & 0xFF) != 0);
  } else {
    Note("profile", n, second, game, game);
  }
}

// (Story of Qualifying's store) -> its list of regions {begin, end}, 60 bytes each: +52 the catalogue number (-1: none), +56 locked. The game
// asks for the lock again at each call, straight to the online service, not through the question above.
REX_HOOK_RAW(sub_82E7BFA8) {
  __imp__sub_82E7BFA8(ctx, base);
  const uint32_t list = ctx.r3.u32, end = REX_LOAD_U32(list + 4);
  for (uint32_t at = REX_LOAD_U32(list + 0); at + 60 <= end; at += 60) {
    const int32_t n = int32_t(REX_LOAD_U32(at + 52));
    if (n == -1) continue;
    const bool locked = REX_LOAD_U8(at + 56) != 0, open = Opened(n);
    if (locked && open) REX_STORE_U8(at + 56, 0);
    Note("campaign", 0, n, !locked, !locked || open);
  }
}

// (?, celebration): the game's own setting UNLOCK_ALL_UCC does the same.
REX_HOOK_RAW(sub_8307F1D0) {
  const int32_t n = ctx.r4.s32;
  __imp__sub_8307F1D0(ctx, base);
  const bool game = (ctx.r3.u32 & 0xFF) != 0;
  if (!game && REXCVAR_GET(wc14_unlock_celebrations)) ctx.r3.u64 = 1;
  Note("celebration", 0, n, game, (ctx.r3.u32 & 0xFF) != 0);
}

// (?, list): the menu's list of the seven match types, 1 open; the profile's own marks (+740..746) are copied into it. The list's method
// at +8 sets one: (list, index, value).
REX_HOOK_RAW(sub_827AFA28) {
  const uint32_t list = ctx.r4.u32;
  __imp__sub_827AFA28(ctx, base);
  const bool open = REXCVAR_GET(wc14_unlock_phases);
  if (open) {
    const uint32_t set = REX_LOAD_U32(REX_LOAD_U32(list + 0) + 8);
    for (uint32_t i = 0; i < 7; ++i) {
      ctx.r3.u64 = list, ctx.r4.u64 = i, ctx.r5.u64 = 1;
      REX_CALL_INDIRECT_FUNC(set);
    }
  }
  Note("match types", 0, 7, false, open);
}
