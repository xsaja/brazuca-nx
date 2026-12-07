# Renut's hooks at XDK 2.0.21250 (wc14-nx, working folder; started 2026-12-06)

Method and state, so the work survives a break. Scripts here read app/generated and out/renut_image.bin only (run from the repository root; written for out/hooks21250, copied here with their maps). tools/wc14_apply_hook_map.py writes the maps into the hook files.

## Found
- State tables: render 0x83BC4150 (101 records {getter, setter, default}, 0-9 dummies 82E05430/838021F8),
  sampler 0x83BC4610 (20). Column 0 getter, 1 setter. state_map.py -> state_map.tsv: the 222 state hooks.
  121 signature leads (xdk_sigmatch find with Katamari's / Poker Smash's tables) agree with it, 0 disagree.
- Device layout: asura-nx's (XDK 2.0.20871, github.com/BanhMi93P/asura-nx 2c7093ad, copied read-only to
  S:/Proyectos/renut-ultimate/asura-nx-ref) matches this game where checked: ZEnable shadow 0x3014, depth 0x3220,
  DepthControl 0x2934 (ZEnable's setter 82446290). const_diff.py lists base -> asura constants (about 80) and zones.
- Confirmed by exact size + the field each stores (fields.py st:OFF):
  SetIndices 82448148 (36, st 0x320C), SetDepthStencilSurface 82448CF0 (182, st 0x3220),
  SetPixelShader 8245B6E8 (111, st 0x330C), SetVertexShader 8245B8F0 (115, st 0x3310),
  SetVertexDeclaration 8245BB08 (5, st 0x2FD0), D3D_SetViewport 824485C8 (150 vs 153, st 0x32E0),
  SetScissorRect 82447E30 (62 vs 63, st 0x32FC), Swap 82453DC0 (only VdSwap caller; 474, LTCG-grown).
  Present looks inlined into the game (836B17A0 calls Swap directly).

## Tools
- cg.py: call index (cg.json); q.py ADDR | callers:X. fields.py st:0xOFF (range 82428000-82480000).
- cands.py -> cands.txt: per pending hook, exact-size candidates (Katamari / Poker Smash sizes), aligner pick
  (align.py: link order + size between the state anchors; a lead only), signature lead.
- sz.py NAME ADDR ...: sizes side by side.

## To do
- The ~90 other bound hooks (cands.txt), each by size + fields + calls; then the hook files' addresses.
- The device constants in d3d.h / d3d_native.h / d3d_native_state.cpp to asura's values, each checked here;
  the four native functions with inline offsets (UpdateTilePredicated, SetDepthStencilSurface, Clear, TagResourceFence).
- kRenderStateTable / kSamplerStateTable (above), kFormatTable, kSkipExport*, kDeviceAllocSize (CreateDevice's li r3).
- The ~100 other guest addresses the hooks call (grep sub_ / 0x82 in renut_engine), arg_regs_compare.py, then
  hook_bypass_check.py and hook_collisions.py.

## Placed (2026-12-06, second pass)
- Direct3D_CreateDevice 82452620 (53 = Poker Smash's; li r3,24704 = 0x6080 as 20871; BehaviorFlags st 0x5F48;
  all six arguments read: not LTCG-stripped). Device init 8245A950 (its only caller chain), reset path 8245A428.
- D3D_XenonGpu_Initialize 82458A10 (126; fields 0x2FD8 0x28BC 0x29D4 0x2A48 = asura's XenonGpuInitialize).
- D3D_InitializeApiState 82459D00 (154 = Katamari's; 0x36B0 0x5F48 0x3118 0x311C; 0x3208 in its helper 8245C238).
- D3D_InitializePresentationParameters 8245A6D0 (159; calls CreateTexture/Surface 8244C5D0/8244C6F0,
  SetRenderTarget 82448960, SetDepthStencilSurface 82448CF0, SetGammaRamp 824482E0, SetPWLGamma 824483B0;
  0x55C0 0x55C4 0x36BC 0x42DC as asura).
- D3DDevice_SetRingBufferParameters 8244E958 (the VdInitializeRingBuffer caller).
- Uninitialize candidates: 8245A4F8 (118; VdShutdownEngines + VdSetSystemCommandBufferGpuIdentifierAddress) or
  8245A2D0 (19); 82452118 (33) calls 8245A4F8 then frees: Release?
- Layout: asura's 20871 values held at every field checked; the plan is asura's constants and the functions
  body_diff2.py lists (device.cpp 12, draw.cpp 3, state.cpp 3, d3d_native_state.cpp 4), each spot-checked here.
