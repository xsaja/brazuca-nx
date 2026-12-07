# Diagnostic: plays into a match (the standard menu script), dumps 20 s of the SDL output from 135 s and prints the
# share of silent frames (frames of 256 samples that are all zero) with tools/wav_silence.py.
param([string]$Name = "maud", [string]$Extra = "", [int]$Seconds = 165)
$root = Split-Path -Parent $PSScriptRoot
$s = @("15:A@3r"); for ($t = 25; $t -le 73; $t += 4) { $s += "${t}:A@3r" }
foreach ($t in 95, 100, 105, 110) { $s += "${t}:START@3r" }; foreach ($t in 115, 120, 125) { $s += "${t}:A@3r" }
$is = $s -join ","
Remove-Item "$root\app\out\pc\audio_output.wav" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$root\out\pc_user_test" -ErrorAction SilentlyContinue
Copy-Item -Recurse -Force "$root\out\pc_user" "$root\out\pc_user_test"
powershell -File "$root\tools\run_pc.ps1" -Seconds $Seconds -Name $Name -Every 50 -Visible -UserData "$root/out/pc_user_test" -Extra ("--banjo_renderer=emulated --gpu_plugin=xenos --gpu_backend=vulkan --gpu_allow_invalid_fetch_constants=true --render_target_path_vulkan=fsi --readback_resolve=full --readback_resolve_filter=k_8_8_8_8:0x400000,k_8_8_8_8:0x40000 --gpu_log_swap_rate=true --audio_dump_output_s=20 --audio_dump_output_from_s=135 $Extra --input_script=$is") | Out-Null
if (Test-Path "$root\app\out\pc\audio_output.wav") {
  Copy-Item "$root\app\out\pc\audio_output.wav" "$root\out\pc_runs\$Name\audio_output.wav"
  & py -3.12 "$root\tools\wav_silence.py" "$root\out\pc_runs\$Name\audio_output.wav"
} else { "no dump (crash or too short): " + (Get-Content "$root\out\pc_runs\$Name\$Name.log" -Tail 1) }
