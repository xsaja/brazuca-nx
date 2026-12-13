# The PC recompile's fixes, read against wc14-nx (2026-12-08)

Source: github.com/HossEz/fifa-world-cup-2014-recompiled (152 commits, 0.1.0 of 2026-10-17 to 0.3.2 of 2026-11-25),
its `pc/fixes/*.cpp` and `patches/rexglue-sdk/0001-0046`. Read for what the game needs, not copied. Every function
address it hooks exists at the same address in our default.xex (checked in app/generated).

## Graphics: what the CPU reads from the GPU (pc/fixes/gpu_memcpy.cpp)

The game renders on the GPU, resolves to memory and then *copies the result on the CPU* in three places. On the console
the GPU wrote guest memory; on an emulator or a host renderer the newest data stays on the GPU. Their fix: track which
physical pages a resolve made "GPU-newer" (patch 0001, gpu-resident resolve data) and, at these three functions, get the
data into guest memory first.

| Function | What it is | Their handling | Our symptom |
|---|---|---|---|
| `sub_82431150` | the CRT memcpy (5,300 call sites). FIFA copies "kit composites, shadow/stadium maps and mip chains" out of resolve destinations into the buffers the GPU later samples | if the source is GPU-newer and the destination is physical memory: the copy is done in GPU memory (ordered before the next GPU commands); otherwise the original | Switch: the stadium's DXT5 maps all zero, the pitch and stands black. PC and Switch: objects black from afar and coloured up close (the small mips are such copies) |
| `sub_8242FE00` | XGUntileSurface: untiles a resolved surface on the CPU in 16-byte memcpys (the kits, 32-row strips) | read the whole GPU-newer run back once at the first strip | the kits: ours by wc14_resolve_readback_sizes plus the game-thread wait (a74c63c0) |
| `sub_82FDD188` | samples one pixel of a GPU-rendered tiled RGBA8 surface (the crowd colours), to RGB565 | read the run of GPU-newer pages back at the first call | PC (Renut): the stands empty, "black fans without this" |

Related SDK patches: 0001 (the page tracking: kAdaptive readback, IsGpuMemoryNewer, CopyGpuMemory, ReadbackGpuMemory),
0009/0016/0040 (a scaled resolve also written, downscaled and averaged, to guest memory before such reads), 0033
(early readbacks: a kit read back right after it is built, not after all queued work).

### For Renut
Renut keeps resolves host-side (the hand-over, the resolve textures), so it needs the same three pieces:
1. A GPU-newer page map: a bit per 4 KB physical page, set by a resolve whose destination is not read back, cleared
   when it is read back or the CPU writes the page (the store cards already see CPU writes).
2. A readback on demand of the resolve(s) covering a range (render thread: the host texture to guest memory, tiled,
   with the endian swap and R/B swap): LargeReadback generalised from 8_8_8_8 of two sizes to every resolve format
   the game uses here (8_8_8_8, 8, the 2048x2048 format 15 one), the game thread waiting as in a74c63c0.
3. Hooks at the three functions: the memcpy one with a cheap test first (any GPU-newer bit in the source's pages),
   the other two reading back the run at their first call. Then wc14_resolve_readback_sizes can go (every resolve is
   read back only when the CPU actually reads it).

### Done (2026-12-08, wc14_cpu_reads_resolves, not yet built)
- **The page map:** D3DDevice_Resolve_hook notes every level-0 resolve's destination pages (its extent from the
  header: pitch and rows padded to 32 when tiled), except the kit/crowd sizes wc14_resolve_readback_sizes already reads
  back eagerly. A note is replaced by a later resolve over the same memory; the render thread takes the store cards when
  it runs the resolve, so a later CPU write drops the note (the CPU's data is newer).
- **The readback on demand:** render/draw.cpp's ReadBackResolvesForCpu, through the LargeReadback machinery (now also
  k_8, the red byte), the game thread waiting; any other format (k_4_4_4_4 2048x2048, ...) or a scaled destination is
  logged ("[wc14] CPU read ... not read back") and left.
- **The three calls:** tools/wc14_entry_hooks.py (run last by post_codegen.py) puts `wc14_before_gpu_read` right after
  the prologue of sub_82431150 (only for a source at or above 0x7F000000), sub_8242FE00 and sub_82FDD188: three
  generated files rebuild instead of 415. Not covered: memcpys of a constant size up to 64 bytes that
  tools/inline_memcalls.py turned into inline host copies.
- Logs to read: "[wc14] CPU read (...)", "[wc14] CPU read wait N ... ms".

## Graphics: other fixes
- **Async shader compilation (0.1.1, 92c97d8):** a draw skipped while its pipeline compiled left a texture the game
  renders once (the ground outside the stadium) black for the whole run. Renut on deko3d gives a draw the generic
  variant meanwhile (drawn, not skipped): to check that nothing renders once and is never drawn.
