# wc14-nx (2026-12-06): play the PC build with your own controller. Unlike tools/run_pc.ps1 (test runs: minimised,
# muted, scripted input, stopped after N seconds, periodic captures) this starts renut.exe for a person: window shown,
# sound on, no input script, no captures, no time limit; the script returns at once and the game runs until closed.
# The renderer settings are the ones the 2026-12-06 runs settled (docs/wc14-notes.md):
#   emulated GPU over Vulkan; FSI EDRAM emulation (kit select's backdrop, no beige veil on the 3D scenes);
#   immediate readback of the kit composite only (the shirts' colours); invalid fetch constants allowed.
# The controller: SDL (the PC default input backend), any XInput, PlayStation or SDL-known pad; plug it in first.
#   powershell -ExecutionPolicy Bypass -File tools/play_pc.ps1 [-Fullscreen] [-Extra "..."]
param([switch]$Fullscreen, [string]$Extra = "", [string]$Game = "")
$root = Split-Path -Parent $PSScriptRoot
if (-not $Game) { $Game = "$root/app/assets" }  # the extracted disc (docs/building.md)
$dir = Join-Path $root "app\out\pc"
$exe = Join-Path $dir "renut.exe"
$logs = Join-Path $root "out\pc_runs\play"
New-Item -ItemType Directory -Force $logs | Out-Null
$log = Join-Path $logs "play_$(Get-Date -Format yyyyMMdd_HHmmss).log"
$fs = if ($Fullscreen) { "true" } else { "false" }
$argv = @("--log_file=$log", "--log_file_writer=false", "--audio_mute=false", "--window_start_minimized=false",
          "--fullscreen=$fs", "--game_data_root=$Game", "--user_data_root=$root/out/pc_user",
          "--banjo_renderer=emulated", "--gpu_plugin=xenos", "--gpu_backend=vulkan",
          "--render_target_path_vulkan=fsi", "--gpu_allow_invalid_fetch_constants=true",
          "--readback_resolve=full", "--readback_resolve_filter=k_8_8_8_8:0x400000,k_8_8_8_8:0x40000",
          "--input_backend=sdl") +  # no "--input_script=": an empty value makes the SDK drop every option given
        @($Extra -split ' ' | Where-Object { $_ })
# Start-Process quotes nothing: a path with a space must carry its own quotes (run_pc.ps1, banjo-nx 2026-11-19).
$argv = @($argv | ForEach-Object { if ($_ -match ' ' -and $_ -notmatch '^".*"$') { '"' + $_ + '"' } else { $_ } })
$p = Start-Process -FilePath $exe -ArgumentList $argv -WorkingDirectory $dir -PassThru -WindowStyle Normal
Write-Output "wc14-nx started (pid $($p.Id)); log: $log"
