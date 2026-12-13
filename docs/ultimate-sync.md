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
