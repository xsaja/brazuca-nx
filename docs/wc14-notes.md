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
| NRO name, author, version | `wc14-nx`, xsaja, 0.0.1 | the short name; the base's credits stay in README and THIRD_PARTY_NOTICES |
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

## Next

1. Code generation: `tools/codegen.ps1`, then `python tools/post_codegen.py` in full (docs/building.md section 2); the
   generator's first stops into config/renut_funcs.toml with their evidence; setjmp / longjmp by shape;
   `python tools/built_ptr_scan.py`.
2. The PC build on the emulated GPU to the menus, then gameplay.
3. Renut's Direct3D at this game's addresses (XDK 2.0.21250).
