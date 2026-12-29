# wc14-nx: notes

The Xbox 360 game *2014 FIFA World Cup Brazil* on the Switch (and the PC as the intermediary step), started from
[renut_nx_ultimate_base](https://github.com/ChanseyIsTheBest/renut_nx_ultimate_base) following its
`docs/porting-a-360-game-prompt.md`. Every game-specific finding and fix goes here.

## Decisions

| What | Decision | Why |
|---|---|---|
| Short name | `wc14` (`wc14-nx`, `sdmc:/switch/wc14-nx`, `wc14.toml`, `docs/wc14-notes.md`) | the user's choice: no trademarked name in the port's names |
| Repo | `S:\Proyectos\wc14-nx`, a new git repo from a copy of the base's tracked files (base `4c76f1c0`, cloned 2026-12-05; no history) | the porting prompt; the game folder has spaces in its path |
| Git | local only, no remote; commits with the user's GitHub noreply address | the user: everything local until they say otherwise |
| Game files | `S:\Proyectos\2014 FIFA World Cup Brazil\game`, extracted from the user's disc image; `app/assets` is a junction to it | never committed (`.gitignore`); no second copy |
| Internal project name | `renut`, as banjo-nx, katamari-nx and pacman-nx | the base's CMake, post-codegen passes and renderer glue name `renut_*` |
| NRO name, author, version | "2014 FIFA World Cup Brazil" (2026-12-27; before: `wc14-nx`), xsaja, 0.0.1 | the short name; the base's credits stay in README and THIRD_PARTY_NOTICES |
| Renut's D3D hooks | built unregistered (`KATAMARI_RENUT_HOOKS` OFF) | they are bound to Katamari's addresses; the first boots use the SDK's emulated GPU |
| Register-diet codegen keys | off (`non_volatile_as_local`, `non_argument_as_local`, `elide_lr_stores`) | each needs an audit on this game's code first |
| MSAA | `msaa_level = 1` | the base's default; the game's own sample count is decided after a comparison |

## The game (2026-12-05)

- Disc image: XGD3, game partition at `0x2080000`; 222 files, 5.6 GB (`data1.big` ... `data7.big`, `eng_us_2.big`,
  `ita_it.big`, `ger_de.big`, `data/ui/...`, VP6 movies in `data/movies`, `$SystemUpdate/`).
- `default.xex`: XEX2, title **454109D4**, media `5D31A745`, version `0x0000000D`, 30.7 MB.
- XDK: every static library **2.0.21250** (D3D9, D3DX9, XGRAPHC, XAPILIB 2.0.21250.6, XAUDIO2, XAPOBA, XMCORE, XONLINE,
  XHTTP, XAUTH, XPARTY, XHV2, XCAM, XNET, XMP, XSOCPST, XBOXKRNL), LINK / C1 / C2 11886. The base's notes reach 2.0.20871
  (asura-nx, S4ep2-XBLA-nx); docs/xdk-notes.md's later-XDK items (the unused second argument of the lock calls,
  SetGammaRamp / SetPWLGamma with Flags, D3DVertexShader_Bind's five arguments, XGRegisterPixelShader, the device
  layout's offsets) are to be checked on this image. No signature table exists for 21250 yet
  (tools/xdk_sigmatch.py: add one once the hooks run).
- Other code modules: `dlc/dlc_FootballCompEng/dlc/FootballCompEng/FootballCompEngzf.xex.dll` (1.3 MB) and
  `dlc/dlc_powdll/dlc/powdll/powdllzf.xex.dll` (1.4 MB), loaded by the game at run time: they need their own code
  generation (dmc_devil-nx's other modules, `RENUT_MODULE_TARGETS` in app/CMakeLists.txt).
- Movies: VP6 (`data/movies/*.vp6`), not WMV: katamari-nx's WMV hooks do not apply.

## What was taken out of the base (2026-12-05)

Katamari's game layer, as the porting prompt's step 1 lists it:

- Sources at Katamari's addresses: `app/src/cpu/katamari_stage_diag.cpp`, `app/src/cpu/katamari_wmv_ffmpeg.cpp` (and the
  stage diagnostic's start in `renut_app.h`).
- Sources no CMake file builds that name other games' addresses ("Stale mentions" in docs/optimising-functions.md):
  `renut_engine/cvar_menu.cpp`, `env_map_pool.cpp`, `townsfolk.cpp`, `thread_slots.cpp`, `frontend_debug_menu.cpp`,
  `native/banjo_d3d_hooks.cpp`, `native/banjo_shader_harvest.cpp`, `cpu/banjo_xaudio_native.cpp`,
  `cpu/banjo_pool_lock.cpp`.
- Lists: `app/src/cpu/hot/hand.txt`, `localized.txt`, `localized_bulk.txt`, `app/indirect_promotions.txt`,
  `app/config/renut_funcs.toml`, `app/overrides.toml` (function boundaries and switch tables), the register-diet keep
  lists and setjmp / longjmp in `app/renut_config.toml`: all emptied.
- `pgo/` and `pgo-inplace/`: Katamari's profile removed (a README each).
- Tomls: `app/katamari_switch*.toml` -> `app/wc14_switch*.toml` without the keys of other games' functions
  (`banjo_cpu_native_sub_*`, `katamari_hand_*`, `katamari_dlc_unlock_packs`); `KATAMARI_BUILTIN_CONFIG` ->
  `WC14_BUILTIN_CONFIG`, `katamari.toml` -> `wc14.toml`; `dist/switch/katamari-nx` -> `dist/switch/wc14-nx`;
  `tools/make_katamari_tomls.py` removed.
- Icon (`tools/switch/icon/katamari_icon.jpg`) and Katamari's forwarder files removed; no icon of our own yet.
- `app/src/katamari_keys.cpp` -> `app/src/wc14_keys.cpp`: it holds no address, only keys and the frame cap that the kept
  files read.

Left in place, to deal with at their step:

- Renut's hook files (`app/src/renut_engine/gpu/d3d/hooks/*.cpp`, `guest/widescreen.cpp`, `photo_capture.cpp`) still name
  Katamari's addresses, compiled unregistered: rebinding them is step 1's "Renut's Direct3D at this game's addresses"
  (tools/renut_state_tables.py, tools/d3d_device_layout.py, the remap tools; pacman-nx's notes have the method).
- `app/src/cpu/hot/banjo_hand_natives.h` keeps Katamari's hand-written natives; none is used while hand.txt is empty.
- `me/banjo_me_hooks.cpp` and `renut_engine/hooks.cpp` (not built; read by tools/d3d/*), and the `KATAMARI_BANJO_ADDRESS_HOOKS`
  blocks (0) in FPS.cpp and me_ring_wait.cpp.
- `dlc_install.cpp`'s Katamari pack list only applies to Katamari's title ID.
- The tools' comments and option names that still say katamari (`KATAMARI_RENUT_HOOKS`, `tools/*.ps1` headers).

## Code generation (2026-12-05)

- Host tools on this PC: VS 18 Community (MSVC 14.51), devkitPro's MSYS2 clang 23, Python 3.14 (py launcher).
  tools/pc_env.bat, tools/build_host.bat (now configures `sdk/out/win-amd64` itself), tools/build_switch.bat and
  tools/switch_shaders.ps1 find them instead of the base author's fixed paths. vcvars64 warns that vswhere.exe is
  missing from the VS Installer folder; harmless.
- The generator (`sdk/out/win-amd64/rexglue.exe`) built in about 10 minutes. A code generation takes about 50 s; a full
  `post_codegen.py` about 50 minutes (114,000 functions, about ten times Pac-Man's).
- Image `0x82000000 + 0x1E40000`; code range `0x82350000-0x83BA11A8`; 79,611 `.pdata` functions, about 114,000 after
  discovery.
- **First run**: nine "target not in any function", each a function start after a terminator reached only by a tail
  jump (thunks and the ends of jump-table rows): declared in config/renut_funcs.toml with their listings.
- **Second run**: "Unresolved b target 0x83158E68" (three branches): the shared case body of the dispatcher
  sub_83158DB8, which its siblings also jump to. Declared a function and sub_83158DB8 ends before it.
- **setjmp / longjmp** by shape: setjmp `0x839E5AC0`, longjmp `0x839E72B0` (app/renut_config.toml).
- **built_ptr_scan**: 60 hits; 58 registered in app/overrides.toml (37 MSVC vcall thunks, 21 small callbacks), two not
  (a constant built with `ori`, a false hit).
- **pointer_fixpoint**: 259 accepted, fixpoint in pass 2. (Its first run rejected all 314 as "no code": the generated
  tree did not have the 58 above yet, so its scratch overrides.toml named them twice and the scratch generator refused
  it. Run a code generation after editing overrides.toml, before the sweeps.)
- **gap_sweep**: 537 accepted (28 no code, 48 beyond their gap, 1 fragment), fixpoint in pass 2.
- **override_labels_check.py** (with `--code 82350000:83BA11A8`: its default range is Pac-Man's): 1 of 854 flagged,
  0x82365E40 (FALL: after `bl 0x8235E3D0`, the end of the game's start-up code, which does not return); a vcall-like
  function on r3 / r4 with a pointer in data at 0x82008400: kept.
- **switch_check** (`--code 82350000:83BA11A8 --gen app/generated`): truncated 0, wrong targets 0, missed 0; 14 with
  no bound in the code, 5 with extra cases never taken, 2 odd shapes generated as indirect calls.
- Host shader tools: SPIRV-Cross from KhronosGroup's repository (`S:\Proyectos
enut-ultimate\SPIRV-Cross`, commit
  41c2648; the base's script expected UnleashedRecomp-NX's MoltenVK copy) and the base's uam, built by
  tools/deko3d_build_tools.sh into out/deko3d_tools.

## The first builds (2026-12-06)

What the base's tree lacks on a fresh machine, and where it came from here (all git-ignored or outside the repo):

- **XenosRecomp's `dxc-bin`** (`app/thirdparty/reblue-XenosRecomp/thirdparty/dxc-bin/bin/x64`, `lib/x64`): the
  `.gitignore` keeps the binaries out. The Windows SDK's DXC (10.0.26100) has no SPIR-V code generation ("SPIR-V CodeGen
  not available"), which Renut's host shaders need, so `dxc.exe`, `dxcompiler.dll` and `dxcompiler.lib` are the Vulkan
  SDK's (`C:\VulkanSDK\1.4.363.0`, DXC 1.9.0.5512) and `dxil.dll` the Windows SDK's.
- **`app/tools/dump_shaders.py`**, which gpu.cmake runs when `out/renut_shader_dump` does not exist, is not in the base.
  `python tools/renut_shader_dump.py --image out/renut_image.bin --out out/renut_shader_dump` first (building.md
  section 3), then a configure (`cmake app\out\pc`), and the rule is not made.
- **glslangValidator**: `tools\build_glslang.bat` (from the SDK's glslang) into out/glslang.
- **SPIRV-Cross and uam** for the deko3d shader chain: above.

Results:

- **No shader in `default.xex`**: tools/renut_shader_dump.py finds 0 containers. This game's shaders are in its data
  (`data*.bin`'s EA BIG4 archives, `BIG4` magic; the 3-byte container magic finds hits in the .vp6 movies as often as in
  the archives, so they say nothing). Reading them out of the archives is the shader step's work; the PC runs' captures
  (renut_shader_capture_dir) are the other way in, once Renut's hooks are bound.
- **PC build** (`RENUT=ON`, `tools\build_pc.bat`): `app/out/pc/renut.exe`, 217 MB. The build regenerates and runs
  post_codegen itself when the generator relinks (about 50 minutes of a 60-minute first build).
- **Switch shader package**: `tools/deko3d_shader_package.py` refuses an empty set, so switch_shaders.ps1 stops there;
  `python tools/renut_switch_shader_cache.py --pc app/out/pc` alone makes the `shader_cache_switch.cpp` the NRO needs.
  The NRO is built without a GLSL package (CMake warns: no game shaders on deko3d).
- **First NRO** (`tools\build_switch.bat`, 32 minutes): `app/out/switch/renut.nro`, 139 MB; NACP title `wc14-nx`, author
  xsaja, version 0.0.1. Not run anywhere yet. With Renut's hooks unregistered and no game shader it cannot draw the
  game: it is the build chain proven end to end, not a playable build.

## The first PC run (2026-12-06)

`tools/run_pc.ps1 -Seconds 90 -Name boot1 -Visible` (log in `out/pc_runs/boot1/`, not committed). Renut's D3D12
renderer starts on the host GPU, the game folder mounts as the disc (243 entries), the function table covers
82350000-83BA11A8, and the game runs about 15 s: two XeKeys stubs, a dozen guest threads, optional debug .ini files it
looks for and does not find (`d:\memoryfw.ini`, `d:\loose_files_first`, `d:\career.ini` and others: normal), the
data0.big/data0.bh reads, the Vd* ring-buffer calls ignored (no emulated GPU with Renut). Then it loads
`d:\dlc\dlc_powdll\dlc\powdll\powdllzf.xex.dll`, which has no recompiled code ("LoadUserModule: no recompiled code
registered"), and its first call into it (0x89721A58, from lr 0x824009CC in default.xex) is fatal. The renderer
warning that names "title update 3" is the base's Katamari text; Renut's renderer is used either way.

So the two DLL modules come first: the base takes a second XEX as a codegen `[[modules]]` entry (the manifest's
guest_path; DmC's NTJobCode.xex is the precedent, linked into the NRO by core/static_module_registry.h).

## The DLL modules and the Vulkan runs (2026-12-06)

- **Codegen of the two DLLs**: `[[modules]]` entries in app/renut_manifest.toml, each with its own config
  (app/config/dll_powdll.toml, app/config/dll_footballcompeng.toml: the main config's audit-free keys, register-diet
  keys off, no setjmp/longjmp) and its own folder (app/generated_powdll, app/generated_footballcompeng). powdllzf loads
  at 0x89700000 (+0x170000, code 89720000-897B52D0, 3606 functions), FootballCompEngzf at 0x88000000 (+0x140000).
  Each had one unresolved `b`: the same CRT byte/word copy in both (0x89724048 and 0x880646D8), whose unaligned loop
  branches back to a shared tail the analysis had left outside; an explicit end fixes it. The whole codegen takes
  about 50 s (each module about 45 s). The manifest is an input of every module's stamp, so changing it regenerates
  default.xex too: post_codegen in full again (48 min), then the PC build (58 min).
- **post_codegen runs on default.xex only**: the DLLs are built from the generator's output as it is (correct, without
  the optimising passes). The PC build makes them `renut_powdllzf_xex.dll` and `renut_FootballCompEngzf_xex.dll` next
  to renut.exe. The Switch needs them registered as static modules (core/static_module_registry.h,
  RexSwitchRegisterStaticModule), not done yet.
- **Vulkan**: `--renut_gpu_backend=vulkan` (Renut's renderer, "Renderer: Vulkan on NVIDIA GeForce GTX 1080 Ti").
  Run vk2: powdllzf registers and is called without a fault, then the log is silent for two minutes and nothing is
  drawn: with Renut's hooks unbound the game's Direct3D goes to the ignored Vd* ring buffer, and it waits on the GPU.
- **The emulated GPU on Vulkan** (`--banjo_renderer=emulated --gpu_plugin=xenos --gpu_backend=vulkan`, run vk3emu)
  gets further in 6 s: UI archives (`data\ui\imgAssets\czdata.big`), a `\Cache1` flush, then
  `cache:\replay0.bin` fails ("VFS: 'cache:\' -> [no device]"), and soon after a virtual call through an object
  without a vtable (`lwz r11,0(r5); lwz r11,0(r11); bctrl` at 0x82388474, called from 0x823B4F14) jumps to 0x8021F883:
  fatal. The cache: link (XMountUtilityDrive) is the first lead.

## The cache: drive: the game reaches its menus (2026-12-06)

The fault at 0x82388474 came from cache: having no device: the SDK leaves it unmounted on purpose (runtime.cpp), and
this game needs `cache:\replay0.bin`. `wc14_cache_drive` (app/src/wc14_cache_drive.cpp, on by default) mounts
`<user_data_root>/cache_drive` as cache: from OnPostSetup, before the game starts. It is in the app, not in the SDK's
runtime.cpp: an SDK change relinks the code generator, and the build then re-runs codegen and post_codegen (an hour);
the app change built in 28 s. The game makes replay0.bin 1 GB, a real gigabyte (not sparse on NTFS; on the Switch's SD it
would be one too).

Run vk4cache (emulated GPU over Vulkan, `--banjo_renderer=emulated --gpu_plugin=xenos --gpu_backend=vulkan`): 120 s
without a fault, the language screen (captured at 20 s), then the intro movies with "Press START to Skip" (stadium at
60 s, players at 100 s). The only frequent warning is the emulated GPU's "Texture fetch constant ... has invalid type"
(about 13 500 in 120 s; Xenia's gpu_allow_invalid_fetch_constants). Renut's renderer still draws nothing: its hooks.

## The powdll pointer functions: through the menus to kit select (2026-12-06)

With the 17 functions tools/dll_pointer_scan.py found in powdllzf (0x89798E40 among them), run vk6input (emulated GPU
over Vulkan, the same input_script as vk5input) went 150 s without a fault: the autosave notice (50 s), side select
(80 s), country select, Brazil v Argentina (110 s), and kit select with both player models (140 s). Open on that last
screen: the shirts draw black (the kits' texture, likely; the "Texture fetch constant ... invalid type" warnings and
four vkCreateGraphicsPipelines failures, result -13, are the leads), and the text over the 3D scene is dim. Also logged
once: ResolvePath(Update:\) failed, device not found.

The build before it (out/build_pc_dll2.log): one codegen run, one post_codegen pass, 852 of 852 files unchanged.

## The SPIR-V translator's mixed-up variables: the 3D scene in colour (2026-12-06)

Every 3D scene came out under a uniform beige veil (the pitch, the players, the hills of the dribbling skill game the
game plays while the match loads), and four pipelines were refused (vkCreateGraphicsPipelines result -13). With the
Vulkan SDK's validation layer (`VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation`, `--vulkan_log_debug_messages=true`,
run vk9valid) the cause: VUID-VkShaderModuleCreateInfo-pCode-08737, "OpStore ... type does not match" on
xe_var_vfetch_bound. In sdk/src/graphics/pipeline/shader/spirv_translator.cpp the declarations of var_main_vfetch_bound_
(int) and var_main_tfetch_lod_ (float) were interleaved, so both named the int variable and texture fetches with a LOD
stored a float into it. Fixed by declaring them apart. The translator is in rexgpu-xenos.dll, not in the code
generator: the build took 102 s and did not run codegen.

Run vk10spirv (the same as vk8fetch below, with validation on): 0 refused pipelines, 0 validation errors, the pitch green
and textured, the match HUD, the skill games (dribbling, advanced shooting) between which the match loads.

`--gpu_allow_invalid_fetch_constants=true` (run vk8fetch) silences the ~13 500 "Texture fetch constant ... invalid type"
warnings (fetch constant word 0 0x8A06D800: type bits 0) with no other visible change.

The denser input_script (A at 15 s, then START and A by turns every 4 s up to 100 s, then A every 8 s up to 170 s)
reaches the skill games regardless of how long the movies take; the fixed one of vk6input missed the title screen once.

Open: the shirts draw black (kit select and on the pitch), the shorts, boots and faces are right. The game likely
builds the shirt texture at run time (base, colours, crest, number), so a render-to-texture or resolve path of the
emulated GPU is the lead, maybe the textures behind the type-0 fetch constants.

## The kits: composited on the GPU, read by the CPU (2026-12-06)

The shirts drew black (kit select and on the pitch; shorts, boots and faces right). Not the enhancements: the same
with `--banjo_noncpu_enhancements=false` (vk11noenh, which also brought the beige veil back) and
`--banjo_cpu_enhancements=false` (vk12nocpu). With `--log_level=trace` (vk13trace; the log rotates at 5 MB, the three
files cover a 75 s run) the texture cache's "Created"/"Loaded" lines and the "Resolve:" lines showed it: on entering
kit select the game creates two tiled 256x512 k_8_8_8_8 textures with 10 mips (one a team), loaded once, and makes
six 1024x1024 k_8_8_8_8 resolves to 0x10AB8000 that no draw samples. The game composites each kit on the GPU,
resolves it and builds the shirt texture from it on the CPU; the emulated GPU's resolve writes only its copy of
memory, so the CPU read zeros.

`readback_resolve` (the shared GPU cvar, "none" by default):
- full (vk14readback): the right kits, but the beige veil back on the 3D scenes: another resolve the CPU reads
  (the luminance chain, 512x128 down to 8x8 in k_8, most likely) gives the game a wrong exposure.
- some (vk15rbsome): the veil, and Argentina in Brazil's kit (a stale buffer).
- fast (vk15rbfast): no veil, but Argentina in Brazil's kit: "fast" reads the previous frame and the two kits go
  through the same 1024x1024 target one after the other.

New cvar `readback_resolve_filter` (sdk/src/graphics/vulkan/command_processor.cpp; empty = every resolve, as before):
comma-separated `format:length` entries (FormatInfo's name, length in bytes or `*`). With
`--readback_resolve=full --readback_resolve_filter=k_8_8_8_8:0x400000` (vk16filter): Brazil in yellow, Argentina in
navy, the pitch green, no veil. Both keys are in app/wc14_switch_defaults.toml; PC runs pass them in -Extra. The
D3D12 path has no filter yet. The veil under a full readback is still to be understood (the exposure readback).

## Kit select's black background: the EDRAM path (2026-12-06)

With the kits right, kit select still drew the players on black (and "KIT SELECT" in navy on black). A frame capture
with GFXReconstruct (tools/gfxr/README.md; no RenderDoc on this machine, the Vulkan SDK brings it) and its
--dump-resources showed it, the render targets after each pass of the kit select frame (ks_frame_2800):

- the 3D pass draws the players only, then the game resolves it and clears the EDRAM colour to opaque black (normal);
- then one draw of the emulator's own (pipeline 1322: a host render target ownership transfer, not a game draw)
  fills the 1280-wide target, and it comes out all black; the players' resolved image and the UI go on top of that.
  In the frame before (still country select) the same kind of draw (pipeline 705) brought the menu backdrop in whole.

So the backdrop was lost in the host render-target path's transfers between EDRAM layouts (the scene is drawn in two
640-wide halves, predicated tiling, the UI at 1280). The same capture also shows the beige veil of the 3D scenes on
the right 640-wide half only: the second tile.

`--render_target_path_vulkan=fsi` (the pixel-accurate EDRAM emulation with fragment shader interlock, which the
GTX 1080 Ti has) fixes both: vk17fsi / vk18fsiks, kit select with the menu backdrop, the map and both players, "KIT
SELECT" readable; the skill games' pitch, sky and hills in their real colours, no veil. PC runs pass it in -Extra.

Open: the Switch. Its driver likely has no fragment shader interlock (and the SDK does not fall back when fsi is asked
for and missing: render_target_cache.cpp computes fsi_path_supported and does not use it), so there the host
render-target path's transfer has to be fixed. FSI's cost on PC not measured yet.

## The missing letters: a texture written during its own load

2026-12-06. Country names (and text in every menu) came out with letters missing ("C L BIA", "ENEZ ELA"),
differently from one visit to the next. All the large text samples one font atlas, a linear 512x512 k_8 texture at
0x1B365000, into which the game draws each glyph on the CPU the first time it is needed.

- texture_reload_linear_format=k_8 (a diagnostic: the bound linear k_8 textures uploaded again at every draw) gave
  every letter: the glyphs were in guest memory, the GPU copy was stale.
- WC14_WATCH_TRACE="0x1B365000,0x40000" (faults, invalidations of that range) and texture_dump_linear_k8 (the atlas
  as a PGM each time its bytes change) showed one fault per glyph: a glyph's rows span several pages; the first
  row's fault unprotects the whole 64-page block and the GPU thread uploads the atlas again within the millisecond,
  while the CPU is still writing the next rows.
- The cause: a write that faults after the upload but before Texture::MakeUpToDateAndWatch registers the texture's
  watch invalidates the shared memory pages and fires no texture watch. The texture was then marked up to date
  with half a glyph, and kept so until the next write to the atlas.
- The fix (pipeline/texture/cache.cpp, SharedMemory::IsRangeValid): MakeUpToDateAndWatch, under the global lock,
  leaves a texture whose range is no longer all valid outdated and unwatched ("Written during its load" in the trace),
  so it is loaded again at its next use. Not for scaled resolves. Global: every CPU-written texture benefits.
- Checked twice with the country-cycling script (glyphfix3, glyphfix4): every name whole, where glyph2 and glyph3
  lost letters every time.

## In the match: controls, frame rate, the commentary's reads

2026-12-06.
- X/Y "not working": the profile's control method is TWO BUTTON (side select), where the game uses A and B only.
  LT/RT there switches it to CLASSIC (checked, run xy3). A game setting, not the port.
- Frame rate (gpu_log_swap_rate, the game's swaps per second every 5 s), a match on the PC (GTX 1080 Ti):
  FSI 55-58, fbo 49-57. FSI costs nothing here. The SDL output had no silence from missing frames.
- The commentary: every file read of the game goes through one guest thread (t2440 in the user's session), the
  speech bank eng_us_2.big (593 MB, 6 KB reads at scattered offsets) interleaved with the data*.big streaming;
  reads of 10-200 ms (median 18) from the game folder's disk (S:, a 4 TB HDD). The Xbox 360 read slower media,
  so the disk alone does not explain it. The reads are not overlapped: pgr3_io_async_min_kb=4 took 1 read of a
  match. Open: whether the speech reads wait behind the data reads longer than on the console, or the XMA
  decoding of the speech falls behind.
- One crash in a run toward side select (xy1, once in ~20 runs): a virtual call with a null slot (lr 836CE5AC,
  sub_836CE548 releasing an object through the allocator at 0x831568F4): an object already destroyed.

## Title Update 1 and the other discs (2026-12-19, to do)

The port is built on the disc's own `default.xex` (media `5D31A745`, version 0.0.0.13), with no update applied: no
`.xexp` in the game files. The user's `2014FIFAWorldCupBrazil454109D4_TU1.zip` (repo root, not committed) holds TU1
for four disc editions, each a delta patch (XEX2 header keys 0x3FF and 0x5FF) from its disc's version:

| Media ID | Disc version -> TU1 | File in the zip |
|---|---|---|
| `553FCC9A` | 0.0.0.12 -> 0.0.1.12 | `TU_12K22EK_000001G000000.000000000008C` |
| `5D31A745` | 0.0.0.13 -> 0.0.1.13 | `TU_12K22EK_000001K000000.000000000008D` (ours) |
| `12BDAEFA` | 0.0.0.15 -> 0.0.1.15 | `TU_12K22EK_000001S000000.000000000008F` |
| `290A9ADA` | 0.0.0.17 -> 0.0.1.17 | `TU_12K22EK_0000024000000.000000000008H` |

To do (the user, 2026-12-19):
1. Include TU1: apply the 5D31A745 patch to the XEX and port the patched executable. It moves code, so: a new codegen,
   every hand-placed address found again (the frame limiter sub_82366AB0, the D3D hook map, wc14_entry_hooks.py's three
   functions, the crowd sampler, overrides.toml, the hot lists), and a new PGO profile. First step: diff the patched
   image's functions against ours to see how much moves.
2. The other three discs: make the port accept them.

Checked 2026-12-19 with two of them (`isos para revisar/`, not committed): the USA disc (En, Fr, Es; media `290A9ADA`,
version 17) and the Brazilian one (En, Pt; media `553FCC9A`, version 12). Ours is En, De, It (media `5D31A745`). Their
`default.xex` and both DLLs differ only in their headers and encryption: decrypted (AES, retail key) and rebuilt
(basic compression), the three images are byte for byte the same (default.xex 0x1E40000 bytes at 0x82000000,
sha1 71d3dd3e...; powdll ceb9f8be...; FootballCompEng 504b51ac...). The same code: the NRO, its hooks and its PGO
profile serve all three. What differs is data only: the language archives (`fre_fr`, `spa_mx` / `por_br` against
`ger_de`, `ita_it`), `data/loc/locale.big`, `data7.big`/`.bh`, `datax.big`, a few hundred bytes of `data1.big`, and four
French adidas movies. Nothing in app/ keys on our disc's files or media ID. To test on the console: each disc's files
as the game folder. The fourth, the European Fr/Es/Nl disc (media `12BDAEFA`, version 15), checked the same day: the
same images again. Its language archives are `fre_fr`, `spa_es` (Spain's Spanish; the USA disc has `spa_mx`) and
`dut_nl`, and it has no `eng_us_2.big`: the only disc of the four without the English archive (592 MB, likely the
English commentary). All four editions in TU1's zip run one code image.

### TU1 measured (2026-12-19, nothing in the port changed)

Work folder `out/tu1_analysis/` (ignored): the generator runs on `default.xex` with the update's `default.xexp` next to
it (the runtime's loader applies it: "XEX patch applied successfully: base version 0.0.0.13, new version 0.0.1.13";
`REXGLUE_DUMP_IMAGE` writes the patched image). Minimal configs; the TU1 tree needs 11 tail targets as functions
(`app/renut_config.toml` there), and generates in 30 s.

- A relink, not a small patch: .text 0x18511A8 -> 0x1851870 bytes, 99 % of its words differ, `.data` 30 %. Functions
  113,670 -> 113,680; tools/map_functions.py pairs 107,665 (52,906 the same text, 51,339 the same shape, 88 changed,
  3,330 doubtful), 6,005 unpaired. The frame limiter sub_82366AB0 is at 0x82359A38; the D3D library moved by about
  +0x2A0 (D3DDevice_AddRef-area 0x8246FBD0 -> 0x8246FE70).
- The 319 D3D hook addresses: all paired (289 the same text, 43 the same shape, 4 doubtful): the device layout is
  probably unchanged; to check.
- tools/remap_addresses.py --dry-run over the hooks, d3d headers, overrides.toml, renut_funcs.toml, the hot lists,
  wc14_frame_limiter.cpp and wc14_entry_hooks.py: 2,780 addresses, 1,527 mapped. Most of the rest is overrides.toml
  (1,045: its boundaries come from tools that can be run again on the TU1 image) and data addresses in the hook files'
  comments (other games' addresses); the hand-checked part is the hooks' real data constants and ~45 doubtful starts.
- The update also patches both DLLs (`*.xex.dllp`) and adds `patch.big` (BIG4: `data/attribdb2/attribdb.bin`, a
  stadium UI archive, options.txt), identical in every disc's TU1.
- The USA disc plus its TU1 gives a byte-identical image to ours plus ours: one TU1 build serves every disc.

## Next: the phases (agreed with the user 2026-12-21; phases 1 and 2 started 2026-12-22)

Standing rules: local commits only; ask before any build or codegen; few console tests, so changes go in bundles.

**Phase 1: base sync (ultimate base 14672d47 -> 5c5e409a, ports 949-987 and MasaGratoR's PR 5).** Take everything
useful to this port, break nothing that works. In: port 974 (the machine copies' raw rule and `REX_STACK_FWD4`: a real
bug here, wc14's copies `sub_83A7E168` (a stale vector stored to guest memory, the RR6 shape) and `sub_836E0A48` (to the
stack); those copies made afresh, not only rewritten), 960 (`switch_commit_on_first_touch`), 975-977 (`call_reloads.py`
sees every call; post_codegen runs it with `--restore`), 984 (AddRef count from d3d.h; ours is 0x3C either way), 985,
986 (wider generic shader variant; measure), 949 (uam's colour-output check), 973, 979/982 (tools, the hot list's 47),
981, PR 5 (`switch_perf.cpp` closes its clkrst/ts sessions). Out or off: Katamari's draw-thread rounds (950/959),
Hydro Thunder's and Space Marine's game-specific ports unless off by default, PC/Ryujinx-only fixes. Method as the last
sync (`docs/ultimate-sync.md`, `ult_port_sync.py --range`), wc14's own changes kept (frame limiter, Auto cap, cached
level readbacks, localized_bulk).

**Phase 1 done 2026-12-22** (branch `base-sync-987`, cbe583e1; full codegen and post_codegen afterwards). What differs
from the plan above:
- The draw-thread rounds (950/959) are in and on: they are generic and exact, each with its own switch
  (`renut_host_round2/3/4`). The grouped setter writes were checked against the 2.0.21250 offsets.
- Port 974 touched three copies here, not two: `sub_83046A60` as well (found by looking for raw stores of a vector's
  bytes after its last write). After the new codegen the 433 files have none.
- PR 5 as published does not compile (a missing parenthesis in `switch_perf.cpp`): fixed here.

**Phase 2: one build for prueba 49.** Carries the sync, the cached level readbacks (1cf04379) and the Auto 60/30 cap
(bb851d11, L3+R3 menu "Auto (60/30)"). Needs post_codegen at least (the copies), so not the plain incremental
`use49.bat`. The user plays with the USA disc's files (Spanish, `spa_mx`) and the 2014-07-15 squads/assets saves from
`isos para revisar/para la SD/` on the SD. Check: no regressions, the pro camera and free kicks at a steady 30, the
normal camera at 60, the two fixed copies.

**Phase 2 built 2026-12-22 04:23** (`switch-pgo-use/renut.nro`, session 47's profile; not run on the console yet).
- The USA disc is extracted for the SD (`isos para revisar/para la SD/switch/wc14-nx/game_root`). Its `.fxo` files differ
  from ours in padding after the parameter names only: its 455 shaders have the hashes the NRO carries, none missing.
- `pgo_profile_check.py` says LOST for the renderer's files; it counts "source locations have changed", where GCC still
  uses the counts. Really without a profile: 6 + 9 functions of textures.cpp, 4 + 1 of render/draw.cpp, 16 + 6 of
  queued.cpp (QueueDraw, MarkedDelta, CaptureDelta...), 12 + 2 of d3d_native_state.cpp (changed + new). The next PGO
  session gives them one.

**Prueba 49 (2026-12-22, the log read):** wide shots of the pro camera from 23-43 fps to a steady 30 (render thread 14.4 to
8.7 ms a frame); a match at 56-60 fps; the pre-match minigame 25 fps, GPU ~39-43 ms a frame. No crash. Two faults:
- It stayed at 30 after the pro camera: Auto's load rule dropped six times at the normal camera, and the return from the
  game's own interval asked for a 17.5 ms mean. In every wide shot the game itself asks for interval 2.
- Commentary in English with Spanish texts: the game's own `CommentaryLanguage`, kept in the settings save of the old disc.
  Changed in the game's audio settings.

**Written for prueba 50 (2026-12-22; not built, needs post_codegen: the copies and the generated text change):**
- Auto cap: `wc14_auto_cap_drop_ms` 0 (no drop by load), back to 60 at the frame the game's interval is 1 again.
- `wc14_hand_audio_mix`: natives of the mixer's gain mix (sub_8390C3F8) and ramped mix (sub_8390C550), the loops inside
  sub_83927488 (10 % of the audio thread). `wc14_hand_audio_fir` (sub_83905E08, another 10 %) checked at last and on in the
  SD's toml. tools/tests/audio_mix_native_test.py: the generated originals against the natives, bit for bit.
- tools/half4_neon.py (`REX_HALF4_NEON`): the four-half pack and unpack in the vector unit, 46 + 33 sites in the text and its
  copies, all in the animation code (sub_825A5040, 2.4 % of the match's samples: 3,396 to 2,756 bytes; sub_825A38B0 and
  sub_825A3A10 43 % and 25 % smaller). tools/tests/half4_neon_test.py: every half and every float.
- Left as they are: sub_8392CC48 (the compressor: log / exp and a branch per sample, its time spread over 33 KB),
  sub_829534F8.
- The minigame: the crowd cards' pixel shader (3AAF2F6DFC8A4EA1) is one fetch and a clip already; the cost is 38 M shaded
  pixels a frame in 19 draws (prueba 44), some 40 layers. To find out next: the order the cards are drawn in (nearest first
  would let the depth test reject the hidden ones; it is opaque with a clip and writes depth).

**What the port never did: the base's per-game CPU data (audit of 2026-12-22, nothing built).** In prueba 49's match the
game's cores 0-2 are full (all threads 311-329 %) and 78 % of the samples are recompiled code, the busiest function 3.6 %:
only something that acts on all of it helps. These read the game's own data, and wc14's are empty since the port's start:

| What | State here | Worth |
| --- | --- | --- |
| Memory predictor (docs/memory-predictor.md: `prefetch_ahead.txt`, `silent_stores.txt`) | no rules | Katamari on the console: main thread -28 %, all threads -17 %, at 1963 MHz; PGR4 less; at stock clocks not measured, expect less. Here 18 % of the match's samples stand at an instruction that uses a value loaded in the four before it (a rough count) |
| `app/indirect_promotions.txt`, `indirect_no_cache.txt` | 0 of 95,815 sites | small: RexSiteFind + RexCallTarget 0.6 % of the samples |
| `tools/hot_insns.py` (counted PC run) | none | small |
| `app/config/hot_edges.txt`, `hot_functions.txt` | empty | small: PGO already gathers the hot code (half of the samples in two 2 MB stretches). From pgo-inplace: 3,160 edges, 11,435 functions; made, not put in |
| CMake `SSASR_NO_AB` | OFF: the in-run A/B tests are in the renderer | small |

All of them change the generated code or the renderer, so they go in before a PGO session, never after. The recordings come
from PC runs (a `RENUT_MISS_CENSUS` build and an input_script into the match: no console test).
Same PC run, for the minigame: the order the crowd cards are drawn in. Prueba 44: 656,098 zcull blocks passed and 227,025
rejected for 38.2 M shaded pixels, so few cards are hidden when they come; nearest first could take most of those 18 ms.
TU1 renames every function (a relink) and so loses the PGO profile and these addresses: done first, one PGO session serves all.

**Phase 3: TU1** (measured above: a relink, every D3D hook paired). `tools/remap_addresses.py` for real, the ~45
doubtful starts and the hooks' data constants by hand, overrides.toml's boundaries made again on the TU1 image, the
DLL patches and `patch.big` (the runtime applies `default.xexp`; check the `.dllp` and the update data mount), a full
codegen + post_codegen, a new machine-copies list, then prueba 50 (PGO session) and prueba 51 (the PGO build). One
NRO for every disc (USA + TU1 == ours + TU1).

**Phase 3 started 2026-12-22, branch `tu1` (code generated; not built, not run).** Every address the port uses is moved to TU1:
- Two new tools read the two images alone: `tools/remap_by_image.py` (the code at the address) and `tools/remap_by_refs.py`
  (who points to it or builds it). They agree on over 1,100 addresses. map_functions.py is wrong in some rows of twin
  functions (a few of 500 checked).
- Direct3D: the state tables are at 0x83BC4170 / 0x83BC4630 and give the 222 state hooks the addresses the map gives them;
  878 functions compared, one word different (a compiler's table), no device field moved.
- The functions the port replaces or enters by hand (memcpy, memset, memmove, state flush, matrix copy, the audio three,
  limiter, crowd) are the same instruction for instruction but for data addresses.
- `overrides.toml`: 823 entries placed, 33 commented out at its end (one-word gap pieces, and 0x8265DCA8 / 0x82F72320, which
  a data pointer names: look at them first). `renut_config.toml`: the non_argument keep
  list equals the audit run on TU1's own code (tools/non_argument_audit.py on out/tu1_analysis: 174 of 174, as on the base).
- Without `default.xexp` the start stops with the reason in the log (`RenutApp::CheckTitleUpdate`).
- The SD: an `update` folder beside the NRO with the update's files as they are (`default.xexp`, `dlc/`, `patch.big`,
  `patch.bh`). The game opens `Update:\patch.big` itself; the runtime finds the modules' `.dllp` there.
- The SD's wc14.toml at that build: `8396BC10` -> `8396BE50` (twice), `838D2B40` -> `838D2A98`.

**TU1's code generated 2026-12-22.** Source: `app/assets_tu1` (ignored by git: copies of the xex / xexp and the DLLs with their
`.dllp`; the configs' `file_path` names it). 114,859 functions (base 114,846).
- 11 functions of TU1's own declared (3 unresolved branches, 3 vcall thunks, 3 by pointer, 2 gap sweep) and 5 in powdllzf; the
  sweeps, run again, find nothing new (0x82CE0004 is a constant). 0x8363F800 taken out: it cut a function in two.
- **Corrected 2026-12-23.** Those sweeps had read the disc's executable: `tools/pointer_fixpoint.py` (and `gap_sweep.py`, which uses it)
  had `app/assets/default.xex` fixed. The first run on the PC ended after 20 s, "unregistered function 0x8376FAE8". They now read
  the executable the manifest names: 74 more functions (37 by pointer, 37 by gap), 5 wrong ones out. `tools/gap_fixpoint.py` still has the
  fixed path (not used).
- The DLLs' 19 addresses paired by their words, and by the pointers that name them.
- Clean: override_labels_check 0 of 902, switch_check (0 truncated / wrong / missed), read_before_write (nothing the base does
  not have), non_argument audit 174, all in the keep list, audio_mix_native_test OK.
- post_codegen: 88 min at low priority, 51 at normal. `out/post72` is the tree after step 72: a change of the memory rules, hand.txt or
  localized*.txt only needs `rm -rf app/generated; cp -rp out/post72 app/generated`, `py tools/direct_calls_late.py --gen app/generated --write` (2026-12-26: without it the calls of
  a function new in a list, or of a new REX_HOOK_RAW, go past the copy or the hook without a word) and `RENUT_POST_FRESH=1 RENUT_POST_FROM=73`
  (some 15 min at normal priority). Not valid after a new codegen.
- The two mixer natives needed a localized.txt line: 8 calls went to the slow version (also true on base-sync-987).
- Switch syntax check without the precompiled header (the one in app/out is the base's: stale, errors of redefinition): 13 of 13 hot
  copy files and 10 of the generated ones. The build must make its precompiled header again.
- The base's trees are `app/generated*_base` and `out/images_base`: rename them back to build base-sync-987.

**The memory predictor's recorder (built and run 2026-12-23).** All in `out/census` (not committed):
- RAW is `rawapp/generated`. It needs `app/generated/codegen.partition.json` copied in before generating, or the functions fall
  in other files (0 of 409 alike without it, 409 of 409 with it).
- `miss_replay.exe` (the model; needs `-Isdk/include` too), `configure.bat` / `build.bat` (the recorder, `app/out/pc-census`),
  `run.ps1` (TU1's files by `--update_data_root`, a copy of the profile), `drive.py` (pad and recording by file: it runs at a few
  frames a second, so no script of seconds), `search.sh` (`--memory 82`: 80 ns at the stock 1020 MHz).
- A new PC build folder would generate again and run post_codegen (88 min) over the finished tree: `app/generated/rexglue.cmake`
  got `AND NOT WC14_GENERATED_READY` by hand and the folder has it ON. Every codegen writes that file anew: `out/t/gen.sh` puts it back.
- The recorder's exe was 2.7 GB and did not start: `RexMissSite::lines` is now allocated at a site's first charge (786 MB).
- TU1 on the PC: title, menus and a Brazil - Argentina match play; every self-check 0 differences.
- The rules enter at step 73: `out/post72` and `RENUT_POST_FROM=73`.
- **The rules (2026-12-23): 35 look-aheads and 35 silent stores.** Three recordings of one run: the kick-off, open play before the
  crowd, Argentina at Brazil's area. In the model, on the recording the search did not see:

  | Memory trip | Rules | All | Thread 5 | Thread 4 | Thread 6 | Thread 1 |
  | --- | --- | --- | --- | --- | --- | --- |
  | 82 cycles (80 ns, the figure of an overclocked memory) | 18 | -0.55 % | -2.1 % | 0 | -1.3 % | -0.2 % |
  | 120 cycles (a guess for the stock memory; `--top 120 --earlier 40`) | 35, in the code | -1.9 % | -4.4 % | -2.8 % | -2.1 % | -0.9 % |

  A small gain, not the global one hoped for: this game waits 7 to 35 % of its threads' time (Katamari's main thread 43 %), and
  `miss_left.py` shows it spread thin, the busiest load 3.4 % of what is left. No pattern is worth a new kind of rule. Not measured on the console.
  30 min for the first search, 90 for the second. Recordings in `out/census/rec_tu1`, tied to `out/gen_recorder` (the recorder's tree).
- `object_table.cpp` did not compile for the PC since the sync (KernelState incomplete): fixed. 114 changed files checked for the
  PC: the rest are right, five need the shader headers the build makes.

**From nfsmw-nx 2.0.0-2.0.2 (read 2026-12-22; github.com/StevensND/nfsmw-nx, GPL-3.0, on the same base).**
Written on `tu1` 2026-12-22, syntax-checked with the Switch compiler, never built nor run on a console:
Switch Frame Tap, the shader cache in memory, the window's format, L+R+Up. What differs from nfsmw-nx:
- Core 3 while a debugger is attached: the XMA decoder leaves it (`StreamCore3`, switch_perf.cpp; `switch_stream_free_core3`
  1 / 2 / 0). The game's mixer stays on it (off it, its block is copied while it is filled).
- L+R+Up (`input_lr_up_profiler`) opens the base's own panels (`banjo_show_profiler`, profiler_overlay.h), which show
  more than nfsmw-nx's (the game's waits), with its thread list and cores added. Size: `wc14_profiler_scale` (1.2).
- `rex_profile.log` is written at log_level "info" as before (nfsmw-nx stopped it at "warn" too).
- Look at on the console: the audio with and without a stream, and "[stream]" / "[window]" in rex_stderr.log.
Not brought: `WholeHash3D`, `RENUT_PIN_HOT_CODE`, `nfsmw_tapados`, the updater.
The list as it was read:
- Switch Frame Tap (docs/switch-frame-tap.md there): the swapchain's images in one block of their own with ordinary memory each
  side (`makeIsolatedBlock`, plume_deko3d), `__nx_exception_ignoredebug = 1`, core 3 left free while a debugger is attached.
- `nfsmw_shaders_en_ram` (banjo_renut_deko3d.cpp): the shader cache read whole at the start and written by its own thread.
- The window's format put back to "not set" between two swapchains (2359-0001 on firmware 23.0.1).
- `WholeHash3D` for every texture with the store cards: textures loaded one after another at one address.
- `RENUT_PIN_HOT_CODE`, which our base has off; `nfsmw_tapados` (objects hidden by the last frame's depth not drawn).
- The updater (nfsmw_actualizacion.cpp: GitHub release, SHA-256, .old kept, toml merged) and the L+R+Up panels
  (nfsmw_panel_perfil.cpp). The updater needs a public repository with releases.
- Already here: GPU 460.8 MHz handheld, the fourth core, LSFG.

**Phase 4:** the pre-match minigame's GPU (crowd card fill, 34-42 ms a frame); the other discs on the console
(Brazil, Europe without `eng_us_2.big`).

### TU1: files for each disc, and the crash at the start (2026-12-23)

- **Each disc has its own TU1 files.** The runtime applies `default.xexp` only to the default.xex it was made for ("XEX patch
  signature hash doesn't match base", code 7); patch.big and patch.bh are the same in the four. The four are unpacked in
  `out/tu1_all/<media id>`. The patched image is the same for the USA disc and the first one, so one NRO serves both. The SD
  folder has the USA disc (290A9ADA) and its files in `update/`.
- **Crash at the start, seen only on the PC and only with the PC loaded:** `[bad call] target 00000000 lr 826EB808` (or
  8238E070) in the main thread, 8.4 s after XamMediaVerificationCreate. The main thread waits for the job
  SecondInitGameComponent, which fills the allocator table (0x83C9BF88). The job library asks the game's handler
  (sub_82F7E908, kept by sub_823F9F90) about a wait of over 8.0 s; the answer ends the wait with the job still pending.
  Four runs without load were fine, two of three under synthetic load (4 and 8 busy processes) crashed. The base image has
  the same wait function (50 of 56 words equal), so this is not something the TU1 added.
- **Fix:** sub_823F9F90 stores 0, "no handler" (`tools/wc14_entry_hooks.py`, step 94): waits last until the job is done, and a
  job that finds a full queue is no longer dropped (sub_823FD1E8). The game does the same in sub_831DCBB0.
  Checked on the PC with the final generated code: 7 of 7 loaded starts good (5 with the first disc, 2 with the USA one);
  in the two that were measured the job took 10.6 and 11.1 s and the main thread waited for it. Not seen on a console.
- `wc14_entry_hooks.py` put its calls twice when run again on a finished tree (gen_card_runs.py adds a line in between);
  it recognises that form now.

**PGO session 50 (built 2026-12-23, commit 9673d147 plus these notes, not run on a console yet):** `app/out/switch-pgogen/renut.nro`
(185,235,653 bytes, the instrumented build; elf kept as `renut_sesion50.elf`), 37 min with the objects already made. In the SD
folder with wc14.toml (TU1 addresses, GPU and thread profiles off) and `update/`. Its streams (`pgo/`) are for this generated
code only: do not mix them with session 47's.

### Console run 50 (2026-12-23): TU1 runs; a crash in the second half, found and fixed

- First TU1 run on the console: starts, the patch applies (0.0.0.17 -> 0.0.1.17), the NRO's own shaders (952 KB) are used now.
  Until run 49 the SD's `deko3d_glsl.bin` of December 7 (1039 KB) was read in their place: it goes first when it is there.
- **The crash** (after 26 minutes, main thread, sub_823FA5A0 in sub_823FB468 <- sub_837DDB60, a pool of 4 KB blocks): the free
  list's head held 0x00740800. The pop is `lwarx r8,0,r3; lwzx r6,r4,r8; stwcx. r6,0,r3`: the 360 refuses the store after any
  write to the head, the generated compare-and-swap only when the value differs. A block popped, written to and pushed back by
  other threads in between leaves the same value, and the "next" read from its data becomes the head (ABA).
  Of the 1,089 lwarx / ldarx loops this is the only one that reads memory between the two. Not TU1's: the base has it too.
- **Fix:** `sdk/include/rex/ppc/list_pop.h`, `tools/list_pop.py` (the last step, #118; 83 bodies): the next is read again between
  ldaxr and stxr. `tools/tests/list_pop_test.py`: a PC model breaks the list with the compare and not with the reservation;
  the Switch code is checked by its instructions. The PC build keeps the compare. Not run on a console yet.
- **Profile:** the run's stream (26 min, menus and a first half) merged into `pgo-inplace` (849 files; session 47's is
  `pgo-inplace-47`). The changed files compile with it without a mismatch (189, 206, hot_guest, shard 7).
- A second session (15 min, folder `50b`, no crash) merged with the first (`--all`, 2 runs). frame_cap Auto went to 30 at the
  game's request 14 times and back to 60 each time.

**Prueba 51 (built 2026-12-23 from d885ae13, 45 min, not run on a console yet):** `switch-pgo-use/renut.nro` (140,695,749 bytes, elf
`renut_prueba51.elf`), everything compiled again: ninja does not follow the .gcda files, so `ninja -t clean` before a build with
a new profile. wc14.toml: the TU1 addresses, GPU and thread profiles on as in prueba 49, to compare.

## Console run 51 (2026-12-23, docked, stock clocks, TU1)

12 minutes, up to the start of the second half; no crash and no bad call. The L+R+Up panels work.

- **Match:** mean 59.4 fps, median 59.8 over the windows at the 60 cap. Cutscenes and half-time locked at 30, and Auto
  goes back to 60 after them.
- **Long frames remain:** 12-13 % of the match frames over 25 ms, 2.7-2.9 % over 33 ms (run 49, handheld: 13.6 % and
  3.0 %). GPU 10 ms and render thread 4.4 ms are not the limit: cores 0-2 are full (the game's five heavy threads 62, 57,
  45, 41 and 40 %, the render thread 25 %) and core 3 has 8 % idle. Only less CPU work helps here.
- **Late audio blocks:** 122 every 10 s in the match, 2 in the menus. **Likely cause:** XAudio's mixer is two threads
  (sub_8396CBD0 starts them). sub_8396BE50 leads: it wakes sub_8396BEB0, both take jobs in sub_8396BEE0, and the leader
  waits for the helper in sub_8396D390. The leader has had priority 0x2D on core 3 since run 28-29; the helper was left at
  0x3B on cores 0-2, behind the game's threads, though it needs 0.5 % CPU. Share of the leader's stack samples in
  that wait: 7 % with the CPU under 200 %, 32 % at 200-300 %, 83 % above 300 %; late blocks 2 / 51 / 121. In the match
  windows with more of the wait, 141 late blocks against 102.
- **Fix (toml only; confirmed by run 52):** `@8396BEB0=0x2D` in switch_thread_priorities, `@8396BEB0=0x8` in
  switch_thread_cores.
- **Priorities checked and left alone:** "Audio DSP" stays at 0x3A (silent gaps 13 -> 3.6 every 10 s from run 33 to 34;
  different builds and modes, so not a clean comparison). Main XThread stays at 0x3B (run 32 with 0x3A: 53 fps, 403 late
  blocks; what the match's own speed did was not looked at: run 56).

### Console run 52 (2026-12-23): run 51's NRO with the helper's priority (toml only)

7 minutes docked, stock clocks, no crash (the `rex_crash.log` in its folder is session 50's). Late audio blocks in the match:
**122 -> 0 every 10 s**; the user hears it much better. The cause above is confirmed. fps and long frames as in run 51
(58.8 mean, 2.7 % of the frames over 33 ms).
- **Left:** bursts of silence in the game's own mix, 20-35 gaps in some 10 s windows and 1-3 in the others (mean 7.8, run 51 3.2).
  The user heard "instruments" once, faintly. The bursts do not go with slow reads of the SD. Cause not known.

### The motion curves' solver (2026-12-23, in the code, not in any NRO yet)

- **Where the CPU goes in the match:** 69 % of the samples in game code stand at a load or a store; floating point 1-2 %. The
  mappings are on 2 MB blocks already. A vector load behind narrower stores: 0.3 %. No general cure in either.
- **sub_82950D78** solves for a point of a motion curve by Newton's method, always 20 rounds. Its loop, inlined in
  sub_82953F70 (the first function of the match, on the two worker threads), is 1.5-1.6 % of all the CPU. Now it ends
  when the result repeats (`tools/newton_exit.py`, `rex/ppc/fixed_point.h`): the same result bit for bit.
- **Test:** `tools/tests/newton_exit_test.py`, 6 million calls, none different; 20 rounds -> 3.9 on made-up curves of plausible
  size (not recorded from the game). Expected: about -1.2 % of all the CPU. Not measured on the console.
- Looked at and left: sub_8240E788 (RefPack of the replay, level 9: a shorter search changes its output), sub_8392CDF8 (the audio
  filters, each sample depends on the last), sub_825AFB18 (atan2, already in vectors).

### The repeated-work census (2026-12-23, for console run 53)

`wc14_repeat_census` (off; on in run 53's toml) counts how often 45 hot functions of the match are called again with the input
they had moments before: work the port could keep. Of every 16384 calls a thread makes to one, 512 are looked at: a hash of the
argument registers and of the memory it reads through them, in a set of that window. A `[repeat]` report every 20 s in the log.
- `tools/repeat_sites.py` chooses what is hashed (a straight pass over the guest code: an estimate; pointers behind pointers are
  not followed, so a high share is a hint to check, not a proof). Copies inlined into other copies are not counted.
- `tools/repeat_census.py` puts the calls in the generated code. The callee is declared pure: with an ordinary call GCC adds an edge
  for a call that may not return, and the functions lose their PGO profile (checked both ways with sub_82D33FA0).

### Console run 53 (2026-12-24): handheld, stock clocks, the curve cut and the census

8 minutes, first half to 23', no crash, late audio blocks 0, silent gaps 4.3 every 10 s. The user: better, still heavy at times.
- **Frames:** mean 16.8 ms, p90 26.8, p99 36.8, 2.6 % over 33 ms: as runs 51 and 52 (docked). GPU 12 ms in the match.
- **The curve cut works:** those functions 3.5 -> 2.4 % of all the CPU (the forecast was -1.2 %). The census costs 0.3 %.
- **The census found no large cut.** What repeats is small: sub_836C3BA8 (88 % same input, 79 % in a row, 0.4 % CPU of its own),
  sub_836C38D8 (91 %, 0.7 %), sub_82F63E40 (87 %, 0.25 %). sub_8392CDF8 (57 %, 2.8 %) and sub_83927698 (56 %, 1.4 %) are audio
  filters with state behind pointers the hash does not follow: not proven repeats.
- **The limiter oversleeps.** At a 60 cap it never plans more than 16.7 ms, yet in 58 of the 144 slowest frames listed (40 %; run 51
  25 %, run 52 27 %) it took more, 25 ms in the mean, 38 at most. Those frames' own work: median 17 ms. Likely cause: the
  main thread wakes at 0x3B on cores 0-2, all full, and waits behind the workers' 10 ms turns. Written for run 54
  (`wc14_wake_priority`, app/src/wc14_wake_boost.cpp; Swap's wait too, 20 ms and more for a render thread of 4): its priority
  raised only while it waits, its own back on waking; the log's "[wc14] limiter waits" line counts the late ones (run 32's 0x3A all the time was worse).
- **The intro's stands close-up:** 21-23 fps with the GPU at 99 % at 460 MHz: GPU-bound (phase 4).
- **Time step (an outside suggestion):** 110 functions load the constant 1/60 and 314 load 60, so a variable step has no single place
  to go in. `frame_cap_catch_up` already is the accumulator, without skipping draws; **wrong, see run 56:** "the match held ~60 steps a second in
  most windows, so what is felt is mostly uneven frames, not lost time" counted drawn frames. The match has 30 steps a second and
  loses some of them.

### Console run 54 (2026-12-24): docked, stock clocks, the wake fix

3.5 minutes, only ~50 s of match (five 10 s windows), no crash, late audio blocks 0.
- **The wake fix helps, not all the way:** limiter waits over 17 ms in 3 of the 29 slowest frames listed (10 %; run 53 40 %), Swap waits
  over 10 ms in none (run 53 8 of 144). Over 33 ms 1.9 % (2.6-2.7 % before), p99 35.8 ms (36.8-37.0). A short sample.
- **Left:** 5-12 % of the limiter's waits in the match still end over 2 ms late, 7 ms in the mean, 25 at most (measured after the
  thread's own priority is back). Likely, not proven: "Audio DSP" (0x3A, 46 % of a core) was on that core; the frame thread wakes
  over it at 0x39, goes back to 0x3B and waits for its burst to end. The same can happen anywhere in the frame.
- **The frame thread is not Main XThread.** The one that calls the limiter and Swap is a 0x824376F0 thread (57 % CPU; seen at 0x39 in the
  profile). Run 32 raised Main XThread (60 %), another thread. The frame thread above the workers all the time is untried. Its
  frames: ~15 ms outside its known waits, 9.6 ms of them on a core.
- **Core 3 has no room** for Audio DSP: 6.6 % idle (33 % ours, the rest the system's).
- **Silent gaps: 21 and 75** in the last two match windows (the last one, 16.6 s, holds the way out of the game). To watch.
- Proposed for run 55: the frame thread at 0x3A, switched on and off every 20-30 s in the match with the frames and the audio counted
  apart for each half, so one session compares both.

### The game's sound thread, 47 % of a core (2026-12-24, runs 52-54; read, nothing written)

The engine mixes blocks of 256 samples: sub_83930310 goes through the voices and calls each one's chain of effects through pointers.
Points of a core (each with what the compiler inlined into it); the list is flat, ~40 of the 47 in 22 functions:
- **sub_8392CDF8, 9.7:** by its code a dynamics processor (compressor or limiter), not a filter bank as said above: |x| against
  the running peak with a branch a sample (64 fcmpu / ble), then a vector log2 and power. Branches to max / select, by hand.
- **Biquads, ~6.6** (sub_8390B710 2.4; sub_83912230 2.9 and sub_83925248 1.4, which run it once a channel): serial in time, but
  the channels are independent: four channels in four lanes, each lane in the original's order.
- **Gains, copies, resampling, ~10** (sub_83927698 4.1, sub_83925800 3.2, sub_83928410 2.6): scalar loops over channels.
- A guess: 10-12 points of the 47, 3-4 % of all the CPU, on cores 0-2. The way: hand natives as wc14_hand_audio_fir, checked bit
  for bit on the PC (tools/tests/audio_mix_native_test.py), each with its key.

### For run 55: the sound thread's natives and the frame thread's priority (2026-12-24, written, not built)

**What the PGO profile counted** (gcov on the hot copies' shards with the console's .gcda of runs 50 and 50b, its stamp made that
of the new .gcno): the compressor 1.04 million calls, always the linked mode, 5.5 channels, a side input in 6 %, **6.5 % of
the samples over the threshold**; under it the exponent is 0 and the gain pow(x, 0) = 1, so the log and the exp of the others were
for nothing. sub_83912230 77 % and sub_83925248 62 % of their calls filter, with 5.8 and 3.8 channels, settings changed in under 2 %.

**The natives** (cpu/hot/wc14_audio_natives.h; keys wc14_hand_audio_comp, _biquad, _interp, on; tools/audio_natives.py puts the
calls, last step of post_codegen.py, no line added): the followers of up to 8 channels in lanes and the power only for vectors
over the threshold; pow() of the time constants once, not once a channel; the biquads by channel in lanes; the single biquad
(sub_8390B710) and the interpolation (sub_8390C190) in fours. Anything out of those shapes is declined before a write.
- tools/tests/audio_natives_test.py, against the generated functions: no different byte in ~440,000 calls a run (three
  seeds, vmaddfp fused and not), dead stack left out, NaN payloads equal. Five of six planted mistakes found; the sixth (a tie in the
  smoothing) gives the same number either way almost always.
- On the PC 4.1-4.5 times as fast (compressor), 3.2 (filters by channel), 1.3 (one channel), 3.7 (interpolation). The Switch: not measured.
  A guess: 47 -> 33-36 % of a core.
- Left as they are: the gains (sub_83927698: its time is in the mix that is by hand already), sub_83928410, sub_83930310.

**The frame thread** (wc14_frame_priority.cpp; the thread that calls the limiter and Swap, not "Main XThread"): priority
wc14_frame_priority (58 = 0x3A), alternating with its own every wc14_frame_priority_ab_s seconds of play at 60; after each pair the log has
"[wc14] frame thread priority RAISED: ..." and "... as before: ...": fps, percentiles, share over 20 / 33 / 50 ms, late wakes split
in woke late / lost the core after, silent gaps. The audio thread goes to 0x39 to stay ahead of it and the wait's boost to 0x38 (56),
in both halves. Default 0 in the code; the toml of run 55 turns it on (out/t/wc14_prueba55.toml).

### Run 55 on the console (2026-12-24, docked, stock clocks): the priority works, the compressor's native never ran

- **Frame thread at 0x3A:** the two pairs of halves that are all match (12:29:33-12:31:55, 50 s each side): over 33 ms **3 of 3,001
  frames raised, 71 of 2,992 as before**; over 20 ms 398 / 746; silent gaps 5 / 33. The report's running totals hide it: the raised
  half of the second pair has the way into the match in it (132 frames over 33 ms). No late wake in either half.
- **Sound thread 47.4 (run 53) -> 45.2 % of a core.** sub_83912230 2.95 -> 0.68, sub_83925248 1.56 -> 1.18, sub_83925800 (the
  interpolation) 3.86 -> 2.82. sub_8392CDF8 9.1 -> 9.2: its samples are in the original's code.
- **Why:** the side input (r6) is there in 94 % of the calls (972,497 of 1,035,022) and gives the detector's samples for 98.9 % of the
  channels. It was read the other way round (6 %) and Compressor() declines r6 != 0. The PC test could not see it: it makes its own calls.
  **To do:** the detector's input from the side (r6 + 16, 1024 bytes a channel, sub_8391FC70 before and its release after), and a count
  of declined calls in the log of every native.
- Not explained: 12:33:36-12:34:36, cap at 30 with p99 57-61 ms.

### For run 56 (2026-12-24, written, not built)

- **The compressor's side input.** r6 -> +0 a mode, +16 a block, +20 its channels, +21 "held". The followers read the block (1024 bytes
  a channel) inside its critical section, which then is zeroed; the gain goes to the mixer's channels as before. Counted again with the
  original header in place: 972,497 of 1,035,022 calls have it, mode never 0 (that ramp is declined), always linked; the 62,525 without
  it have one channel. The test makes 94 % of its calls so, and compares the lock's calls and what the block held at each: 0
  different; six planted mistakes, six found.
- **Counts in the log:** "[hot] audio native ...: N calls, M left to the generated code", at 4,096 calls and each doubling, with the
  compressor's reasons. Read this first after any new native.
- **Priority always on** (out/t/wc14_prueba56.toml, wc14_frame_priority_ab_s = 0). A guess for the compressor: 9 -> 3 points of a core.
- **Read again before the build (the user's request).** The block's channels, not only read but counted: the clear's loop ran 44,976,240
  times of 128 bytes = 5,622,030 channels, the number the followers listened to, and never from an unaligned start; the call's
  channels and the block's come from the same byte of the same object (+46). So the native's conditions hold for the calls counted.
- **Found then:** with ab_s = 0 the priority was set once, and lost for good had the game set its own (each turn of run 55 raised it
  again): looked at every frame now, with a count in the log. The measured priorities and cores, and the XMA decoder on core 3, were
  only in the SD card's toml: built in now (app/wc14_switch_defaults.toml). out/t/after56.sh checks the NRO after the build.
- **12:33:36 to 12:34:36 of run 55:** the game asked for 30 itself (presentation interval 2), the load of a match; the frame thread
  was at 0x3B in its three windows without a wait: the turn without the priority, which does not change at a 30 cap. With the priority
  at a 30 cap (12:27:52 to 12:28:32, a lighter load) the 99th percentile was 37 to 46 ms, here 57 to 61. Likely, not proved.

### Run 56 on the console (2026-12-24, docked, stock clocks, build 23a4c4a3): 59.9 fps, and the match itself runs slow

First half of a match, no crash. The user: slow motion at times; 13 captures at those moments.
- **The compressor's native works:** 524,288 calls, 0 declined. Sound thread 45.2 -> **35.1 % of a core**. Declined by the others: filter 1 22.5 %,
  filter 2 38.6 %, interpolation 9.1 %, one channel 0.
- **The frame thread kept its priority** (raised again 0 times). 540 s at the 60 cap: 59.9 fps, p95 23.0, p99 27.5 ms, 0.17 % over 33 ms; 0.44 silent gaps
  every 10 s, 12 blocks missing, all in the first two minutes. The match captures show 59.9-60.1 fps: what is slow is not the picture.

**The match has 30 steps a second and loses 20 % of them or more.**
- The game's own settings (product.ini in datax.big): `AI_RUN_AT_30HZ = 1`. The input thread asks for a step every 33.3 ms, Main XThread makes
  it (sub_8236F1C0 -> sub_8236E880: 2/60 s more at game + 3440), the frame thread draws 60 images between the snapshots. A step still at work when
  the next is asked for makes that one be dropped (queue sub_8292E9B8, room for 1): the match goes slower, the picture does not.
- **Full speed, measured on the PC** (first disc's build, the game's memory read from outside, halves of 6 minutes, the default): 30.07 steps and 7.5 s of the
  scoreboard's clock a second.
- **The console, by the captures' clocks:** 5.7 to 6.0 s a second in the stretches over 30 s without cutscenes: 76 to 80 % (if its halves are
  of 6 minutes too).
- **The console, by its log, whatever the half's length:** at most 24.4 steps a second from 14:34:51 to 14:41:07 (the 200 Hz limiter's "came in late":
  9,169 in 376 s, a step's turn of the main loop is always late): 81 % at most.
- **Why:** Main XThread has no time left in the match, 0.8 % of its samples at its idle point (menus 91 %). At ~24 steps a second a step lasts ~42 ms: 27 on a
  core, 5 waiting for the workers, 10 ready with no core free.
- **The bill** (points of a core, cores 0-2, 300 in all, 284 used): fixed ~134 (frame 58.5, sound 35, render 25.6, FE 8.4, panel 4.5); the match ~150 at 24 steps
  (Main 62.3, two workers 82.2, the third worker 5.9). At 30 steps it would be ~325: **~30 points too many**. Priority alone gives 26 steps at the
  very most. An estimate: it takes all the workers' time as the match's.

**In the code since, not built:** app/src/wc14_match_speed.cpp counts the steps (a hook on sub_8236F1C0, nothing written): a log line every 10 s of play
("[wc14] match speed: ...", steps a second, a step's length and its time on a core), and the first line of the lower panel. The upper
panel's title has the time of day, for the captures (the user's request).

**Where the points are** (tools: out/t/self56.py, hotpc.py):
- **The players' speed curves, 16.0** on the workers: sub_82953F70 9.4, sub_82952170 2.6, sub_82954750 1.4, sub_82955450 0.9, sub_82955020 0.7... 57,000 calls a second of ~2.5
  us. Straight-line pieces of at most 16 points, integrated and cut one number at a time, but each number goes through memory as a vector of four.
  A native that keeps them in registers, checked bit for bit against the generated code as the audio's: a guess, 16 -> 6.
- **The skeletons' interpolation, 8.2** on the frame thread (sub_825A5448, with sub_825A0720 and sub_825A0A18 in it): half floats widened by hand, unaligned
  loads in two halves. A native: a guess, 8 -> 4.
- The panel itself, 4.5, only while it is open. The filters' declined calls, ~2.
- The third worker (sub_8240E788, the replay's RefPack) cannot go to core 3 as it is: it also takes jobs the frame thread may wait for (sub_8303ABD0).
- Main XThread at 0x3A beside the frame thread: worth its test only with these cuts (run 32 was before the sound's fixes).

### For run 57: the speed plans and the skeletons by hand, the match thread's priority in turns (2026-12-24, written, not built)

All for the 30 steps a second.

- **A player's plan of a run** (sub_82955020, with sub_82954750, 82953F70, 82952170 and the rest it calls): app/src/cpu/hot/wc14_curve_natives.h, key
  wc14_hand_curves. tools/tests/curve_natives_test.py against the generated code, both forms of the multiply-add, three seeds: 0 different in
  ~684,000 calls; of the 34,500 a real match made, 34,496 compared and 4 left to the generated code. ~500 instructions in a usual call. A
  guess: 14 -> 3 to 4 points of a core.
- **A skeleton's pose** (sub_825A5448, with sub_825A0720 and sub_825A0A18 in it): app/src/cpu/hot/wc14_pose_natives.h, key wc14_hand_pose, four bones at
  a time. tools/tests/pose_natives_test.py: 0 different in ~254,000 calls (22 million bones), the 2,760 of a real match all compared. 105 instructions
  a bone on the Switch, 406 before. A guess: 8.2 -> 2 to 2.5.
- tools/match_natives.py (in tools/post_codegen.py) puts both calls in the hot headers. The log counts them: "[hot] match native ... left to the
  generated code". Mistakes planted on purpose: the pose's test found four of four; the curves' test missed one of the checks until it was
  given time for made-up calls after the match's own, and "below or equal" for "below" only makes more calls be left (read, not run).
- **The match thread's priority** (app/src/wc14_match_speed.cpp, keys wc14_match_priority, wc14_match_priority_ab_s; 0 = off, the built-in value):
  Main XThread at 0x3A while it makes steps, 10 s of play with it and 10 without, in turns. The log adds up each half: "[wc14] match thread
  priority, all RAISED / all as before", steps a second, a step's length, frames, audio. Its own priority comes back a second after the last
  step (looked at in the 200 Hz limiter, whose margin is 100 us while raised). A raised thread that yields does not starve the others: after 16
  quick yields each one sleeps 100 us (switch_yield_backoff; 500 yields and 200 sleeps a second in run 56). Turns, menus and the game setting the
  priority itself: run on the PC against a made-up kernel (out/t/chk57/prio.cpp).

**What to expect: a model, not a measurement** (out/t/sched57.py, sens57.py: Horizon's queues, its 10 ms tick, the match's threads with run 56's
times). It gives run 56 24.4 to 25.6 steps a second, by how many waits a step has (measured there: 24.4 at most):

| steps a second | own priority | raised |
|---|---|---|
| run 56 | 24.4 to 25.6 | 24.2 to 26.2 |
| 57, both natives | 26.6 to 28.1 | 26.5 to 29.6 |
| and 10 points less on the workers | 28.2 to 29.6 | 27.9 to 30.0 |
| and 20 points less, workers 10, main 5, frame thread 5 | 29.8 to 30.0 | 29.7 to 30.0 |

- It is some 5 % kind to run 56 (81 to 85 % of full speed, where the captures gave 76 to 80 %). With that taken off, 57 should be at 85 to 90 %, and
  the priority between nothing and 5 % more: the session decides. The rest is ~20 points more to take off. The frames do not change in the model (p95 20 ms, p99 21).
- Main tied to a core of its own is no better than raised alone, and with the frame thread free to go there it is far worse (12 to 17 steps).
- Main does few of the workers' jobs: 16 of its 62 points at most, none of the plans (out/t/share57.py).

**A trap in the tests:** the launcher `py` obeys a file's first line: "#!/usr/bin/env python3" is MSYS2's Python here, whose paths (/s/...) the test
program, a Windows one, cannot open ("no image"). guest_pair.py turns them round now.

### Run 57 on the console (2026-12-24, HANDHELD, GPU 460.8 MHz, stock clocks, build afde4290): the match at 84 %, the priority works

First half of a match, 41 minutes of its clock, no crash. The user: players move as always; faster and slower at times; slow at corners, high balls and crowds of
players; the close-ups of the stands drop a lot. 25 captures.
- **Match speed: 25.3 steps a second of 30 (84 %)** over the play. Run 56 had no meter. The same indirect count for both (the 200 Hz limiter's "came in late", which reads
  too high): 24.4 in run 56, 28.1 in run 57; so run 56 was near 22 (73 %). An inference; the scenes differ.
- **Priority in turns, real play only** (19 turns raised, 17 not; out/t/pairs57.py): 25.5 against 23.7 steps a second, +1.8, standard error ~0.6. A step 38.0 against 41.6 ms.
  Frames the same (60.0 fps, 0.03 % over 33 ms), silent gaps the same (0.5 every 10 s), no block missing. To be left on.
- **Natives:** 171 of 4,194,304 speed plans left to the generated code, 0 of 1,048,576 poses. Workers 82.2 -> 72.5 points, the pose 8.2 -> 3.3 (+1.1 in Gaps).
- **Slow against fast stretches** (out/t/slow57.py): the workers' jobs 30 -> 34 ms a step, Main 28 -> 29, spread over hundreds of functions: no single culprit, the
  machine is full (cores 0-2 at ~286 of 300). At corners a step is 48 to 54 ms, 31 to 33 of them on a core.
- **Main alone needs 27 to 29 ms on a core a step**, of the 33.3 there are: it has to come down too, and its time is flat (the first function 2 %).
- **Core 3:** ours 33 %, idle 16 %, the rest the system's.
- **What the tests themselves cost, not measured:** the stack sampler pauses a thread 440 times a second from priority 0x2A; the open panel is 4.9 points (27 % of it the graph's lines).
- **The stands' close-ups are the GPU's:** 41 to 47 ms a frame at 460 MHz, 26 to 28 of them in the 1280x736 pass (the scene), 10 in the 1280x720 one. The game's steps go down
  with the frames there (8 to 15 a second, though a step takes 14 ms): the scene itself runs slow. The minigame: 16.7 ms and 60 fps while it waits for START, 23.6 before.

### For run 58 (written and built 2026-12-24, played the same day)

- **The match thread's priority** (`wc14_match_priority`) at 58 for good; no more turns (run 57: +1.8 steps a second).
- **What the tests cost, off:** `renut_gpu_profile = 0`, `switch_profile_stacks = false` in the test toml. The panel's graph draws 64 points a line (the worst of each four
  frames, so the peaks stay) without smoothing.
- **1 / x, one round of Newton less** (tools/newton_once.py, in tools/post_codegen.py; 1,740 of the 2,453 places, 415 files, one statement for another on its line).
  The game refines vrefp twice; the Switch's vrefp (frecpe + two frecps) is so near that with fused multiply-adds the second round changes none of the 2^32 numbers
  (tools/tests/newton_once_test.cpp, all of them; and 46 million rounds of real functions in the native tests). 18 of a chain's 69 cycles. Not for square roots: there
  the last round does change one number in ten. The curves' and the pose's natives drop it too.
- **From the same proof:** for 2^-126 <= |x| < 2^126 the game's 1 / x is the division, one step lower when the significand is all ones.
- **Five more natives** (app/src/cpu/hot/wc14_step_natives.h, in place by tools/match_natives.py; tools/tests/step_natives_test.py: the same bits and memory as the generated
  code, unfused, fused and with the Switch's own vrefp, with a real match's calls (out/t/capt4.py), none of which is left to the generated code):

  | Function | Key | Points of a core in run 57 | Cycles a call on the PC, real calls |
  | --- | --- | --- | --- |
  | sub_825AFB18, the angle of a direction (atan2; 1,133 callers) | `wc14_hand_heading` | 3.1 | 655 -> 112 (Switch build only: elsewhere it declines) |
  | sub_8355EDF0, how free a way is of players (it asks for the angle) | `wc14_hand_lanes` | 2.2 | 15.4 k -> 1.9 k (Switch build only) |
  | sub_8240E788, the replay's compressor (RefPack, level 2) | `wc14_hand_replay` | 3.2 | 5.7 M -> 2.5 M |
  | sub_825A0CE0, which bytes changed since the last picture | `wc14_hand_replay` | 1.0 | 1.14 M -> 0.18 M |
  | sub_83808690, 811 numbers through a curve | `wc14_hand_fades` | 1.7 | 60 k -> 13 k |

  The angle was not slow for its 420 instructions but for four reciprocals, each waiting for the last. The ways measured every player's distance before asking for the angle, which leaves out most.
- **The stands on the GPU** (47 ms a frame at 460 MHz in run 57, of 33): the scene's own pass (1280x736) is 28 of them. The fans and players in close-up are the game's
  skin shaders: 400 to 620 instructions and 22 to 32 texture reads a pixel as the console specialises them (out/t/live58.py; the generic ones have 1,900 to 3,100). Sixteen
  of the reads are the soft shadow: a 4 x 4 square of the 1024x1024 map, point sampled (seen in a capture: filters 0 0), compared and weighed in the shader. They are four
  gathers now (`wc14_shadow_gather`; tools/deko3d_glsl_opt.py pass pcfgather, constant 1411; render/wc14_shadow_gather.h): 32 -> 20 reads and 622 -> 606 instructions in the
  heaviest, 24 -> 12 and 22 -> 10 in the next two, in 30 shaders. The same texels: tools/tests/shadow_gather_test.py runs the pass's own text on a GTX 1080 Ti, 0 of 268
  million places differ, and 1,026 of 268 million put on purpose right at an edge. A gather's place is rounded to 1/256 of a texel, not cut: without 1/512 less, 12 % of those
  at an edge would differ (0.4 % of all). The console's GPU is of the generation before that card's: not tried there yet.
  Two more shaders with the lookups read a second map's .w and are left alone. With the key off the compiled code is the same as before.
  **What it saves in ms is not known:** the PC's GPU is not limited by the same thing. The frames' GPU time at the stands says it (47 ms in run 57).
- **The profiles:** GCC finds a function's counts by its line and shape, so draw.cpp, textures.cpp and pipeline.cpp are changed in place, no line moved. That is not enough: a
  new call is one more way out, and DrawStateLockedInner and FastDrawLocked lost their profile for it (2,062 arcs for 2,061) until ShadowGatherBit was declared pure. The build
  hides it (`-Wno-coverage-mismatch`); out/t/syn3.py (renderer files) and out/t/prof58.py (the 12 hot shards) compile with the warning on and the profile where GCC looks for it.
  Now: none in the renderer, and in the shards only the functions that begin with a native of ours.
- **The console's shader cache:** the 30 shaders' variants have new texts, so the console would compile them while playing (and draw with the generic ones until then). Of its
  1,006 variants 105 are of 23 of those shaders: made on the PC with the constant off and on (210) and appended to its deko3d_shaders.bin (5.3 -> 8.5 MB), no old record moved, so
  its index holds (out/t/gather58.py). The tool's own way (--list, --merge, --wc14-gather) would add 3,800 that the console never asked for.
- **The PC's uam goes by the source:** out/deko3d_tools/uam-build was of December 13, before two syncs that changed app/thirdparty/uam, and gave none of the console's variants
  byte for byte (same keys, same tag). Built again (uam-build58): 95 of 105 the same; the other ten, large generic ones, are most likely the console's one-pass compile for a
  draw that waits (fastFirstCompile). Before making a cache, compare some variants with the console's own.
- **Looked at for the stands and left:** the copies (3.7 screens a frame, 4.7 ms, and 2 ms of depth: a resolve of 1280x720 out of a 1280x736 target is copied, not handed
  over; the renderer would have to take a part of a target), and the full-screen draw that puts colour and depth back (PS 48D519BB..., 8 instructions once specialised: cheap).
  The PC's profile by shader (out/t/pcgpu.py, gpusplit.py, gpusum.py) leaves the fetch constants generic, so its order of costs is not the console's.
- **Expected:** some 8 points of a core of the ~150 of the match (workers and main), so a step to a step and a half a second more (25.3 -> 26 to 27 of 30). An estimate by the model of run 57
  (out/t/fit58.py), which was a little kind last time.
- **The movies** (the introduction, the stadium's before a match) are VP6 at 1280x720 and 30 images a second (their headers); run 57 showed the stadium's
  at 28.3. The scenes after it (teams, stands) are drawn, and there the GPU is the limit, not the CPU.
- **The way to a match on the PC:** the main menu opens on Skill Games; `46:DOWN` before the A at 48 s goes to Kick Off (out/t/capt4.py; with TU1 leave out the A at 37 s: out/t/ss/run.py). A
  first capture of these calls, by mistake, was of a practice drill: only the match's counts here.

### Run 58 on the console (2026-12-24, 20:05 to 20:13, handheld, stock clocks)

- **It hung** at 20:12:47, scoreboard 20:08, five seconds after a 30 fps cut. No crash report: sound and panel went on, no picture. First time in the runs whose profile is
  kept (rex_profile.log of runs 1 to 58, searched for it).
- **What the threads did then** (last two intervals of rex_profile.log, 0.0 fps): the frame thread (#C2F), a worker (#9AC) and a third thread (#9B0, 5 % normally) polled some
  8,500 to 9,600 times a second with 0.1 ms sleeps, all three from the same moment; the other worker and the main thread slept (0.0 and 0.1 %). Nobody computed.
  That polling is the job library's wait for a job (sub_823FE2A0 -> sub_823FA0D0 -> sub_823F6128 with 0 ms -> NtYieldExecution -> MaybeYield): in run 57's stacks
  it is where the main thread yields. The workers' sleep is sub_823FDEF0's wait for its event.
- **The cause, as understood later the same night (this section first blamed a lost wake-up):** the game's job library (guest 0x823F9000 to 0x823FF000) counts on
  what the 360's cores do beyond PowerPC's written rules, and ARM does not do it. Two holes have the shape:
  - *Jobs lost for good.* Who adds a job writes the list's old head into the job's link and then makes the job the head (sub_823FA580: a plain store, then stwcx.), with no order
    between the two. ARM may show the new head first; who takes that job reads a link that is not there yet, and the rest of the list is gone. Who waits for one of those jobs
    waits for ever: the state seen (workers asleep, the main thread waiting).
  - *A lost wake-up* (sub_823FD340 against sub_823FC5F8 and sub_823FC578: each side writes its half and then reads the other's). Real too, but a worker's sleep ends by
    itself after 1,000 ms (pool + 4052, seen in the PC's memory): a second at most, not a hang.
  The same lack of order was in a job's end (sub_823FD9B0 -> sub_823FC110), the animation's ring (sub_837B59A0, sub_837B5A78) and the motion cache's lock (sub_836CD560).
  A PC cannot show any of it: x86's locked instructions are full barriers.
- **What is proved and what is not:** the missing order is in the binary of 58 and can lead to the state seen. That this hang was this one is not proved: the stack sampler
  (`switch_profile_stacks = false`) and the stall watchdog (`banjo_stall_watch_seconds = 0`) were off. Against the natives of 58: none was computing, and they touch no lock.
  It is older than 58 (the relaxed form is the base's).
- **The match's speed: hardly changed.** By the "match speed" lines with the clock running up to 20:04: 26.2 steps a second (23 lines), and 26.0 in run 57 counted the same way
  (25 lines; 25.6 over its whole half). A step took 34.8 ms, 26.5 of them on a core (33.3 and 24.1 in 57). Two different matches; the 26 to 27 expected of the changes is not seen as a gain.
  58's match was also the heavier one (526 draws a frame for 443, 19 % more), so
  that there was no gain is not shown either. The user finds corners and high balls less slow. fps 58.7, p95 23.0 ms, p99 40.0; sound 0.25 gaps every 10 s, no block missed.
- **Before the match (teams, stands): better.** 28.4 fps on average for 25.8 in run 57, the worst 10 s 26.6 for 22.3; GPU 33.0 ms a frame for 38.4, the worst 37.2 for 44.7
  (seven and eight lines of 10 s; the cameras' order is not the same). The user finds them smoother. No new shader was compiled: the cache made on the PC held.
- **The shadows:** a close-up of a face at 20:08:53 looked odd to the user. In it the shadow is smooth, no stripes, squares or steps; there is no earlier close-up like it to compare with.
- **The natives:** speed plan, ways and replay left nothing to the generated code; the fades left 79 % ("not ready"): each result is new, and its first use
  sets up its memory (sub_837BEEE0), which the native leaves to the game. The real match's calls on the PC were not like that. It can do that step itself.

### For run 59 (written 2026-12-24, not built)

- **The job library's order** (`tools/guest_order.py`, `sdk/include/rex/ppc/guest_order.h`; off with `REX_GUEST_ORDER_OFF`): its compare-and-swaps, additions and looks at a job
  are ordered in the functions and every inlined copy (1,102 bodies, 83 sums, 20 looks at a job). Reference counts stay relaxed (atomic, no order needed). About 17,000 a second in
  run 57: 0.2 to 0.3 % of one core. `tools/tests/guest_order_test.py`.
- **The watchdog is on** (`banjo_stall_watch_seconds = 8`, `banjo_stall_watch_waits = false`: the waits' notes cost at every wait). It costs a look every 250 ms. With no frame for 8 s
  it writes every thread's place to logs/rex/banjo_profiler.log and, new (`src/wc14_stall_report.cpp`, first and third dump), the job pools, the guest call chains and the stacks.
  A stall must be seen by two looks in a row, so coming back from the HOME menu is not one. The pools: guest 0x83CE8DB0 -> object -> handles -> first word the pool; +128 the queue,
  +640 the jobs' list (linked at +40), +1024 the second one, +4000 the flags, +4096 the workers.
- **The fades' native** does the first-use step itself (it left 79 % to the generated code in run 58).
- **The sound thread** (`cpu/hot/wc14_mixer_natives.h`, `wc14_audio_natives.h`, `cpu/wc14_audio_calls.cpp`; put in by `tools/audio_natives.py`), all bit for bit: a voice's send into a bus
  (sub_83927698), a bus's reading and clearing (sub_83928410, without its lock when it is empty: 1,044 of the 1,200 reads captured), the gain (sub_83903B08), the envelope's last loop
  (in sub_83911270), the level meter (sub_83916C60), the resampler's copy, three more filters (sub_83911CE8, sub_83911E48, sub_83912388), the interpolation at any count, and the next
  voices asked for ahead. Keys `wc14_hand_audio_bus`, `_gain`, `_ahead` with the older `_comp`, `_biquad`, `_interp`. Tests: `tools/tests/audio_natives_test.py`,
  `tools/tests/mixer_natives_test.py` (4,200 sends and 1,200 reads of a real match among them). By run 57's samples they are 9 of the sound thread's 36 points: an estimate, and
  run 57's and 58's were too kind.
- **Known about the sound:** the engine is EA's EAAudioCore, always six channels to the output. 17.7 % of the channels added are exact silence and 42.4 % of the sends peak under
  1e-6. Leaving those out, or mixing in stereo (6 -> 2 channels), would not be bit for bit: only if the user wants it.
- **A trip to memory is some 250 cycles** at stock clocks (the prefetch model had 120). With that the 33 rules in the code are worth 3.4 % in the model and each new one 0.03 to 0.08 %:
  not done; the search was stopped with its rules so far in out/census/pf_250.txt.part.
- **GCC's profile and new code:** an `asm volatile` and any call that is not pure get an arc of their own in gcov's graph, so the function's profile no longer matches. The `__atomic_*`
  and `__builtin_prefetch` builtins and `[[gnu::pure]]` calls do not.

### Run 59 on the console (2026-12-25, 07:23 to 07:45, handheld, stock clocks, a whole match)

- **No hang** in some 20 minutes and nothing over 8 s for the watchdog. One match does not prove the order fix, but nothing speaks against it.
- **Match speed: no gain.** 25.5 steps a second (85 lines of 10 s with steps over 30 ms), 25.6 in 58, 24.6 in 57 by the same filter (out/t/agg59.py has the threads' part).
  A step 38.7 ms, 29.2 of them on a core. 60 fps. The match was heavier again: 662 draws a frame (524 in 58, 447 in 57); within a run draws hardly explain a step's
  length (correlation 0.12), so that is no excuse for the whole of it.
- **The sound thread: 37.2 -> 32.6 points** (the estimate was 9), the user hears it perfect; 0.24 gaps every 10 s, no block missing in the match.
- **The user's slow passes are the step's length:** the panel at the captures says 61 to 89 % (07:34:02, a crowd at the goal: 18.4 steps, 53 ms a step, 37 on a core).
  Not the picture (60 fps) nor the GPU (13 ms). Cores 0-2 are at ~291 of 300.
- **The bill:** the match some 5.9 points a step a second; fixed ~137 (frame 61, sound 32.6, render 29.9, FE 8.5, panel 3.4 and more in others). 30 steps would be ~315: ~23 too many.
- **Looked at and left out:** the frame thread's 8,500 yields a second. In run 57's samples its waiting is 0.3 points.
- **Cheap points not taken:** the panels, open the whole match (4.5 to 4.9 points measured in 56 and 57); core 3 idles 16.2 % (9 at the worst) and the FE thread (8.5) might go there under
  the decoder's priority, if nobody waits for it (not checked).

### For run 60 (built and played 2026-12-25)

- **The front end's thread on core 3 during the match** (`wc14_front_end_core3`, src/wc14_match_speed.cpp): sub_8235E180, a loop on its own clock (sub_8235A278 -> KeDelayExecutionThread:
  85 % of run 57's stacks); no other thread was seen waiting for it. 8.5 points, 10.6 at most in the match; core 3 idles 16.2 there (9 at the worst). Every second of play (a step over 17 ms on
  a core; cutscenes and menus are under 15) the match thread moves it there with all four cores in its mask, so an idle core can take it back; else its mask is 0x7 again.
  Its priority stays 0x3B, under the decoder and the stage. `wc14_front_end_core3_ab_s`: turns, measured, as run 57's. The turns' log lines are now "[wc14] <what>: ...".
- **The models' matrices** (`wc14_hand_bones`, cpu/hot/wc14_bone_natives.h): sub_82FF6B78 (1.2 points in run 57) and sub_82FF6CA0 (2.3), the frame thread. In the second one some 55 % of the samples
  stand at loads: the game's dcbt is 128 bytes ahead, half a bone's work. Now 640. tools/tests/bone_natives_test.py: 0 different in three flavours. A guess: 3.5 -> 1.5 to 2.
- **The sound mixed in stereo** (`wc14_audio_stereo`, off; the user's decision, 2026-12-25; the tag `antes-del-estereo` is the tree before it). EAAudioCore's voices are chains of modules made by
  sub_8393AC80 from a list of 12 bytes a module (+8: the channels that leave it); a match has 80, all the buses made when the game starts, so the key needs a restart. The final buses have 8 channels, most
  others 6; the output module makes them six and the Switch's fold two. `Wc14StereoVoice` (cpu/wc14_audio_calls.cpp, called at the entry by tools/audio_natives.py) gives sub_8393AC80 a copy of the
  list with 2 where `StereoPlan` (cpu/wc14_stereo_plan.h) allows it: buses whose modules treat all channels alike, and sounds from their channel changer (Rch0) on: those of 4 channels in 2, those of 1 stay 1. Left: the buses with a gain per loudspeaker (MCG0: two have the centre at 0.03; folded before it the
  PC's match was 2.5 dB louder, which is how it was found) and the plain buses of 6 made during the match, which may feed them; voices of 6 channels (speech of one channel goes through them, and its centre split in two
  reached one-channel buses 3 dB louder: found with out/t/path60.py, which follows every sound of the match through the real graph), chains with routers, panners,
  the game's matrices or mono-to-many modules, and the two buses that routers write to by number. The engine's own table (0x821E92B0) folds the rest; its surrounds get gain 0.707 as the Switch's fold has.
  Not the same as before: compressors and meters hear 2 channels, what a converted bus sends to a one-channel reverb has the centre 3 dB up and the surrounds 3 dB down, and the surrounds of the few voices of 6 that go to a
  bus the game made of 2 lose 3 dB.
  Channels handled in a block, by the PC's match: ~2,200 -> ~1,500. By run 57's functions a guess of 3 to 5 points (the 8 to 15 said before was too much).
  Tests: tools/tests/stereo_plan_test.py (37 chains; the balance, 0.0001 at most from the fold's); out/t/capt60.py plays the PC's match both ways by a debugger, out/t/cmp60.py compares the mix. Loudness of 60 s of match, left: six channels -32.1 and -30.5 dB,
  the last rule -32.6, the two wrong ones -29.4 and -29.5; the menu within 0.2 dB in all. One run of the last rule: not heard by anyone yet, nor its cost measured on the console.
- **Looked at and left:** RexSiteFind (2.1 points, 71 % at one load) waits for the game's own vtable reads; sub_835B4960 and its family (8.5) are flat, no loop, no hot place;
  sub_836174E0 (1.7) follows pointers; the guest's memcpy (2.1).
- **Another PGO session:** only the functions with natives have lost their profile (the shards' own warnings), and those are straight vector code. A guess: a point at most, for an instrumented build,
  a slow session and a second build. Better once, last, when no native is to come; and with a second half and the minigames in it.
- **The sum:** ~23 points too many in run 59; panels closed 4.5 to 4.9, front end 8.5, bones 1.5 to 2: 27 to 28 steps a second. With the stereo mix (3 to 5) some 28 to 29.

### Run 60 on the console (2026-12-25, 19:41 to 20:06, handheld, stock clocks, a whole match, panels closed)

- **Match speed: 25.8 -> 27.7 steps a second** (the 10 s lines whose half's clock runs, 92 and 98 of them: out/t/ms60.py), as the sum said without the stereo mix (27 to 28). A step 36.8 -> 32.6 ms,
  27.9 -> 25.5 on a core. 60 fps, no hang, no block of sound missing.
- **The stereo mix never came on:** "BaseHeap::Protect failed due to uncommitted page". The guest heap has the image's pages at 0x821E0000 as not committed on the console (why was not looked for: the image is
  read and written all the same). The PC's matches wrote the table by a debugger, so nothing had tried this path. Fixed (rex::memory::Protect, the host's own permission), compiled, NOT seen on the console.
- **The dips left** (seconds of 18 to 22 steps): the slowest quarter of the 10 s lines against the fastest (out/t/win60.py): sound thread 36.6 / 31.0, XMA decoder 19.3 / 16.4, frame thread 54.4 / 52.5. The workers
  and the match thread get LESS (140.9 / 150.4: the step waits for a core). Cores 0-2 at ~290 of 300. So the sound is what grows in the dips.
- **The user: moments where the commentators could have spoken and did not.** Not the stereo mix (off) and not lost blocks. Not explained: the slow reads' warnings (300) are spent before the kick-off. New lines
  "[io] commentary: N s without a read" and "a read took" (xboxkrnl_io.cpp) for the next run.

### For run 61 (built 2026-12-25, not played)

- **The front end's thread really on core 3** (src/wc14_match_speed.cpp). In run 60 its mask was 0xF with core 3 preferred. Core 3's idle time went from 16.2 to 13.8 only, and the thread takes 10.4: if the system's part of
  the core stayed the same, some 7 points stayed on cores 0-2 (Katamari's draw thread had done the same). Now its mask is 0x8 during the match; after a second with core 3 under 2 % idle, 0xF for five
  seconds. The log counts both every 60 s. Core 3 should be left with some 7 % idle: the score's own pace is what to look at.
- **The stereo mix** can write its table now (see run 60), and **the commentary's silences** go to the log.
- **The 65 taps' filter** (sub_83905F60, its native is of run 50, banjo_hand_natives.h): it went one group at a time when out and in overlap, and the game filters in its own buffer once a block. With out at or behind in, eight at
  a time give the same (each batch reads before it writes). 43 % of the function's samples in run 57 were there: some 0.3 points. tools/tests/audio_mix_native_test.py has the case.
- **The sum:** 7 and 3 to 5 and 0.3 points at 5.9 a step: 27.7 -> 29 to 29.5 steps a second, if the estimates hold.
- **Looked at and left:** sub_8328FE28 (3.0 points on the workers, 1,166 lines without a loop or a hot place: 1 to 1.5 points for a long native); MarkedDelta (3.4, the renderer's delta, frame thread: flat);
  the replay's thread (4.8) on core 3: no room left there; `banjo_deko3d_kick_submit` off (4.7 submissions a frame, some of core 3's time): the CPU reads the crowd's resolve, a later submission could make it wait.

### Run 61 on the console (2026-12-25, 21:20 to 21:23): hung in a minigame, three minutes after the start

- **What it was:** a penalty minigame with targets. No picture after frame 4386, the music went on, nothing computed. The watchdog's dumps (logs/rex/banjo_profiler.log; out/t/stall61.py names them)
  are the same from 8 to 16 s. No match was played: nothing on the speed of 61, nor on the front end's thread or the stereo in a match (its log line says ON).
- **The cause: the game waits for itself.** Job pool 1 has one worker (guest F80000E4). Its job of recording a replay frame (sub_825A1F80) first waits for the packing of the frame before
  (sub_825A0210; job "ReplayDeltaCompress", 411CA700, number 3C8). That job was on the pool's second list, which a worker looks at only when the first is empty; the first had three jobs (two
  "EATEXT-Encode", one "RendPlayer..."). The worker took the next frame's job first, and waited for one that only it could run. The frame thread and the match waited behind it. The jobs were all on their lists:
  none was lost. The 360 has the same hole by its code; there the worker is presumably always done in time. None of 61's changes is in it.
- **Run 58's hang was very likely this one**, not the lost jobs of the section on it: the same three kinds of thread polled there, pool 1's worker (#9B0, the third of the pools' four) among them.
  The order fix of 59 stays: that hole is real, but nothing seen shows that it ever struck.
- **The fix, in run 62 (built 2026-12-25, not played)** (src/wc14_replay_wait.cpp, key `wc14_replay_wait_help`, on by itself): who waits there for over 2 ms with the job still on the second list runs that one job itself, by the library's own
  way of running a job at once. `tools/tests/replay_wait_test.py`, with the game's generated library on the PC: in run 61's state the original waits for ever, and with the fix the wait ends, the
  job runs once and the others stay where they were; 618 rounds beside a second worker, 0 wrong. The log says when it had to help.

### Run 62 on the console (2026-12-25, 22:34 to 22:53, handheld, a minigame and a whole match)

- **No hang, and the fix had to act:** twice, at 22:36:06 and 22:36:07 in the minigame, on guest thread F80000E4, pool 1's one worker, the one that hung in 61. It is the only one that can run that job, so
  without the fix the session ends there.
- **Match speed: 28.3 steps a second for 27.7 in run 60** by ms60.py's filter (85 and 98 lines). Lines of unbroken play only: 28.13 for 27.45, +0.68 (0.29 to 1.06 by resampling the lines; that leaves out how
  much two matches differ). Lines under 26 steps: 1 of 69 for 10 of 71; worst second of play 20.6 for 19.2. Draws a frame alike (447, 453). At the same core time a step the gain is 0.1 to 0.5. Less than the 29 to 29.5 expected.
- **The front end's thread** was alone on core 3 for 740 s and on the four for 40. **The stereo mix** came on; the user hears the sound well; 0.06 gaps every 10 s, 0 blocks missing.
- **The commentary:** 3 slow reads (101 ms at most), 60 stretches of over 6 s without a read (median 9 s; the longest, 48 s, before the match). Slow reads do not explain silences.
- **With rex_profile.log (given later; out/t/thr62.py, the same lines of unbroken play, 71 and 69):** the sound thread 33.6 -> 31.3 points (the stereo mix: 2.3, not 3 to 5), and in the slowest quarter 36.3 -> 31.9: it
  no longer grows in the dips. The front end's thread 10.4 -> 9.0; core 3's idle time 14.5 -> 9.6 (5.2 at least, never under 5), so some 5 points moved, not 7. The match costs the same: 5.5 points a step a second. Some 7 points
  freed on cores 0-2, and the match took 3.7 of them: the rest was not turned into steps, which agrees with the next point. (The idle time of cores 0-2 is not in the log: this is by the threads' sums.)
- **A step that ends late: most of it is made up already. (The first reading, "0.9 steps a second are lost", was wrong.)** How a step is asked for: the input thread (sub_8235E618) ticks 60 times a second by a clock
  (sub_8235A278 at its +96, mode 2: ticks missed are forgotten; mode 1 would make them all); each tick calls sub_82365960 for every pad, which writes the pads in the queues "localinput" (room for 1) and "input"
  (room for 2) and with AI_RUN_AT_30HZ asks for the step ("Gameplay::Update", sub_82365160) every second tick. The main thread holds the queue's lock for the whole step (sub_8292EF60), so a tick inside a step waits
  for its end, and the next one follows at once if its time has come: a late step starts right after the long one. Only ticks further behind are lost.
  Checked against 215 lines of play of runs 59, 60 and 62 (out/t/model63*.py): a queue that loses all that is asked for during a step would give 17 to 20 steps a second, one that keeps one on a fixed grid is 0.6 to 0.9 too
  fast for steps of 31 to 33 ms, this one is within 0.6 everywhere and closest in the slow lines.
- **Written, off by default, not built: wc14_late_step** (app/src/wc14_late_step.cpp): the clock remembers up to two ticks (one step) while a match runs. tools/tests/late_step_test.py, with the game's own clock and queue:
  steps of 33 ms with 5 of spread 28.42 -> 28.57 a second, 28 ms and 42 ms unchanged, one step at most after a stop. The model: +0.1 to +0.3 on run 62's match. Not worth a console test of its own, and
  too small to be seen in one: lines of 10 s spread by more than that.
- **So the match is slow because its steps are long.** 1 ms less a step is some +0.6 steps a second (same model). A step of 33.9 ms is 26.9 on a core and 7 waiting: that wait is the next thing to look at.

### The 7 ms a step waits (2026-12-25, runs 57 and 62's logs and a model; nothing built)

- **Measured in run 62:** 33.9 ms a step, 26.9 on a core. 2.55 ms are short sleeps of 0.11 ms (23 a step) in the game's wait for a job (sub_823FE2A0: it runs other jobs meanwhile, sub_823FDDF0, and with none left it
  polls). The other ~4.5 is by subtraction: no core free, and the waits for locks. Run 57's samples: 5.6 % of the time in those sleeps, 1.2 % in a semaphore, 0.3 % in locks, 17.6 % ready without a core.
- **The model** (out/t/sched62.py: sched57.py with run 62's times and the wait that helps) gives 27 to 32 sleeps, 98 to 134 yields (91 measured), steps of 33.4 to 34.1 ms, 48 to 56 % over 33 ms (46). It is some 1 step a second kind
  (28.8 to 29.2 for 28.1) and splits the time otherwise: 29 to 30 ms on a core and 1 ready. So: differences, not values.
- **Who has the core when the match is ready for it:** the frame thread half of the time or more, then the sound. Both must run.
- **What could be done** (12 runs each, two calibrations, steps a second): waking the waiter when its job ends, no polling: +0.15 and +0.34 (+-0.17), the frames as they are. The match alone on core 0 with the frame thread on 1 and 2:
  +0.08 and -0.12, nothing. The frame thread on core 2 and the sound on 1 and 2: +0.24 and +0.28, but the frames' p95 20.1 -> 21.7 and p99 21 -> 24 ms. 5 points less of jobs: +0.40 and +0.33.
- **So most of the wait is not idle time to take back:** cores 0-2 are at ~280 of 300 in the model. The way to 30 is still less work.
- **Written, off, in no build yet: `wc14_job_wake`** (app/src/wc14_job_wake.cpp): each job's end calls the SDK's RexProgressBump, which wakes the yields asleep on it. Needs `switch_yield_wake_on_progress = true` too. The 100 us stay
  as the sleep's limit. tools/tests/job_wake_test.py (the generated wait and job end, the SDK's own code): 9,399 waits, all after their job, 15 us after it on average. The gain, modelled as written (24 runs each): +0.06 and +0.13
  (+-0.18) steps a second, less than the +0.15 and +0.34 above (12 runs, ideal wake). It is for riding along, not for a test of its own. The log says "job wakes: ... ended by a job, ... by their time".

### sub_8328FE28 by hand (2026-12-25; in build 63)

- **What it is:** how a player gets to a place: which way to turn, how much of the turn is done on the way, the time it takes and the speed at the end. 3.0 points on the workers in run 57, its own code only.
- **Two ways, one of them rare:** of 4,500 calls of a real match (out/capt3, out/capt4: `run`, sub_8328F870 on the first disc) 96 % go to a place farther than the turn needs. That way is the native's (app/src/cpu/hot/wc14_run_natives.h,
  key `wc14_hand_runs`, on); turning on the spot and unusual calls are left to the generated code before anything is written. The plan of the run is still sub_82955020's native.
- **The same bits:** tools/tests/run_native_test.py, three seeds: 1.4 million calls taken, the real ones among them, 0 different. It needs the tables the game fills at its start (83CC2470, 83C9A170, 83D06C20: just below pi).
- **The gain, estimated:** llvm-mca for a Cortex-A57, the way taken: 1,287 -> 572 cycles a call (241 -> 37 stores). With the 4 % done twice in part: some 1.5 of the 3.0 points, +0.2 to +0.3 steps a second.
- **Build 63 (built 2026-12-26, not played):** this, `wc14_job_wake` with `switch_yield_wake_on_progress`, and `wc14_late_step`, all on in out/t/wc14_prueba63.toml. Expected together +0.3 to +0.7 steps a second over run 62's 28.1 to 28.3. Seen in the
  binary: the native in both copies of sub_8328FE28, the job hook at every call, the clock's hook inside the input thread. To read in its log: "match native runs (8328FE28)" (calls left: ~4 %), "job wakes:", "late steps:", "match speed".
- **The build folder does not run post_codegen (WC14_GENERATED_READY=ON):** a new hook or native must be put in app/generated by hand, or the build leaves it out without a word. For 63: `tools/match_natives.py --gen app/generated`, and
  the 8 calls `__imp__sub_823FD9B0(ctx, base)` / `__imp__sub_8235A278(ctx, base)` made `sub_...` in place (`REX_EXTERN` added on line 29 of hot/n_823FDEF0.h; no line moved). Not `direct_calls.py --redo` on a finished tree: it would
  rewrite 86 files. `tools/hooks_bypassed.py` lists the calls that go past a REX_HOOK_RAW; none may be left. New toml keys go before the first `[input_...]` section, or they are read as that section's.

### Run 63 on the console (2026-12-26, 10:27 to 10:49, handheld, stock clocks, a minigame and a whole match): no faster

No hang; the user: sound and players right, the slow stretches still there. Unbroken play: **27.2 steps a second (62: 28.1)**, with a heavier match (512 draws a frame against 447), so neither a gain nor a loss is shown.
- **What each change did:** the native of sub_8328FE28 took 90 % of 4.2 M calls a worker; the workers' jobs 28.3 -> 26.6 ms a step. `wc14_job_wake`: 82 % of the sleeps ended by a job. `wc14_late_step`: under 128 late ticks in the whole match, so the
  steps are not lost there (the estimate of +0.1 to +0.3 was wrong).
- **Main XThread is the limit:** 35.7 ms a step x 27.2 = 97 % of the time inside a step; 28.1 ms of it on a core, 7.7 waiting. Cores 0-2 are used at ~275 of 300: not full.
- **What the speed goes with** (214 ten-second stretches of runs 60, 62 and 63, each run's mean off; out/t/reg63.py): Main's own ms on a core, r -0.84, -0.66 steps a second for each ms with the rest held; the workers' jobs -0.02 a ms, the picture
  (frame + render thread) 0.01 a point; draws, GPU and fps alone: r -0.23, -0.04, -0.10. A correlation inside the runs' own range. The natives of 57 to 63 were mostly on the workers.
- **What Main does** (run 57's samples, by address and the names of the code around): the players' decisions and actions 44 %, animation (ANT) 30 %, team marking 6, effectors 5, the rest spread; no collision block stands out. Three quarters of it is code that no
  worker ever runs.
- **52 % of Main's samples are in functions without a localized copy** (workers 29, frame 28): the bulk list (425) is of 2026-12-19, never remade with the TU1 profiles; 597 functions of 40 instructions or more, 41 % of Main. But a copy is only worth 0 to 6 % of
  their cycles (llvm-mca, 30 functions alone, without profile or LTO; loads and stores -22 %; out/t/gain.py): 0.3 to 0.7 ms a step. To go with a new PGO session, which copies need anyway.
- **Core 3:** ours ~38 to 46 points, idle 8, and **50 to 55 of something else** (Horizon, its driver work for us, and the console's sysmodules; 40 in the menus; tools/wc14_core3_share.py). Reverse-NX is seen in the log. What is normal without sysmodules: not known.
- **The model set to run 63** (out/t/sched63.py, opt63b.py, 12 runs, two calibrations; it has been optimistic before): the sound thread off cores 0-2 **+1.9 to +2.2** steps a second, +1.5 to +1.7 with the front end back on 0-2; Main 2 ms less +0.65, 4 ms less +1.4; 50 images a second +1.0,
  45 +1.4; Main's serial work split among the workers 0; the workers' priority raised while Main waits 0 to +0.2.
- **So, next:** room on core 3 for part of the sound thread (30 points). Not by taking the console's sysmodules out (the user: other people's consoles have to run it too); most of that half is Horizon's anyway: banjo-nx's notes have it at ~42 % on another console.
  The user's order: the XMA decoder lighter first; core 3 with care, it is the system's; the game shares the work out by itself, moment by moment; then a new PGO.

### For run 64: a lighter sound decoder, and part of the sound to core 3 by itself (2026-12-26, built and played the same day)

- **What the decoder does with its 16.6 points** (run 57's samples): decode_frame 35 % and its transforms 18; about a quarter is what FFmpeg's calls do around each frame of 512 samples (a buffer from the pool, malloc and its locks, the side data).
- **Frames that repeat** (`banjo_xma_frame_cache`, the base's, off until now; on, 256 MB): a whole match on the PC, 13 minutes, every frame checked against a codec of its own (`_chain_verify`): **77 % answered (62 % in the first two minutes, 73 to 90 % after), 0 of
  568,320 different**. The crowd's loops. It is full after 6 minutes and drops the oldest. The console's heap keeps 778 to 827 MB free in runs 57 to 63; short of memory, the governor of the base halves it by itself.
  With 128 MB (another match of the PC, 9 minutes, its answers not checked: `_chain_verify` was off): 75 % answered, 67 % in the minutes after it fills, 80 to 92 % later. So half of it costs little.
- **The rest without the calls** (`audio_xma_direct_decode`, on): `avpriv_xmaframes_decode_direct`, at the end of wmaprodec.c (no line moved), writes into the context's own planes. tools/tests/xma_direct_test.sh, 13,079 frames of a real match (tools/wc14_xma_grab.py reads
  them from the PC's running game), the two ways apart and mixed, one frame in 23 damaged: 0 different, the same refusals. 8 to 15 % less on the PC; on the Switch, a guess: 20 to 25.
- Together, estimated and not measured there: 16.6 -> 6 to 8 points.
- **The balance** (`wc14_core_balance`, app/src/wc14_core_balance.cpp; the rule alone in wc14_core_balance_rule.h, tools/tests/core_balance_test.cpp): sub_83930700, a block of the sound (190 a second, 1.6 ms, on a thread that does nothing else), asks before each block. Up to 8
  of 16 blocks go to core 3, one part more every quarter of a second while over 6 % (and a bit) of it is idle; under 6 %, back at once by what is missing; a block there 20 ms late, or a gap in the sound within a second of one 8 ms late: all back for 5 s, then 10, 20...
  It never asks what the rest of core 3 is. Only while the match is worked out. There the thread may still run on 0 to 2 if one is idle.
- `wc14_core_balance_ab_s = 60` in out/t/wc14_prueba64.toml: a minute with it, a minute without, each half's steps a second, frames and gaps in the log ("core BALANCE, all" / "without the balance, all"); "[wc14] core balance:" has core 3's idle time and how much went there.
- **The model** (out/t/opt63b.py, 12 runs, two calibrations): 12 % of the sound on core 3 +0.6 to +0.7 steps a second, 32 % +1.2 to +1.4, 50 % +1.6 to +1.9. It was too optimistic for 63. (`snd` there is ms a block, 1.67 of it now, not a share: a first reading that 20 % was enough was wrong.)
  Keeping the sound off the match thread's core without core 3: 0.

### Run 64 on the console (2026-12-26, handheld, a whole match): the balance works, and why the stands ran slow

The user: better, the slow moments could be counted; sound good. Slow at a corner (minute 30), many players together (53), and at two close-ups of the stands (72 and 90+).

- **The balance, in turns of 60 s** (out/t/ab64.py, lines of 10 s of unbroken play inside one turn: 26 with it, 30 without): **29.52 steps a second against 28.80**, the same work a step
  (26.5 ms on a core), 1.9 ms less waiting; a shuffle of the lines gives as much 6 times in 10,000. No line with it is under 28, 16 % of those without are. It took 40 to 49 % of the sound's
  blocks, 9.6 to 12.3 points; core 3's idle time 17.2 % on average with it (9.1 the least), 20.2 without; everything back for late sound: 0 times. 0 blocks missing. The slow minute 53 was a turn without it.
  With 75 % instead of 50 core 3 would be left with 4 to 11 %: not raised.
- **The XMA decoder: 16.3 -> 6.5 points** (as estimated). 63 to 98 % of the frames answered from the cache in play, 256 MB full after 4 minutes.
- **All of run 64: 29.17** (62: 28.13, 63: 27.20, 60: 27.45, the same filter); 64 - 62 = +1.04 (95 %: 0.74 to 1.34), with alike draws (454, 447) and work a step (26.3, 26.9 ms). Lines under 28: 7 % for 45 %.
- **The close-ups of the stands ran at 8 to 12 steps a second with the match's thread at 14 % of a core: ours, not the game's.** `banjo_late_input` (the base's, on) puts the frame's first read of the
  pad off by the frame's slack, up to 80 % of a frame when the GPU is the limit. It takes the reading thread for the drawing one. Here the pads are read by the input thread (sub_8235E618), which ticks 60 times a second, forgets
  the ticks it misses and asks for a step every second tick: a sleep of 22 to 37 ms in it takes the steps away. (Sonic 4 had the same: kanelynch-nx's note in core/frame_latency.cpp.)
  - Run 57's stacks (out/t/inp57b.py): 53 % of that thread's time in the stands is that sleep, 0.9 % in play.
  - Runs 57 to 64 (out/t/late64.py): 19 lines under 24 steps with a step under 20 ms, the delay is over 3 ms in all 19; without delay such lines have 29.9. First reads on the drawing thread: 0 of 228,232.
  - The game does not slow down by itself: on the PC with the GPU held back (4 x 4 resolution, 14 to 25 fps; out/t/pcsteps64b.py) those scenes keep 30.0 steps a second.
  - **Fix: `banjo_late_input = false`** (defaults and out/t/wc14_prueba64b.toml; no build needed). Not played yet. The picture there stays at 22 to 28 fps: that is the GPU's.
- Wrong turns on the way: a divider in the input object (+180) is set once, at its making; the queues are emptied by the match's own thread, not by the drawing one.

### PGO session 65: the list of copies remade, the training build (2026-12-26)

- **The list:** 478 functions more (425 -> 903), 24.8 % of run 57's main thread: runs 53 to 57 (every thread, 5 samples or more; `tools/switch_hot_bulk.py --merge`) and run 57's main thread (2 or more; out/t/mk65.py). A copy is
  worth 0 to 6 % of its function's cycles, so this is a small gain; it goes in now because copies change the code a profile belongs to. 823FD9B0 was left out: `wc14_job_wake` hooks it.
- **The calls of a new copy:** `out/post72` was made before the list, and `tools/direct_calls.py` (step 35) had made those calls direct: 1,007 calls of 335 functions would have gone past their copies.
  `tools/direct_calls_late.py` puts them right on the saved tree. The tree of builds 58 to 64 is kept in out/gen64_tree.
- **46 of the 429 old copies came out slower the first time** (more registers written at exit; 27 better): `wc14_repeat_sites.inc` (a table for the log, since build 60) named 45 functions by their whole
  addresses, and tools/reg_liveness.py takes a function an app source names for one called from outside, with every register live. The table now holds the addresses in halves, and
  8328FE28's native is told apart (`POINTER_REASONS`). After it: 1 copy with one register more. **To check at every new tree:** out/t/skip65.py. A diagnostic must not name guest functions in whole.
- **The stamp and a half-way tree:** post_codegen.py reset renut_pch.h when a tool had changed, also on a tree saved half way, and step 82 did not find its place. Not any more with RENUT_POST_FROM.
- **The PC run (guard65b, the first tree, hand natives off, 900 s):** 782 of the 907 copies reached, 190 million calls compared, 4 differences, all in old copies: 83611810, 8361C238 and 82FC9D58 (the sign of a
  NaN: the PC's), 82FF6B78 (v0 in the guard's logged form only; the real form was equal). No new copy differed.
- **Memory:** a hot shard takes 2.4 GB and more in cc1plus: two at a time (out/t/build65.sh), the rest at six. Six of them and a PC match left 0.6 GB free.
- **CORRECTION (2026-12-26, evening): guard65b, c and d were not matches.** With TU1 the main menu is there at 37 s, so the script's `37:A` opened Skill Games: menus and the passing drill for 15 minutes. What was compared is right, but no match was
  covered. For TU1 the keys are 15, 25, 29, 33:A, `45:DOWN`, then A from 48 s (out/t/ss/run.py); without TU1 (app/out/pc) the old ones do reach the match (steps64: the clock got to 13:04). Look for the half's clock going up in "match speed".
- **The PC run on the final tree (guard65d, 900 s, nothing else running):** 795 of 907 copies reached, 233 million calls compared, 6 differences. Five are the sign of a NaN in memory: 83611810, 8361C238,
  82FC9D58, 83A54750 and one new copy, 831B1150. The sixth, 82954750, is a count at 83CC24F0 that several of the game's workers add 1 to without a lock: another thread's additions between the two passes
  (1 in guard65c, 2 here; the copy's code is build 64's).
- **The training build:** 4f6deacd, app/out/switch-pgogen/renut_sesion65.elf / .nro (192 MB, sha256 1b3b896a). fixed_ctx_check names Wc14AudioFilterCall, as it does in build 64: game code calls it.
- **The PC reset at 16:27** (blue screen 0x154; Windows logs corrected ECC errors by the thousand): 4 of 116 objects were all zeros, two of them "done" for ninja. Deleted and built again. After a reset look for
  objects with whole 4 KB blocks of zeros before going on.

- **Session 65 played (2026-12-26, handheld, 52 minutes, one whole match, no error, no hang):** 45 minutes of play at 18.2 steps a second (instrumented). One stream of 16.5 MB, merged into pgo-inplace (862 files; the
  profile of session 50 is pgo-inplace-50). Copied over FTP the file's time is 4 hours behind the console's log: the copy in out/pgo65 has it put right for `--gen-build`. Run the tools with `py -3`: plain `py`
  follows their `#!/usr/bin/env python3` to MSYS2's Python, which wrote /s/Proyectos/... into source_root.sha256 (CMake would have refused the profile; written again).
  textures.cpp, draw.cpp, queued.cpp, render_thread.cpp, wc14_match_speed.cpp: 0 functions without their profile. 99 of 907 copies never entered (pgo_cold_copies.py).
- **`banjo_late_input = false` confirmed:** in the windows with the GPU over 30 ms a frame (stands, close-ups) the match kept 28.7 steps a second (20 windows, the worst GPU ones 28.8 to 29.5); in run 64 25.0 (11 windows,
  down to 9.9 and 11.2). On this slow build.
- **For the definitive build (66):** out/t/wc14_prueba66.toml = 64b's keys and `banjo_deko3d_command_stage_priority = 43`. The user's go comes first.

- **Build 66, the definitive one (2026-12-26, not played yet):** everything built again with session 65's profile (out/t/build66.sh, 45 minutes: hot shards two at a time, the rest at four). app/out/switch-pgo-use/renut_prueba66.nro /
  .elf, 145,508,549 bytes, sha256 eeac2853; stamp 4f6deacd (only these notes changed since). The profile fits: 0 functions lost in the 12 hot shards, banjo_hot_guest, renut_recomp.76, threading_posix and xma_context
  (out/t/prof65.py). 907 of 907 copies in the program; every key of the toml is known to it.
  - fixed_ctx_check names one more than in 64: `Wc14StereoVoice calls sub_8393AC80`. It is no longer inlined there; it neither reads nor writes x27, and sub_8393AC80 is its caller: x27 passes through. Harmless.
  - Objects with 4 KB blocks of zeros: register_file.cpp and imgui_demo.cpp, the same blocks in both builds: their data, no damage.

### Run 66 on the console (2026-12-26, handheld, a whole match): 29.5 of 30, and what is left

The user: "very satisfying"; short hitches at nine moments (duels shoulder to shoulder, corners, crowds at the box). Their clock is ~6 minutes ahead of the console's; the match's clock places them. renut_002.log is the run
(renut_001* are session 65's).

- **29.51 steps a second in unbroken play** (60 lines of 10 s; 64: 29.18), lines under 29: 10 % for 29; the lowest 26.9, none like 64's 9.9 and 11.2 at the stands. No hang, no error, no slow read while playing.
- **The new profile by itself shows no gain in the steps:** against 64's lines WITH the balance (29.52, 26 lines) 66 has 29.37 (63 lines, the same filter): -0.15, chance gives as much 32 % of the time. Main's own ms a step 26.5 -> 25.9.
  What made the run better than 64 is the balance on all the time and the late input off (out/t/pgo6466.py, cmp66.py).
- **The nine moments** (out/t/why66.py) are lines where a step takes over 33 ms: the picture stays at 60 (but near corners with a cut), the GPU at 12 ms. The strongest: the corner at 29', 27.3 with a second of 21.5 and a step of 65 ms. The one at
  7' hardly shows (30.0). Two more not noted: 32' (28.0) and 76' (26.9, the lowest).
- **The 15 slowest lines against the 30 best:** a step 31.7 ms for 27.2; +2.1 ms of Main's own work and +2.3 of waiting. The workers, the frame's thread, the sound and the GPU: the same in both. The waiting grows with the work (0.32 ms a ms, r 0.69).
- **Next, no console needed:** which functions of Main grow in the steps with a duel or a crowd (the PC, samples by step, long ones against short ones); then natives for those. And the stands' copies (GPU), from PES18-NX.

### What grows in the long steps (2026-12-26, a real match on the PC, TU1)

- **The tool:** out/t/ss/stepsamp.c samples one thread from outside, about 1,000 times a second: its cycles and the whole call chain, unwound from the exe's tables. read.py names it, steps.py cuts it into steps (samples under sub_8236F1C0), clean.py
  leaves out the PC's own work, the match's changes of state and the longest 1.5 % (two or three steps in a row counted as one: every branch three times as long). 20,754 steps of play. By each function's own share it is like the console's Main
  (run 57's samples: r 0.55, 51 % shared; those are only 2,632).
- **A normal step 11.1 ms, a long one (90th to 98.5th percentile) 14.9.** Of the 3.8 more: **40 % the players' options (sub_831F7E68: 2.90 -> 4.39, +51 %)**, 13 % sub_830D54E0, 11 % sub_8327D550, 7 % sub_8327CFE0, 5 % the wait for the workers. Long
  steps come together: 71 % have another within 0.2 s.
- **It is flat:** the first 10 functions are 16 % of a long step, the first 50 36 %, 200 make 61 %. Nothing to cut out by itself, and the census of run 53 found no repeated work worth keeping.
- **What a set of natives could give:** sub_832A8FC0, 82D33FA0, 831B9478, 82F60DE8, 830B6860, 82F63E40, 831E48C0, 83A47BA0, 832B5790, 830BC4F8, 830C5A40 (none has one): 9.6 % of Main in run 57. At the 55 % that sub_8328FE28's native saved by the
  model, less for what cannot be shortened: 1.0 to 1.2 of the 26 to 28 ms, +0.3 to +0.4 steps a second. An estimate. (Not to be counted: 825AFB18 and 83808690 have theirs; the PC's guard switches 83808690's off; 8246FF58 and 823FE2A0 are waits.)
- **The PC run ended in a crash at 74':** a write to 821D0948 in sub_823FA5A0 (inside the copy of 8381ABB0), the free list's pop: run 50's ABA, which the PC build never got the fix for, and the sampler stops that thread 1,000 times a second. The
  Switch has it: tools/list_pop.py --check: 179 bodies, 0 to change; ldaxr / ldr / stxr seen in build 66's sub_8381ABB0 and sub_823FA5A0.

- **The copies against the originals in a real match (guard66c, 960 s, to about 75', hand natives off, 1 call in 256):** 850 of 900 bulk copies reached, 3.2 million calls compared, no crash, 12 differences: ten are a NaN's sign (0xff / 0x7f, the PC's only;
  four of them new copies: 83273DE0, 831B1150, 835BC1D0, 8355F1E0), two are counts that several workers add 1 to without a lock (82954750 at 83CC24F0, 82955450 at 83CC2504). This is the match check that guard65b to d were not. More guard than this
  (`--banjo_cpu_verify=true`) makes the menus three times slower and the keys miss the match. With the natives on, 15 more "differences": the volatile registers they leave out on purpose.

### PES18-NX read for what serves here (2026-12-26)

github.com/JohnJames29/PES18-NX (v0.98.0, 5744b694, GPL-3.0; the same base as this port; the user's friend pointed at it). Its docs: pes18-smooth60-ledger.md,
pes18-gpu-60.md, pes18-stable60.md, pes18-bottleneck-report.md. It reaches 59.9 fps docked at 1080 lines and 60.0 in handheld at 720, stock clocks. **Its limit was the GPU
(19 -> 14.6 ms at 1080); ours in a match is the Main thread**, so most of it does not touch the match speed. "M there" = measured on its console, not here.

- **Memory at 1600 MHz in handheld:** `wc14_handheld_ram_1600` (off; menu row; needs a restart). apm's own configuration 0x92220007 (GPU 460.8 + 1600) in place of 0x92220008
  (1331.2), which switch_apm.cpp chose on purpose. M there: 16.5 -> 14.8 ms of GPU. All our handheld runs were at 1331.2. **No gain for the CPU to expect:** the render thread
  took 4.27 / 4.48 / 4.38 / 4.28 ms a frame in runs 51, 52, 55, 56 (docked, 1600) and 4.28 / 4.28 in 53 and 57 (handheld, 1331); different matches and builds.
  **Wrong for the match's thread, by run 69 (2026-12-27, below):** docked, at equal draws a frame, its CPU per step is 7 % less than in 68 at the same 1020 MHz. To try in handheld.
- **The command stage above the audio threads:** `banjo_deko3d_command_stage_priority = 43` (0x2B; our default 0x2E is the XMA decoder's priority too). M there, inside one match:
  the stage late 16 ms or more 17 times -> 0. Here, windows with the render thread waiting 20 ms or more for the stage's last present: 57: 28, 58: 5, 59: 63, 60: 9, 62: 5, 63: 13 (up to
  160 ms in the match), 64: 3, all in its first half minute. Toml only: for the definitive build.
- **The stands' copies** (4.7 ms and 2 ms of depth out of 47 at 460 MHz: 1280x720 resolved out of 1280x736): PES had it (832 rows) and removed it. The key `ssasr_handover_pingpong` is
  here, off; alone it showed no gain there: something later forced the copy. `pes18_alias_clear_takes` (about 1.0 ms with it) and `pes18_depth_rows_handover` (1.57 ms) did it. 736 and 720 rows are 6 blocks of 128 both, so
  `pes18_row_alias_any_rows` is not needed. deko3d only: the PC cannot show it, and its emulator draws a row alias wrong. To port after the training, each behind a key.
- **The profile and the lines:** GCC finds a function by its name and line. Its tools/pgo_keep_lines.py writes `#line` marks after an edit, so files can change after the
  training. Build 64 against the profile of session 50: draw.cpp 0 of 1,224 lost, textures.cpp 0 of 349, render_thread.cpp 1 of 142 changed; xma_context.cpp and xboxkrnl_io.cpp not
  checked (time).
- **Objects older than restored files** (its 13n: a training made with another tree's game code): out/t/build65.sh touches app/generated first.
- **More copies:** its list went from 681 to 1,543 with no gain (cg3 / cg4), but it was limited by the GPU: it says little about ours.
- Not for us: the crowd merge (its shaders), the online task lock, dynamic heights, write-backs of screen images (ours are 1024x1024, 41-60 a run, at loads).

### For run 67: the slow bodies left inside the copies, and the search of animations (2026-12-26)

The user asked for the 11 functions of the match without a hand native. Read one by one with their counts (session 65) and their
cycles (run 57): on the main thread they take 3 to 13 cycles a statement, calls and waits for memory, not arithmetic. By hand they would
save next to nothing, but for one. What did turn up is that natives we already have were being walked past.

- **The angle (sub_825AFB18).** 106 copies held the original inlined, 2,835 angles a step (746 of them on the main thread), ~655 cycles
  each for the native's ~112. `AngleOf` (cpu/wc14_match_calls.cpp) is the same angle as a function of its two numbers, out of line and
  `[[gnu::const]]`; `heading::Whole` in it does the original's operations for every input. 2,540 a step now go to it. By the model
  ~0.4 ms a step of the main thread and ~1 ms of the workers. `step_natives_test.py`: ~8.8 million directions a flavour, 0 different.
- **The sound's gain and meter (sub_83903B08, sub_83916C60)**, inlined in 6 copies: 762 and 179 a step, ~670,000 statements. The copies now
  call the function, which asks its native. The memory copy (sub_8246BA20) also has its native at its own door; the copies that hold it
  keep the original (below).
- **sub_82F63E40, which animations fit what a player wants** (cpu/hot/wc14_move_natives.h, key `wc14_hand_moves`): 77 searches a step, 1.4
  points of a core. Rows of 16 bytes for 16 animations; a block nothing of which fits any more is left there (one in five after the
  flags). `move_native_test.py`: 1,200 searches of a real match, those changed and invented ones, 480,000 in all, 0 different; 1,944 ->
  820 cycles on the PC.
- **How they are placed:** `tools/match_natives.py`, INNER: `WC14_INNER(...)` after the prologue of the inlined body, a call and a return on
  the Switch's build, nothing on the PC. No line moves. `tools/inner_check.py`: 357 calls in 126 copies, no register that the body wrote
  is read after one of them.
- **The profile:** taking a body out changes the graph of the copy and GCC drops its counts. `tools/pgo_port.py` walks the old and the new
  graph side by side and carries them over: 102 functions. 26 copies whose graph does not match are in KEPT and hold the original as before
  (295 angles a step, the memory copies of the voices' loop); sub_831E48C0 keeps the two steps of the reciprocal root, or the compiler
  folds a division elsewhere in it (TWO_STEPS). Only sub_83916F28 (28 statements around the meter), sub_82F63E40 and sub_8246BA20 (a
  native in front now) lose their counts. sub_83903B08 was hardly ever entered by its own door in the training: its counts are raised to
  762 calls a step (`--often`). The notes of both graphs must be made with the build's own options, RENUT_RSQRT_ONE_STEP too. The result
  is `pgo-inplace-67` (not in git, like the others); `pgo-inplace` is as it was. The compiler accepts it in the 12 shards.
- **Also:** one step of Newton for the reciprocal root (`RENUT_RSQRT_ONE_STEP`; nearer the console's own values: 92.7 % the same bits for
  91.5 %), and the census call that every repeated block made with the census off (~356,000 a second) is gone.
- **On the PC (TU1, a real match to the 9th minute, no guard):** 30.1 steps of 30, no crash, 300,000 searches in the native and one left to the
  original. The guard of the PC switches sub_82F63E40 off for r4, a register its callers do not read. The calls inside the copies are the
  Switch's only: run 67 is their first. Built 2026-12-27 (pgo-inplace-67, 144,967,877 bytes); played the same day, below.

### Run 67 on the console (2026-12-27, handheld, 23 minutes): 29.3 of 30, and the short cuts in the sound

29.31 steps a second of 30 and 59.5 fps, in a heavier match than run 66's (29.51). The user: a good deal better again. Six moments of slight
slowness, and short cuts in the sound: 37 silent gaps (79 blocks) in 134 windows of the profile, for run 66's 4.

- **What fills cores 0 to 2 while the main thread waits.** The match's jobs were traced on the PC (`WC14_JOB_TRACE=<file>:<second>`,
  wc14_job_trace.cpp; 8,630 steps): 178 to 210 jobs a step, the median 3 us, the mean 90. On the PC the main thread waits for them 0.5 ms a
  step; on the console 5.3. A model that replays those steps on three cores gives the console's own numbers (29.5 and 28.8 steps; 5.1 ms
  of wait), so nothing is wrong with how it waits: the workers have no core. In the model none of these helps: the workers raised while the main
  thread waits, a look before they sleep, the main thread spinning first, workers tied to a core. Only work taken off the three cores does: a
  quarter of the sound +0.4 steps a second, half of it +0.7.
- **The short cuts are ours, since build 66** (wrong for the gaps: see run 68, below)**.** XAudio's two mixer threads (8396BE50, 8396BEB0) take three waits a round, 187.5 rounds a second:
  the profile's "woken by signal" should read 562.5. It falls short when a round is lost, that is, when the mixer was not done 5.3 ms
  later, and the callback then hands over an empty block. Rounds lost in a window of 10 s of the match (the system's own load on core 3 in
  brackets):

  | Builds | Render command stage | Rounds lost | Silent blocks |
  |---|---|---|---|
  | 57 to 64 | 0x2E, behind the mixers (0x2D) | 1.0 to 1.8 (51 to 54 %; 1.5 at 60 to 70 %) | 0.01 to 0.8 |
  | 66 | 0x2B, ahead of them | 2.3 (54 %) | 0.04 |
  | 67 | 0x2B, ahead of them | 6.4 (63 %; 6.6 at 60 to 70 %) | 0.9 |

  With the stage behind, the system's load made no difference; with it ahead, both together do. Discarded: the game's own sound thread (a block
  takes it 1.3 ms, the same with and without gaps), the disk (no request without data), the decoder's longest waits (as long in run 66).
- **Not a cause: the frame limiters.** The model asked for their last stretch to be shorter, taken to be 400 us. It is 100 already at a raised
  priority (~155 yields a wait, both limiters): nothing to gain there. `renut_limiter_spin_hint` belongs to a file this port does not build.

### Build 68: the sound ahead of the image again, fewer idle looks, and a Switch's buttons

- **Priorities (toml):** Audio Worker and both mixers at 0x2A, the output thread's: none of the four takes the core from another in the middle of a
  mix, and the stage (0x2B) and most of the system's load are behind them. They are 4 points of core 3 in all.
- **`banjo_deko3d_command_stage_poll_rest_us` = 400 (0: as before):** the stage looked for work ~2,900 times a second. After 400 us with none it
  sleeps until the next hand-over; one wake a rest. What it frees on core 3 goes to the sound's share (wc14_core_balance).
- **`thread_alertable_slice_ms` 8 -> 50:** 18 threads of the game that wait alertable for ever woke every 8 ms to look for a callback, 2,265 times a
  second, on cores 0 to 2 (~0.1 % of a core each). A callback wakes the wait by itself (the flag is set before the notify, under the
  condition's mutex); the look is a net.
- **The Switch's buttons** (`wc14_switch_buttons`; wc14_button_art.cpp, `tools/wc14_button_art.py`; after JohnJames29's NX Controller Integration
  Guide): 53 pictures of the prompts, the pad of the side selection and the pads of the settings, drawn over the user's own copy of the game and
  written into each texture as it is loaded (sub_836DB1E0). The table `app/src/wc14_button_art.inc` is made from the game's files, so it is not in
  git; without it the disc's pictures stay. A B X Y keep their letters, where the guide goes by position: the user's choice
  (`input_xbox_layout = false`, 2026-12-07), and the prompts say the letter that is pressed.
- **Classic by place in the match** (1.0.1, 2026-12-27, asked for by two players of 1.0.0; `wc14_classic_switch`, wc14_classic_layout.cpp): the menus
  stay by letter, and only the Classic layout changes: B passes, A shoots, Y crosses, X through ball, and defence likewise. A profile keeps seven
  layouts of 21 words (action -> button) from +9200; sub_83068C10 hands them out and the prompts are asked for by action, so they follow. The
  saved profile keeps the game's own table (sub_83072F78). With `input_xbox_layout = true` Classic is the game's and the A B X Y pictures go
  by place. Played on the PC (`classic101`): the drills' texts, Basic Controls and the pad's screens (attack and defence) say the new buttons;
  in the penalties drill B did nothing twice and A took the penalty; the menus kept A / B; the five profiles in the save hold the game's table.
  Build 74 (1.0.1) on the console, 2026-12-27 21:28-21:30, a short match: the user says it works; no error in the log (`warn`, so the speed was
  not measured).
- **What can be skipped before a match** (same run, + once a second): the stadium film (VP6, 255 pictures, 8.5 s) played whole; then the loading
  drill, which says PRESS START when the match is ready; the walk-in was cut within about 3 s of that press. Presses before the walk-in is in its
  state 2 (sub_826DB938) are lost, as in the game.
- **The console's controllers screen:** a row of the port's menu, "Controllers", and by itself the first time the side selection opens on a
  television or a table (`wc14_controllers_on_sides`). Not from L+R+ZR any more, which a match uses at once (`input_lr_zr_controllers`).
  The press that closes it does not reach the game.
- **Checked on the PC:** the prompts in the menus, the side selection, the country selection and a skill game's page; the side selection's pad is
  loaded when that screen opens, not before. **Not checked on hardware:** the controllers screen, single Joy-Con, a second player.
- **The rest of the stage** cannot run in a match on the PC (no such stage there): `tools/tests/stage_rest_test.py` takes the wait and the hand-over out
  of the source and runs them between two threads, 28,000 wakes in 287,000 hand-overs, none lost and all in order.
- **Built 2026-12-27** on 67's folder and profile (145,291,461 bytes, sha1 f7f0ebe3; `out/t/wc14_prueba68.toml`); not played yet. What to look at: "woken by
  signal" near 562 and the silent gaps near 0 in the match, the naps of "renut stage" well under 2,900 a second, the poll-slice wakes near 360.
- **Left out:** `input_switch_pairing_plan` (in handheld mode it would make a Pro Controller player 2); "PRESS START" on the title (a text).

### Run 68 on the console (2026-12-27, handheld, 22 minutes): the mixer keeps its rounds, the silent gaps stay

No errors, no hang. 29.54 steps a second and 59.6 fps; at the same number of draws a frame it is run 66's and 67's (400 to 480 draws: 29.60 in 66,
29.56 in 68; 480 to 560: 29.01, 29.38, 29.27). No gain in speed shown.

- **What the priorities did:** rounds lost by XAudio's mixers in 10 s of match 6.4 -> 0.2, the lowest of any run.
- **What they did not:** 27 silent gaps (49 blocks) in 129 windows, for 67's 37 (79, of which 33 in one window) and 66's 4. Windows of the match with a gap:
  24 % in 67, 26 % in 68. So the lost rounds were real but **not the cause of the gaps: "The short cuts are ours, since build 66", above, is wrong as
  the explanation of them.**
- **Discarded with runs 57 to 68** (out/t/gapcause68b.py, gapio.py, gapscene.py, gapfeat68.py): the decoder's rescues by the locking thread (runs 59 to 63 have
  2,400 to 3,000 a window and fewer gaps), slow reads of the card (fewer in the windows with a gap), scene changes, the commentary's pauses. No number of the
  profile tells a window with a gap from one without in both runs; core 3's idle time does a little (9.9 against 14.1 % in 68). The PC's mix has no
  silent block in 60 s of match (out/t/pcmute.py), so the game does not make them by itself.
- **A gap in the count is not always one that is heard:** run 59 had 28 and the user heard the sound as perfect.
- **What is missing:** the moment. The counter only adds up; windows of 10 s hide one stall of some 50 ms. Next, if the user hears them: at a gap's first
  silent block, log the time and the last blocks of the game's sound thread (start, end, core), the mixers' last rounds and what the decoder was at.
- **The stage's rest costs the render thread:** at 450 draws 4.61 ms a frame for 3.69 (66) and 3.89 (67), 24.0 % of a core at 444 draws for 22.1 % at 452; it wakes
  the stage on cores 0 to 2, where there is no room, to save 1.9 points on core 3. `banjo_deko3d_command_stage_poll_rest_us` back to 0 in the next toml (no
  build). Likely, not proven: the user also chose the MAKO filter in the menu (a scaler; the image is 1:1 in handheld mode, GPU 11.8 ms as before).
- Naps of the stage 2,907 -> 479 a second, looks of the idle game threads 1,920 -> 762 (360 expected).
- The Switch's button pictures loaded; the controllers screen was not opened (handheld), so it stays unchecked, as does a second player.

### Build 68 docked (2026-12-27): it closes at the side selection, twice out of twice

`std::terminate: std::system_error: Function not implemented`, right after "[wc14] controllers screen asked for (side selection)"
(crash 0xD159; renut_003.log and renut_004.log, `68\dock` in the user's pictures folder). `Wc14OpenControllers` made a std::thread and detached
it: on the Switch `std::thread::detach()` throws ENOSYS and nothing catches it. On the PC it works, so the PC run did not show it, and in handheld mode the screen does
not open by itself, so run 68 did not either. The menu's row "Controllers" goes the same way and would close it too. banjo_hot_guest.cpp and
nfsmw_nativo_sistema.cpp already said so in a comment.

- **With no build:** `wc14_controllers_on_sides = false` (out/t/wc14_prueba68b.toml, with the stage's rest back to 0), and the row not to be used.
- **Fixed for 69:** no thread. The request leaves its time; the limiter of the game's input thread (sub_82359A38, some 190 calls a second on
  every screen) asks the SDK for the screen when it comes, and the SDK queues it to the UI thread, as L+R+ZR always did.
  PC run: asked for at 06:50:59.100, opening at 06:51:00.000, the match goes on. Not built for the Switch yet (the two files alone compile).
- **Never seen on the user's console:** no log of any run has "controller applet:", L+R+ZR included. So in 69's toml the automatic opening stays off, and
  the first try is the menu's row, docked; on by default only after that.
- The other `detach()`s: banjo_hot_guest.cpp's is the PC's alone; audio_system.cpp's belongs to `audio_callback_trace` (0).

### For run 69: the sound watch, where each short silence comes from (2026-12-27)

The user does not remember hearing cuts in run 68 and wants them measured, twice over. `wc14_sound_watch` (app/src/wc14_sound_watch.cpp; off by default, on in
69's toml; reads only) looks at the sound in two places at once and joins them at the moment of a silence.

- **The way of the sound (TU1's addresses).** sub_83930700 mixes a block of 256 samples; its output module "Dac0" (sub_83932680; 839324D0 on the disc) leaves six
  channels interleaved at +404 and 256 at +420. sub_83910A50 copies it to a ring of XAudio's buffers (+408, +272 of them, the next at +268, their states at
  +280: 0 free, 1 filled, 2 handed over), sub_83910AD0 hands it over. XAudio's mixers play them and call SubmitFrame.
- **The game puts silence by itself:** sub_8393EBA0, the sound thread's loop, clears the ring's block and hands it over when a mix left +420 at 0. Seen in the code, not
  yet in a run.
- **Measure one:** every block as the game made it, around sub_83930700 (the hook is the core balance's). **Measure two:** every frame as SubmitFrame gets it
  (`RexAudioSetFrameTap`, sdk audio_system.cpp). A run of 1 to 48 silent frames is told as MIXED, PUT, DRY or AFTER, with the last 150 ms of the game's blocks: the queue's
  lowest, the longest from one block to the next (waiting, working, on a core and which), the voices, the decoder's answers over 5 ms. A line a minute with both counts.
- **Tested on the PC** by making silences (`wc14_sound_watch_test`: one of each kind in turn, every 6 s): 8 of 8 told right.
- **A normal match on the PC with it on:** none told; both measures give the same count (3,368 silent of 11,254 in the first minute, the start-up; 0 after it), 30.1 steps a second.
- `out/t/wc14_prueba69.toml` (from the console's own, with the user's MAKO filter): `wc14_sound_watch = true`, `wc14_controllers_on_sides = false`,
  `banjo_deko3d_command_stage_poll_rest_us = 0`. Not built: the changed files alone compile for the Switch.

### Run 69 on the console (2026-12-27, docked, 20 minutes): no crash, the match at full speed, one silence before the match

Same filter as before (continuous play, `out/t/cmp69.py`): 66 = 29.51 steps/s, 68 = 29.54, **69 docked = 29.96** of 30; none of its 65 windows under 29 (68: 9 of 64). Steps over 33 ms 8 % (22 %), a step
26.7 ms (29.6), the thread's own CPU 23.3 (25.1). fps 59.7. 66 and 68 were handheld: docked the memory runs at 1600 MHz (1331) and the GPU at 768 (460.8), the CPU at 1020 in both, so the gain
is most likely the dock's, not the build's; handheld 69 has not been measured. The user put MSAA at 2x in the menu: the GPU's frame 9.6 ms.
- At equal draws a frame (68 -> 69), Main's CPU per step: under 420 draws 24.6 -> 22.9 ms, 420-450 25.0 -> 23.7, 450-480 25.3 -> 23.5, over 480 25.8 -> 23.0 (whole: 25.11 +- 0.18 -> 23.34 +- 0.17; 66:
  25.57 +- 0.19). So not a lighter match. The CPU clock is the same; what the dock changes for this thread is the memory (and a GPU that holds it for less time). Handheld can have that memory:
  `wc14_handheld_ram_1600`, the console's own mode, in the menu as "Memoria rápida en portátil", never played with. To measure in run 70, against 68's handheld 29.54.
- The side selection passed (68 closed there, docked, twice). The controllers screen (menu -> "Mandos") was not opened: still untried on the console.
- Silences: the profiler counts 0 (68: 27, 67: 37). The sound watch, the second count: one, 14 ms, 07:42:27, DRY (the queue empty, 47 ms between two blocks) while the match loaded; none in play.
  Why the others are gone is not known: the build changed nothing there but the watch. Dock or build: only a handheld run of 69 tells.
- Two more short docked sessions of 69 the same day (08:05, 5 minutes, a second player on a single Joy-Con; 08:12, 3 minutes; `FWC 14/69b`): the side selection passed again both times, no error, the match at
  about 30 steps/s, one silence of 6 ms.
- What is left slow: 07:58:35 (28.6 steps/s, slowest second 23.1, the half's clock 35:38) and two at the match's load.

### Run 70 on the console (2026-12-27, handheld, `FWC 14/70`): the faster memory brings the match to full speed
- Same build, same evening, same draws a frame (627 / 632): `renut_009.log` without `wc14_handheld_ram_1600`, `renut_011.log` with it (rex_stderr: "SET 0x92220007 ... memory 1600.0 MHz"), `out/t/cmp70.py`:
  steps/s 28.91 +- 0.18 -> **29.84 +- 0.09**; windows under 29: 8 of 17 -> 1 of 25; Main's CPU a step 27.14 -> 23.87 ms (-12 %); steps over 33 ms 41 % -> 11 %; fps 59.5 -> 60.0; GPU 14.3 -> 13.1 ms.
  Short silences told by the sound watch: 6 (16 ms at most) -> 0. No error, no crash in either. What it costs in battery was not measured.
- Unlocks: all six on from the menu tab (it draws, 6 settings written); a final Argentina - Brazil at the Maracana was played (capture 09:14). No line of the celebrations' hook: not tried yet.
- Session 69b with four controllers (left and right Joy-Con sideways, two Pro Controllers): all four recognised, in order, two a side. No crash.

### Who skips the walk-in (2026-12-27)
- `sub_826DB938` looks at two buttons of each of the four pads (their numbers in the pad's block: 29, from `sub_82B84BA0`, and 38); offline ONE press by any pad skips. The vote (`SkipNISVoteEvent`) is
  only sent with the flag 132 set (online). It only listens while the scene is in its state 2 (or [768] == 4), so an early press is lost.
- PC, one pad: A during the players' close-up -> the kick-off in under a second. Start: the scenes also changed after it, but whether by it or by themselves was not told apart. Which of 29 / 38 is Start: not known.
- Console, length of the scene: 123 s with four pads (69b, not skipped), 4 s in the next session with one Pro Controller, 29-125 s in others.

### The gamer profile's question (2026-12-27)
- "Debes iniciar sesion con un perfil de jugador" comes when Start on the title is pressed on a controller that is not player 1: only user 0 was signed in. Reproduced on the PC (`input_script_p2`).
- `xam_all_users_signed_in` (tekken6-nx 1.0.1, port 808, in the base but off) is on in `wc14_switch_defaults.toml` from the next build: the PC goes to the main menu, and the side select shows the four pads.
  A whole match with four pads and the key on was not played: the PC froze (corrected memory errors, WHEA 47, 45 s before).

### Name, title and icon (2026-12-27, the user's choice)
- Title under the icon: `RENUT_GAME_TITLE` = "2014 FIFA World Cup Brazil"; icon: `tools/switch/icon/brazuca_icon.jpg` (256x256, from the user's `icon.jpg`). In the next build.
- **The project is `brazuca-nx` from now on** (as jabulani-nx for 2010), on GitHub too; nothing has been published. Changed: `brazuca.toml` (`renut_app.h` PlayerConfigPath: a folder with only `wc14.toml` gets it
  copied once, the old file stays; tried on the PC in four cases), `REX_SWITCH_TOML_NAME`, `REX_SWITCH_FALLBACK_EXE` = `/switch/brazuca-nx/brazuca-nx.nro`, the build stamp, `tools/package_switch.ps1`,
  `dist/switch/brazuca-nx`, the README (the base's is `docs/base-readme.md`). Kept: the `wc14_*` keys and sources, and this PC's folder (the build cache holds its path).
- Everything else is found beside the NRO, so the SD's folder can be renamed and keeps its saves. The forwarder holds the old path: it has to be made again.

### What a new player gets (2026-12-27, for the release)
- 35 settings that the runs settled were only in the test console's toml: a fresh install had none of them (no hand-written natives, no sound thread priorities, no job wake, and the texture dump on: `wc14_writeback_dump`'s
  own default is 16). They are in `app/wc14_switch_defaults.toml` now. What still differs from the user's own file is choice or test only: MSAA, stereo, the MAKO filter, unlocks, logs, the sound watch.
- `wc14_handheld_ram_1600` on by default (run 70). Started docked, the same profile is now asked for the handheld mode too (`switch_apm.cpp`; apm keeps one configuration a mode): before, a game started docked and then undocked
  stayed at GPU 307.2 / memory 1331.2. Not tried on the console yet: look for "asked for the handheld mode -> 0x0" in rex_stderr.log.
- `app/wc14_switch.toml` (the player's first file) says `frame_cap = "Auto"`. Its `user_language = 1` did nothing (`language`, default "System", the console's own, goes first): replaced by `language` after build 71.

### Build 72 = 1.0.0 (2026-12-27 11:44, c3492979, sha1 6e34db27): the log row, version 1.0.0
- The PC restarted at 11:09 (Kernel-Power 41) in the link; nothing else was lost (`out/t/zerocheck.py` looks for emptied or zeroed files) and the link was run again: 29 minutes, **no corrected memory error**.
- Against 71 function by function: 282,052 equal, 2,072 different (963 of the game's `__imp__` ones), many more than 70 -> 71 (57). Read (`out/t/fndis.py`, `out/t/fncause.py`): other registers, constants at other offsets, small functions
  inlined or not (829A2xxx-829A4xxx), tails repeated or not; 789 of the 963 call exactly the same functions, 951 have the same float arithmetic, the rest one or two instructions of a repeated tail. The linker's own choices over the
  whole program, not damage.
- The package was made from it with the installer's own code (USA disc + TU1): 85 files, 6,263,082,405 bytes, each equal to the disc's, the update's and the build's. Left on the user's desktop to try a clean install.

**72 on the console, a clean install (2026-12-27, 12:17 to 12:46, docked, one run; the user):** the folder the installer makes, the
old one renamed. It wrote its toml, index, saves (Settings, Tournament) and logs; no error, no hang, no crash. Log at `warn`, so no
match speed: only the `[flash]` lines give frames and time (53.4 fps over 11 min of a match, its 30 fps scenes included). 8 frames
over 100 ms in 83,000; two of about 1 s (1,074 at frame 19,038; 1,004 at 82,645), more than ever before. In 71 the ones of 308 and
512 ms were an undock and a dock (the full log says so); whether these are the same, or HOME, is not known. The user's own choices in
it: MSAA 2x, MAKO. 9 shaders and about 98 pipelines were made on the way (`out/t/ftp72`): **before publishing, take the console's
three shader files again for the release** (after one more start, so the index covers them). The Squads / Assets were not in that
folder yet (added to it at 12:25, after the copy): the first start of a clean install with them is still to be seen.

**72 again, log at info, with the Squads / Assets (2026-12-27, 12:59 to 13:21, docked, a whole match; `FWC 14/72b`):** the game listed
and opened both packages at 12:59:47. No error, no hang; the frames over 100 ms are three (178 at most) and none of a second: the two
pauses of the run before did not come back, and there was no dock change in this one.
- **Match speed** (`out/t/cmp72.py`, the same filter; 69 was docked too): **29.74 +- 0.06 steps/s, 69 = 29.96 +- 0.03.** Windows under 29: 5
  of 58 for 0 of 65; steps over 33 ms 16 % for 8. Main's own work a step 24.4 ms for 23.3, its wait for a core 4.1 for 3.3. Frames, draws and GPU the same.
- **The user's slow stretch at 89' ("a low pass across the goal area")**: 13:20:06 to 13:20:16, the worst of the match: 28.5, its slowest second 21.3, a step 32.2 ms (26.7 of work), the
  picture at 60. (Their clock is 6 minutes ahead of the console's: 1:27 is 13:21.)
- **A clean install has the stereo mix OFF, and every session from 61 to 71 had it ON** (the user's toml). With six channels a block of sound costs 1.42 ms for
  1.20, core 3 takes fewer of them (36 % for 43), and **the sound takes 17.1 points of the match's cores for 12.7; 18.8, 18.6, 20.9 and 21.3
  from 13:15 to 13:19**, the end of the match, when 69 never went over 16.5. The Switch plays two channels in any case (audout).
- How much of the slowness that is: the wait at equal work is 0.30 +- 0.12 ms longer (`out/t/slow72.py`); whether Main's extra 1.05 ms of work comes from it too (six channels
  push more out of the shared cache) or from another match is not known. The slow second at a crowd in the box is there with stereo too (69: 23.1 at 35:38), only rarer.
- Short silences by the profiler: 7 in 5 windows of 131 (13:01:37, 13:10:18, 13:12:22, 13:16:40, 13:20:59); 69: 0.
- **Decided by the user (2026-12-27): stereo on by default**, in the code for build 73 (not built): `wc14_switch_defaults.toml` and the menu row's default (with the old one "Off"
  would not have been kept). The user's console has it in its toml already, the log back at `warn`. The console's three shader files, whole, the index with all 1,234: `out/t/ftp72b`, for the release.
- **72c (2026-12-27, 13:34 to 13:59, docked, log at `warn`, stereo on, a whole match):** no error, no hang, back in the menus at the end. 5 frames over
  100 ms, the longest 272 ms, before play or around the kick-off by its place in the count (frame 9,617); 72 had 8 (two of ~1 s), 72b 3 (178 ms). No new kind of
  warning but one portrait the disc does not have (`heads\p....dds`). At `warn` the log has neither the match's speed nor the
  sound's figures: **what the stereo mix gives in a clean install is still not measured.** The user noticed no slow stretch and no cut in the sound. 3 new shaders and 16,824 bytes of pipelines at the
  end of the files: `out/t/ftp72c` (1,237 shaders, the index still at 1,234 until one more start) replaces `ftp72b` for the release.
- **Build 73 (2026-12-27 14:37, still 1.0.0): 72 plus the stereo mix on by default (2dfe61a3), nothing else.** Profile `pgo-inplace-67`, 28 minutes,
  145,392,941 bytes, sha1 3e9825d6. In the desktop folder with the shader files of 72c, and on the console (14:35 by its clock). 72c already played a whole match with stereo on, by the toml, so 73 needs no match of its own; before publishing: one start on the console
  (the index then covers the 1,237 shaders), its three files copied back, the installer's `release/` made again with this NRO.
- **73's first start (2026-12-27 14:36 to 14:37 by the console, docked, to the menus):** no error; the index covers the 1,237 shaders and the whole file. The three
  files (`out/t/ftp73`) are in the desktop folder and, with 73, in the installer's `release/`.
- **Commit numbers (2026-12-27):** the history was written again before it was published, so commits from 2026-12-13 on have new numbers. A program built
  before that names the old one: build 73's log says `78fa073901`, which is 2dfe61a3 here.

### The log in the menu, and the installer page (2026-12-27, for 1.0.0)
- The L3+R3 menu has **Log** (*Registro*): Normal (`warn`, the default) or Full (`info`), for the next start. With warn or less the profile's reports (every 10 s) are not written either. `log_keep_runs = 20`: the older runs' logs are
  deleted at the start. A player with a problem sets Full, makes it happen again and sends the `logs` folder.
- **The installer** is its own repository, `S:\Proyectos\brazuca-nx-installer` (local, not published): the disc image or folder + the title update -> `brazuca-nx.zip` with `/switch/brazuca-nx/`, in the browser. From Tekken 6's page
  (`renut_nx_ultimate_installer`'s family), with no shader step: the console's own cache goes in ready made (`deko3d_shaders.bin` + `.idx`, `pipeline_list.bin`, from build 71's console; the tags `uam110-sw8-bnx7` / `renut7-bnxglsl1`
  have to be the build's).
- It knows the four editions by the SHA-256 of `default.xex`, and each one's update by its media ID and the SHA-256 of `default.xexp`. **The test console has the USA disc (290A9ADA)**; this PC's `game` folder is En/De/It (5D31A745).
- `docs/licenses/package-licenses.txt` is the package's `LICENSES.txt`.

### Run 71 on the console (2026-12-27 10:21, `FWC 14/71`, 3 minutes, a Joy-Con pair and a Pro Controller): the dock change works
- No crash, no error of ours. Title and icon seen on sphaira's forwarder page (capture 10:19). One match, 7:35 of the half's clock: 29.8 to 30.1 steps/s, 60.0 fps; 57 in the three windows around the changes of mode.
- **Started docked, taken out at 10:24:31, put back at 10:24:45, in the match:** "asked for the handheld mode -> 0x0", then GPU 460.8 / memory 1600.0 in hand and 768 / 1600 back in the dock. 30.1 steps/s in hand.
- Short silences: 10. Five are the changes of mode (33 ms going out, 13 + 5 + 22 + 26 coming in); four within 75 ms (40 ms in all) 1.4 s after the L3+R3 menu opened, with 7-8 slow answers of the decoder; one at the match's load.
  Four menu openings in runs 69 and 70 had none (`out/t/menusil.py`): the cause of those four is not known.
- The walk-in's 30 fps scene: 22 s (123 s in 69b, where it could not be skipped; 29 in 70): it was cut short, by **Start** (the user).
- The profile's question did not come (the user). The second pad came at 10:22:25 and the game went on to the menu's film at 10:22:31.
- A whole match with four pads is dropped (the user, 2026-12-27: one person cannot move four). It is looked at if a player reports something.
- The menu took `a = ""` out of `[input_p1]`: it removes a key left at its default. As meant.
- For the next build: VERSION 1.0.0 (the user saw 0.0.1 on the NRO), and `language = "System"` in the player's first file in place of `user_language`, which did nothing.

### Build 71 (2026-12-27, 3c20115c, sha1 911ba0b4): brazuca-nx, the profile for every controller, the fast memory by default
- 33 minutes with 3 jobs. Title, icon, names and the built-in settings read back from the NRO. `out/t/brazuca_prueba71.toml` = the console's own after run 70, same 75 keys.
- **1494 corrected memory errors (WHEA 47) on the PC during the link step**, 1277 of them in one minute (09:56), none uncorrected, no reset. So the program was compared with 70's function by function
  (`out/t/fncmp.py`, addresses masked): 286,243 equal, 57 different, 38 of them the game's, all by the linker's own inlining (82BD7E60 calls 829A2F08 in place of having it inside; 69 -> 70 had 898 such).
  The one-word differences were read one by one: moved addresses, sizes and line numbers. No damaged object (58 looked at).
- On the console since 2026-12-27, by FTP with the user's go: the folder renamed `/switch/wc14-nx` -> `/switch/brazuca-nx` (all its files and saves in it), `brazuca-nx.nro` + `brazuca.toml` read back identical.
  70 stays there as `renut.nro` + `wc14.toml`; 66 to 69 too.
- To see on the console: the four pads through a whole match and no profile question; A in the walk-in; the icon and title; "[apm] ... asked for the handheld mode -> 0x0" when started docked, and the clocks once undocked;
  a goal with the celebrations' switch; the controllers screen from the menu, docked.

### Build 70 (2026-12-27, a6e5f877, sha1 c471935a): the Unlocks tab

69 plus the unlocks; the same profile (pgo-inplace-67) and generated code but the one call in renut_recomp.219.cpp; 30 minutes, five files compiled. In the linked program the four hooks are the ones called
(the celebrations' is inlined in 830DFF58). `out/t/wc14_prueba70.toml` = the console's own after run 69 (MSAA 2x, the user's) + the `wc14_unlock_*` keys, off, + `wc14_unlock_log = true`.
To do with it: handheld, two like matches, the second with "Memoria rápida en portátil" (the game started again, in handheld: apm's configuration is set once at the start); a goal with the celebrations' switch on;
the controllers screen from the menu, docked; the look of the tab.
On the console since 2026-12-27 09:07, by FTP, read back identical; 69 kept there as `renut_69.nro` + `wc14_69.toml`.

## What is locked in the game and by what (2026-12-27; app/src/wc14_unlocks.cpp, for build 70)

The user asked for options in the L3+R3 menu that open the locked things, one for each kind. TU1's addresses. Scripts: `out/t/fx.py`, `xref.py`, `db.py`, `ul_*.py`;
the PC game driven live with `out/t/ss/livego.py` + `press.py`. The menu's tab is "Desbloqueos" / "Unlocks"; keys `wc14_unlock_*`, all off, live; `wc14_unlock_log` writes each question once.

- **Match phases in the quick match** ("You must unlock this match type to play it", quicksettings.big). Seven bytes in the profile, +740..746; its constructor sub_8306C630 opens the
  first three and leaves four closed, unless the setting `UNLOCK_ALL_PRES_LEVELS` is on. sub_827B3E60 opens one by the match's type: 5 -> 743, 4 -> 744, 3 -> 745, 1 -> 746
  (round of 16, quarter, semi, final). The menu's list takes them in sub_827AFA28: hooked. Seen on the PC: four padlocks off, none on; a final played with it.
- **The EAS FC catalogue.** One class answers (vtable 820501DC): +16 makes the key, +24 is sub_826338E0: hooked. Key kind 1 (a catalogue number, `powid`) -> sub_826336A0 asks the
  online service and says no without it. Kind 2 (type, id) -> sub_826333B0, a table of 153 at 8204F5E8 against bits of the profile (hair, boots, traits of the created player): the
  118 the created player's screens ask for are open already.
  - 33 kits by number, 24 of them classic (11 teams). Seen: Brazil's classic kits, padlock off, none on; chosen and played.
  - Three of those numbers are whole teams, by their kit's (611, 612, 621): Kick Off's region World Teams, Adidas All-Star, Adidas Next Gen, Classic XI. Seen: a padlock on each
    with the switch off, none on, and Adidas All-Star taken to the kits.
  - 8 balls (92 to 99; numbers 613 to 620). Game Settings -> Match -> Ball (sub_82772388) leaves out the ones not owned. Seen: seven asked for and open with the switch, the 2006 one
    in the list and drawn. The eighth (92, number 620) is marked `isembargoed`: not in the list.
  - 23 boots: `isembargoed` too, the list of boots leaves them out before asking. No switch.
- **The six country campaigns of Story of Qualifying** ("EA SPORTS Extras"; 600 England, 601 France, 602 Italy, 603 Germany, 604 Spain, 605 USA; data/challenges in data3.big) ask the online
  service in sub_82E7BFA8, not through the class: hooked. Seen: all six open, France's first match reached. Their scenarios open one after another (data/challenges/locked.csv): left so.
- **Goal celebrations:** sub_8307F1D0 (hooked) says yes to a celebration without a number, to the 28 numbers of the match's settings (+536; they start empty, sub_8258A9B8, and the catalogue
  filled them) and to the created player's own. The game's setting `UNLOCK_ALL_UCC` does the same as the switch. Only asked in a match, after a goal: not seen in a run.
- **Not on the disc:** Story of Finals (its scenarios were downloaded every match day; `NUMBER_OF_DOWNLOADED_SCENARIOS`). The "Assets" DLC is 64 KB with no file names in it.
- **A hook on a function that is called directly does not run** until the next codegen: tools/direct_calls.py turned those calls into `__imp__sub_X`. For sub_8307F1D0 its one call was put
  back by hand (app/generated/renut_recomp.219.cpp, in 830DFF58); the other three are called through a table or were never shortened.
- On the PC the menu needs `--banjo_renderer=renut` (the emulated one makes no dialogs) and its picture does not show there: the tab was checked by keys and by what it writes in the toml.

## The black stands: the crowd is a resolve the CPU reads

In a match the stands behind the advertising boards were black where the crowd should be. The stands are one draw
(seats, stairs and people) whose pixel shader samples a BC1 128x128 and a BC3 256x256 texture. The BC3 one is not
in the game files as such: like the kits, the game renders the crowd on the GPU into a 256x256 k_8_8_8_8 target,
resolves it (0x40000 bytes), reads the result on the CPU and compresses it into that texture. With
`readback_resolve_filter=k_8_8_8_8:0x400000` (the kits only) the CPU read zeros and the crowd came out black.

How it was found: `readback_resolve_filter=` (empty, every resolve) showed the crowd; the new cvar
`readback_resolve_log` lists each distinct (format, length) once; bisecting those in match runs left
`k_8_8_8_8:0x40000`. The default filter is now `k_8_8_8_8:0x400000,k_8_8_8_8:0x40000`
(app/wc14_switch_defaults.toml, tools/play_pc.ps1); the match stays at 57-58 swaps per second on the PC.

## The empty stands: the crowd cards cut by ssasr_oob_triangles

In matches the stands showed seats and a few loose fans (heroes, stewards, flag bearers) but none of the crowd cards. The game did everything: the crowd phases (sub_8305A4C0: 0 visibility, 1 the imposter atlas, 2 the cards, 3 the rest) ran with every gate open, and phase 2 drew 8 instanced batches a frame (vertex shader ABE8CAF0, 858-1254 indices each: a 4-vertex card, the vertex shader takes the fan from the index and its data from stream 1). The render thread got the same batches with 6 indices: `ssasr_oob_triangles` (from another port: a particle batch whose indices ran past its vertices) cut every triangle past stream 0's fetch range, so one card a batch was left. `ssasr_oob_triangles = false` (app/wc14_switch_defaults.toml) brings the crowd back (prueba 22). The wide walk-out shots are now GPU-bound (~20 fps, GPU 36-40 ms a frame); the match camera stays at ~44 fps.

How it was found: `wc14_crowd_diag` (d3d/hooks/state.cpp) logs the crowd gates and counts the draws each phase makes at the hook, with their shader pairs; frame captures miss fast-path draws, and the counts at the hook and at DrawStateLockedInner (a temporary log) disagreed: 1254 against 6.

## On the PC bench: the choppy commentary and the frame pacing (diagnosed, not fixed)

Both measured in matches on the PC on 2026-12-06, then left for the Switch (the user's call: measure them there first).

**Audio.** `tools/match_audio.ps1` (a match, `audio_dump_output_s`, then `tools/wav_silence.py`): about half the
256-sample frames the game hands the audio output in a match are all zero, alternating with frames of sound (0 % in
the menus). Not the disk, the XMA decoder (no context ran dry), thread priorities, the spacing of the callbacks
(tried: a minimum spacing, removed) or the Windows timer period (tried, removed). The game's render client callback
(8396FA30 -> 8396F810) sets its mixer thread's event, waits for that thread's done event, copies the interleaved
6-channel mix at driver+60 and submits it (XAudioSubmitRenderDriverFrame). The mixer thread (8396BC10 -> 8396D348:
a loop that mixes 0-2 frames, sub_8398DF40 says how many, then waits on three objects with a 5 ms timeout) runs in
parallel on the host: `audio_callback_trace` (with its watcher of the mix buffer) shows the buffer going to zero
0.05 ms after a callback starts and the callback copying it so. On the 360 the copy evidently ends before the mixer
touches the buffer (both on one core, most likely). Next: measure on the console (`audio_callback_trace`, the
Switch driver's `audio_gap_counter`); a fix would keep the mixer out while the callback copies (the SDK's
guest_callback_mutex_ covers the callback only).

**Frame pacing.** `gpu_log_swap_rate` now also gives, every 5 s, the frame-time distribution, the vblanks between
swaps and how regular the vblanks are. The user: jerky all the time. Measured: the pre-match and cutscenes are 30 fps
by the game's own choice (2 vblanks per swap, steadily; a PC recompilation of the game caps that to 1); in the match
mostly 1 vblank per swap, but the PC's timer vblank (graphics_system.cpp, a Sleep(1) loop) is up to ~1.4 ms late
for ~15 % of the vblanks and the image is presented without the display's vsync (frames of 15/19 ms), plus frames of
2-3 vblanks while the game streams assets after kick-off (reads of 60-370 ms from the PC's mechanical drive). On the
Switch the vblank follows the display (banjo_vblank_from_display) and the data is on the SD: measure there first.

## The two DLLs inside the NRO (2026-12-06)

The Switch has no dynamic loading, so `powdllzf.xex.dll` and `FootballCompEngzf.xex.dll` are linked into the NRO
(app/cmake/wc14_switch_modules.cmake, app/src/wc14_static_modules.cpp). Each module's objects become one relocatable
object (`ld -r`, the precompiled header's `.gch` filtered out). cmake/wc14_localize.cmake then makes every hidden
definition outside a COMDAT group local and renames the two entry points `wc14_module_<short>_Register` /
`_GetImageInfo`. `Wc14RegisterStaticModules()` (OnPreSetup, Switch only) registers them under the names
generated/module_registry.cpp gives the runtime (`renut_powdllzf_xex`, `renut_FootballCompEngzf_xex`).

Two traps on the way:
- objcopy's `--localize-hidden` also localizes COMDAT members (inline functions' static locals such as
  `rex::log::cpu()::id`). The final link keeps the main tree's group and discards the module's, and the module's code
  then names a discarded section. COMDAT members stay global; the linker folds them as for any two objects.
- The generated functions and the register helpers (`__savegprlr_*`, `__restgprlr_*`) are WEAK, so that hooks can
  replace them. Left global, the linker would keep one `__restgprlr_14` for all three trees, each tree's being at its
  own guest addresses. They are local now: the ELF has three copies at three addresses (the main tree's global).
  No module function is hooked by the app; one that is would need its hook inside the module's object.

The configure on the Switch also needed an empty `renut_codegen` target (the generated cmake names it as a dependency;
the cross build has no generator), and the post-codegen steps appended to it are PC-only.
Result: app/out/switch/renut.nro, 143.8 MB, built 2026-12-06 21:56. Not run yet: Renut's hooks are still Katamari's.

## The device layout at XDK 2.0.21250 (2026-12-06)

Renut's device offsets (d3d.h, d3d_native.h, d3d_native_state.cpp, hooks/*.cpp, render/draw.h, backend/queued.cpp)
moved from Beautiful Katamari's XDK 2.0.5632 to this game's 2.0.21250. asura-nx's XDK 2.0.20871 layout held at every
field checked against this game's code (tools/wc14_hook_map/apply_layout.py and literal_port.py did the bulk; each
inline literal was checked in the function it came from). Found here rather than taken from asura:
- FenceNoWrite 0x55B4: SetFence 8244DB48 reads `lwz r10,21940(r11)` (asura's 0x55B0 is never read here).
- Game data: global qword 0x83BC4700 (device constructor 8245A3B8), VdGlobalDevice slot 0x820008E4 (device init
  8245A950, title process; 0x820008E0 is the system one), full viewport 0x8201A838 (BeginTiling / EndTiling),
  XPhysicalAlloc's no-large-pages word 0x83C9BE84 (XPhysicalAlloc 8246FF78), HiZ owner 0x83C9A618 (surface destroy
  82449E70).
- -1 words {21968, 21972, 15340} (8245A950 / reset 8245A428) and a new empty list head at 24468 (both links at
  device + 24468) that this XDK's init builds; Renut's CreateDevice now does the same.
- No memexport: no D3D function touches the export fields 0x3650-0x3658, so BeginExport / EndExport stay unhooked and
  the kSkipExport words are 0.
- The static asserts caught two the scripts missed: the delta compare's read chunks (40 now) and draw.h's own
  declaration range (0x3118). The whole banjo_renut_gpu library compiles for the Switch.

## The Switch runs of 2026-12-07: lock forms, the empty shader table, the tail calls

- First run, a crash: the D3D lock functions take an extra unused argument at this XDK (r4); the `_unused` hook forms
  are bound (hooks/resource.cpp).
- Second run, all black: the Switch shader table was copied from the PC tree's stale one (no entries), so every draw
  had "no host shader". tools/switch_shaders.ps1 now makes the PC table again from the dump and stops unless it has one
  entry per shader (455).
- Third run: the menus drawn at 60 fps, but no players in the team select, and a crash loading the penalty test
  (guest read at 0x53DF98C0 in sub_837ED5E0, called by the animation channel loop sub_837F28C8 through the decoder
  dispatcher sub_837F2498). The decoder's bit position, its return value (`add r3,r11,r4`), had been left out as a
  dead write by tools/dead_ctx_defs.py, so the next channel read with r4 = 0x821D2B00 (a constant table's address).
  The cause: post_codegen.py had been run a second time over a processed tree, and tools/tail_calls.py, its last step,
  had no restore: the analyses read `REX_MUSTTAIL return sub_X(ctx, base);` as a call falling through to the next
  instruction. In the dispatcher the next instruction after the last decoder of each group is `mr r3,r4`, so r3 was dead
  after sub_837EBA80 and sub_837ED5E0 (the other decoders were saved by the next decoder reading r3). Fix:
  tail_calls.py --restore, run first in post_codegen.py; the tree processed again from the restored text.
- Fourth run: players drawn; kits black; after the penalty test the screen stayed black (no crash). The render
  thread spun in sub_824504B0, the XDK's wait on an occlusion query batch (sub_8244F910 fills its 32-byte blocks with
  0xFFFFFEED; the GPU's ZPASS events would overwrite them). Fix: a hook answering every issued block with 1000 samples
  passed before the wait (AnswerOcclusionBatch, d3d/hooks/state.cpp), as blur's GetData answer does.
- The kits: the game draws each kit into a 1024x1024 k_8_8_8_8 target, resolves it and compresses the resolve on the
  CPU (the crowd: 256x256; see "The black stands"). Renut kept resolves on the host, so the CPU compressed zeros.
  wc14_resolve_readback_sizes (default "1024x1024,256x256") copies such resolves back to guest memory, and a D3D fence
  completion waits for them (SettleExportsForFence). The log lists each resolve destination kind once ("[wc14] resolve
  destination kind") and the first readbacks ("[wc14] resolve readback").
- A key appended at the end of the toml falls under its last table ([input_p2]) and is not read: diagnostic keys go
  near the top.
- Fifth run: kits drawn but purple; after the skill game the frames stopped (the HUD over black, "PRESS START").
  Kits: the resolve destination was made with view_swap_red_blue (swizzle ZYXW), so guest memory holds X and Z
  exchanged; the large readback now swaps R and B for such a destination. Hang: the stall dump showed a worker
  (XT#8FB) spinning in sub_824504B0 while holding the game's global lock (sub_82F66E68 enters it, sub_82F66E78 leaves
  it), and the main thread waiting on that lock. That batch has a stride over 32: each query holds BEGIN and END
  blocks of 32 bytes and the wait checks the stride's last one, which the first answer never wrote. The answer now
  does what the reference's GPU does at each ZPD event: END blocks (the sentinel, or the stride's last block) zeroed
  with 1000 samples passed, the others zeroed.
- Sixth run (877efc72): through the skill game into the match (the batch of stride 64 answered, 2 END blocks). Kits
  coloured (navy, grey, red, yellow centre texels). Open: the pitch black under white lines and the stadium dark
  (players lit), cutscenes 21-26 fps (GPU 18-37 ms, render thread 17-26 ms), the match 43-54 fps (GPU 11 ms). No
  shader misses (so no shader_capture folder: it is made only for a missing shader). The SD toml (copied from
  katamari's) pointed banjo_shader_misses at katamari-nx: now wc14-nx. Next: a frame capture of the black pitch
  (s4ep2_frame_capture with s4ep2_capture_combo, L3 + R3; tools/frame_capture_read.py).
- Seventh run: L3 + R3 (the frame capture) crashed in S4CaptureDrawLocked: the draw record copied kDeviceAllocSize
  (0x6080) bytes of the device, but the device a draw sees is the queued snapshot of kDeviceSnapshotSize (0x3320)
  bytes; the copy ran off its buffer into unmapped memory. The record now holds the snapshot's size. Kits: the readbacks
  are right per address (10AB8000 red, 196B5000 yellow at kit select), yet Venezuela's home shirt shows yellow: a
  capture at kit select is the next step.

## datax.big and EASF (2026-12-13, tools/wc14_datax.py)

datax.big (the shaders, the renderer's Lua, the inis) is the only encrypted archive; data0-7.big are plain. Each of its
121 entries is wrapped in EASF, read out of default.xex:
- **Header, 48 bytes:** "EASF", u32 plaintext size, the 8-byte key id "datax   ", the SHA-256 of the first 32
  plaintext bytes (checked by the reader).
- **Cipher:** AES-128-CBC from byte 48, PKCS#7. The key is the game's own and is not in this repository (2026-12-27): the tool
  reads it from `out/datax.key`, which is never committed.
- **Inside:** EA chunked streams. "chunkzip" is raw deflate (shader.big, shaderboot.big); "chunklzx" is XMemCompress
  LZX with a window of 2^17 (115 inis and Lua scripts; tools/xmem_lzx.py). splash.fsh is "chunkref", not read yet.
- **Result:** `python -I tools/wc14_datax.py <game>/datax.big --out out/datax` gives 312 files in about 6 s, nested BIGs
  in `<name>.d/`.
  - shader.big holds 176 .fxo effects and shaderboot.big 15. Together they have **455 distinct Xenos shaders (154 vertex,
    301 pixel), the same 455 as out/renut_shader_dump** (the captures). The build's shader set is complete; there is
    no need for capture runs.
- **Worth reading:**
  - data/fifarna/lua: pass.lua, postfx.lua and settings.lua, plus assets/grass.lua, stadium.lua and crowd.lua (which
    textures the pitch and the crowd bind);
  - platform.ini: MSAA_MODE = 2, the render thread on processor 3, STADIUM_SIZE_MB=28;
  - rna.ini: SKIP_BOOTFLOW and SERIALIZE, commented out.

## The register diet (2026-12-13 audit)

Code generated with the options into app/generated_audit (app/audit_manifest.toml, not built), audited there:

- `tools/read_before_write.py --noreturn=839E72B0`: 10 functions read a non-volatile GPR/FPR before writing it. 7 are
  idioms whose result does not depend on the value: `xor r,r,r` (sub_82478310, sub_824786A0), `subfe r,r,r`
  (sub_8258D1D0, sub_83370380, sub_837FD508, sub_83984550) and the thread-priority hint `or r31,r13,r31` in
  sub_82366AB0 (a busy-wait on the timebase: a candidate for a host wait like Street12-NX's frame limiter).
  sub_839EACC4 reads r30 on entry (an EH piece): `share_registers` in overrides.toml. The vector findings (v14-v16,
  v29, v115-v127 partial writes) are not chased: `non_volatile_as_local_keep = ["v14-v31", "v64-v127"]`.
- `tools/non_argument_audit.py`: 178 functions pass values across calls in r11 / r12 / v32-v63 (MSVC's
  interprocedural registers, the EH funclets' frame in r12): all in `non_argument_as_local_keep`. The `--with-option`
  check on the regenerated code leaves only the setjmp sites (the generator's `env` snapshot of every register: stores
  of dead values) and 19 hand-overs of r11 into them, the same snapshot.
- `elide_lr_stores` stays off (not audited).

## The match stopped by the SD card (issue #1, 2026-12-28)

A player with a nearly full U1/A1 card: the match froze 2 to 8 s about once a half; not with `wc14_cache_drive = false`. In their watchdog dumps the
game's file thread (sub_824703C8) is inside NtWriteFile, in the file system's request, and Main waits for a job that waits for it.

- **The writer:** the replay recorder (sub_82FA3E48's class) writes every frame of a match, about 15 KB, 440 KB/s, to `cache:\replay0.bin` (1 GB, made at the
  start of the match by sub_8236A050) through a ring of 8 overlapped writes (sub_82F9FC30). NtWriteFile completes on the calling thread, so a card that
  stops for about 0.3 s fills the ring. With no `cache:` the game takes its own path for a console without a hard disk (not compared by us).
- **The fix** (`sdk/src/filesystem/write_behind.cpp`, `cache_write_behind_mb`, 32; 0 is the old way): files of `cache:` are written in memory and a thread
  takes them to the SD in blocks of 256 KB (one write instead of about 17). 32 MB are about 70 s of a stopped card. Reads see what is still in memory. If the SD
  refuses a block (full), the file goes back to direct writes and the game meets the error itself.
- **To see it:** `[cache] SLOW: the SD took N ms ... the game went on (it has waited N times)`, in the log at `warn`; slow writes of any other file are now
  `[io] SLOW: write ...`. `cache_write_test_stall_ms = 3000` makes the card stop 3 s every 20 s, on any console, with or without the fix.
- **Checked:** `tools/write_behind_test.sh` (a fake card: stops, random writes and reads against a plain copy, a full card, reopening), and PC matches with the
  stall: without the fix a write holds the game 3 s; with it, a whole half with a goal, 189 MB in 739 writes
  and 24 stops of 3 s: no wait, no error. The game never read the file there (instant replay, goal, half time): what reads it, perhaps the highlights at the end of
  the match, was not seen, so reads are checked by the test alone. The PC's emulated picture of matches is broken with and without this.
- **Not covered:** a card that stops while the game *reads* its own data still stops it.
- **On the console** (build 75, 2026-12-29, the user's own card made to stop 3 s every 20 s): a whole match and more, 394 MB in 1541 writes, 45 stops, the
  game waited 0 times, no error; 29.95 steps/s (29.93 in the 10 s windows with a stop, 29.96 in the others); no frame over 219 ms. Here the game did read the
  file, after the match: 8 reads from the SD, 2 from memory.
