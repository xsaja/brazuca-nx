# wc14-nx and the ultimate base

wc14-nx started (2026-12-05, commit 5583e587) from renut_nx_ultimate_base at `4c76f1c0` (ports up to 561).

## 2026-12-13: synced to `c6a1beaa` (ports 562-757)

One three-way merge per file the base changed between `4c76f1c0` and `c6a1beaa` (ancestor: the base at 4c76f1c0;
theirs: the base at c6a1beaa; ours: wc14-nx), with `tools/ult_port_sync.py`'s skip list (the base's game lists, pgo/,
dist/, Katamari's files and manifest). 232 files merged cleanly, 328 copied, 11 with conflicts (18 blocks), resolved by
hand:

- app/CMakeLists.txt: wc14's no-codegen target, sources and DLL modules kept next to the base's game-code options,
  port 688's branch thunks and LSFG.
- app/cmake/banjo_renut_gpu.cmake: the base's RENUT_HOOK_BISECT / RENUT_SUBMIT_RUN_DRAWS, wc14's hook option line.
- d3d/hooks/device.cpp: port 601's kDeviceOwnDeclarationBegin (render/draw.h holds wc14's 0x3118).
- d3d/hooks/draw.cpp: wc14's cpu_reads note and port 618's NoteResolvedTextureVa, both.
- d3d/hooks/resource.cpp: wc14's own data addresses kept (pgr4-nx's note).
- render/draw.cpp: wc14's copy of port 626 (taken by hand before, with its 0xE0000000 view fix) kept.
- render/textures.cpp: the base's (port 614 added before port 628, which wc14 already had).
- spirv_translator.cpp: wc14's fix (the base's port 634 is the same fix).
- tools/post_codegen.py, tools/tail_calls.py: the base's late steps and its restore() (the same fix as wc14's).
- tools/hang_dump.ps1: wc14's game folder with the base's new parameters.

Later base ports: `tools/ult_port_sync.py --range c6a1beaa..<base commit>` (or the same one-pass merge).
Needs a fresh code generation and post_codegen (port 755's steps; the base: "take 755 with a code generation").

## 2026-12-18: synced to `14672d47` (ports 758-948, 18 base commits)

`tools/ult_port_sync.py` (the base's copy of 14672d47) over the whole range in one pass: one commit with the base's tree
at 14672d47 and c6a1beaa as its parent, so each file is one three-way merge (ancestor c6a1beaa, theirs 14672d47, ours
wc14-nx). Commit by commit the same range gave 66 conflicts, most of them later commits of the range rewriting the same
lines again; in one pass: 199 files merged cleanly, 214 copied, 4 with conflicts, 0 hand ports (the range did not touch
the per-XDK D3D hooks), resolved:

- app/CMakeLists.txt: wc14-nx's NRO author and version kept.
- tools/codegen.ps1: port 762's `--ignore-stamp` with wc14-nx's absolute manifest path.
- tools/post_codegen.py: port 917's generator_inputs() plus wc14-nx's codegen.d inputs (the DLL modules' configs).
- tools/switch_shaders.ps1: port 918's $PcBuild / $pcDir and the base's $env:PY choice with wc14-nx's py-launcher
  fallback; wc14-nx's PC shader-table step kept, on $pcDir.

Every commit of the range taken, none skipped. Check against the base's 14672d47 (every tracked file, docs/, dist/,
pgo/ and Katamari's files aside): 65 files differ, all wc14-nx's own lines (its game configs and lists, its hooks and
keys in the engine and SDK, its tools' paths); 21 are missing, all Beautiful Katamari's game layer that commit aa1c723c
took out, and its per-game lists (prefetch_ahead.txt, silent_stores.txt, banjo_hot_opt.inc, prefetch_ab.txt) that a
port makes itself. Lists: out/sync_differ.txt, out/sync_missing.txt.

Katamari's PGR4 SDK natives (port 907, RENUT_KATAMARI_SDK_NATIVES ON) are compiled but inert here: their hand.txt lines
are Katamari's and not in wc14-nx's list (natives_find.py on wc14-nx's image, XDK 2.0.21250: no match among the hot
functions).

Needs, as the range says: the generator rebuilt, a fresh code generation and post_codegen (ports 762-906 change the
generator and post_codegen's batches), XenosRecomp rebuilt and the shader package made again (the translator changed),
then the Switch build. No DKSH cache in this port. Not done yet: the run-ahead and trail rules (need miss recordings of
this game), the late-forms PC check, fixed_ctx_check after the Switch build, the console A/B.

Done 2026-12-18: generator, code generation, post_codegen, XenosRecomp and the shader package (455 of 455), then the
Switch build (PGO use with the profile from before the sync). tools/fixed_ctx_check.py then found 65 functions of the
FootballCompEng DLL module writing x27 (its generated code is not rewritten by tools/fixed_ctx.py): the modules are now
compiled with -ffixed-x27 (app/CMakeLists.txt), and the check says 0 and 0.