- **0039 shadow slope bias:** depth-only draws without a bias of their own (the player shadow map) get a slope bias of
  2 px: no streaks of self-shadow across faces and shirts.
- **0014 MSAA clears** drawn single-sample; **0029-0031/0036** direct resolves from the render target (performance;
  0036: an 8888 target read through a view of its own format, which Intel's driver required).

## CPU and system
- **boot_race_fixes.cpp:** `sub_836CE548` deletes an object through the allocator at 0x83D568F4 before a loading thread
  has set it up (null vtable call just before PRESS START; our crash in run xy1, lr 836CE5AC, is this one).
  `sub_8235BD88` allocates from heap 0 before the thread `sub_82359B58` made the heap table (null call ~45 s into boot
  on slow machines): it now waits for that thread. Possibly our run-4 crash (null call ~18 s in).
- **lua_errors.cpp:** setjmp/longjmp on the host (ours: done in codegen, renut_config.toml).
- **0012 vpkd3d128 with vD == vB** (mouths stuck, eyes not blinking): ours has it (vPackSrc, 34 uses).
- **ring_wait_sleep.cpp:** `sub_82451D98`, the GPU ring wait's spin: a short sleep (heat, a spare core).
- **memory_pools.cpp:** a larger XPhys4KPP pool (stadium mods). **catalogue_unlocks.cpp:** `sub_823D2A08` reads
  ENABLE_ALL_UNLOCKABLES / UNLOCK_ALL_UCC as 1 (the store's servers are gone).
- **present_interval.cpp / frame_rate.cpp:** cutscenes and menus held at 30/40 fps lifted to 60.

## Second pass (2026-12-08): the rest of pc/, the codegen config, the issues

- **Function entries (pc/config/default.toml, default_pointers.toml):** 9 starts reached only by a thunk's tail jump,
  the shared switch tail 0x83158E68 (end 0x83158ED4) and 327 entries reached only through pointers. Ours has all but
  11: 0x8243DA64, 0x8246DED0, 0x8246F6A4, 0x8246F81C, 0x8394FAA0, 0x83969888, 0x8396C320, 0x839E98D0, 0x839E9C3C,
  0x839E9D7C, 0x839EA45C. All are named only by the table at 0x822B1580-0x822B1960: SEH scope records ({count,
  begin, end, handler, filter}), so these are __except filters and handlers, run only when an exception is raised. Low
  priority; adding them to the codegen config costs a post_codegen.
- **The frame limiter, sub_82366AB0(limiter, fps):** spins on the time base until the frame's deadline (targets 200 in
  play and menus, 40 in cutscenes). Their hook sleeps until 0.5 ms before the deadline, and frame_rate_floor raises 40
  to 60. Not hooked in ours: on the Switch the spin takes a core from the other game threads during cutscenes.
- **The present interval, sub_82453028:** the game asks for interval 2 (30 fps) in cutscenes and many menus; their
  present_interval_cap = 1 lifts it, present_late_tolerance = 100 flips a late frame at once. To check whether Renut's
  Swap still goes through it.
- **The ring wait sub_82451D98:** their sleep; ours is Renut's CBlocker_Check hook already.
- **The ball in the final (9826b11):** ball 92 (Final Rio) needs the catalogue's servers, so it is invisible; they give
  it ball 91's files (data/sceneassets/ball/ball_91*.rx3), making the game read loose files first
  (`sub_8241B750`, "does this file exist", answers yes for loose_files_first).
- **Catalogue unlocks (`sub_823D2A08`):** POW/ENABLE_ALL_UNLOCKABLES and UNLOCK_ALL_UCC read as 1.
- **The first pad is player one (SDK 0041, issue #13):** Start pressed first on a second pad gave the sign-in popup and
  no saves; the first pad to press a button becomes user 0. On the Switch: two Joy-Cons held apart are two pads.
- **The invalid-call fatal with its callers (SDK 0005):** the back chain's saved LRs in the message. A help for our
  run-4 crash (null call, lr 838D2B40).
- **Game text and buttons (game_text.cpp, button_icons):** the console's name and the button glyphs rewritten in the
  language files and UI archives (PlayStation icons on PC). On the Switch the same route could give Nintendo labels.
- **Open issues there:** #33 "Jerseys are pink in the replay" (0.3.2): a red/blue swap in the replays' kits, as our
  purple kits were; to watch for in our replays. #15 low shadow resolution.
- **Not for us:** 0035 (single-precision FMA inline: an x86 SSE4.2 matter; on AArch64 fma is one instruction), the
  D3D12 heaps, swap-chain and Intel patches, the launcher.
