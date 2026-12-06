# Frame captures with GFXReconstruct (wc14-nx, 2026-12-06)

The Vulkan SDK (C:\VulkanSDK\1.4.363.0) brings GFXReconstruct: a capture layer and a replayer that dumps the render
targets after chosen draws. No RenderDoc needed.

1. Capture chosen frames (frame = one vkQueuePresentKHR; the window must be visible, `run_pc.ps1 -Visible`):

       $env:VK_INSTANCE_LAYERS="VK_LAYER_LUNARG_gfxreconstruct"
       $env:GFXRECON_CAPTURE_FILE="S:/Proyectos/wc14-nx/out/gfxr/ks.gfxr"
       $env:GFXRECON_CAPTURE_FILE_TIMESTAMP="false"
       $env:GFXRECON_CAPTURE_FRAMES="2500,2600,2700,2800"   # one file per frame: ks_frame_N.gfxr

   Under the layer the game runs at about 32 presents a second (kit select was near frame 2800).
2. See each: `gfxrecon-replay --screenshot-all --screenshot-format png --screenshot-dir <dir> ks_frame_N.gfxr`.
3. Structure: `gfxrecon-convert --output ks.jsonl ks_frame_N.gfxr` (a JSON array), then
   `python tools/gfxr/struct.py ks.jsonl > struct.txt`: each command buffer, its rendering passes (begin/end index,
   area, draws, colour attachments) and the queue submits.
4. Dump: `python tools/gfxr/mkdump.py struct.txt <cb-begin-index> d.json` (the last draw of every pass with a colour
   attachment; one command buffer per replay, more than one dumped only the first), then
   `gfxrecon-replay --dump-resources d.json --dump-resources-dir <dir> ks_frame_N.gfxr`;
   `python tools/gfxr/drlist.py <dir>/ks_frame_N_dr.json` lists draw -> image (BMP);
   `powershell -ExecutionPolicy Bypass -File tools/gfxr/sheet.ps1 -Dir <dir> -Out sheet.png -Order order.txt` makes a
   numbered contact sheet. `range.py ks.jsonl <from> <to>` prints the calls in an index range.

The colour targets of the host render-target path are the EDRAM's host images (1280x2048, 640x2048...): a 1280x720
frame is their top part.
