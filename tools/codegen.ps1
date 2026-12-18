# katamari-nx: runs the code generator on app/renut_manifest.toml (the image dump to out/renut_image.bin, as
# tools/pc_env.bat sets it for the PC build). The post-codegen passes are NOT run here: the PC build runs them after
# its own codegen step (app/CMakeLists.txt), and tools/post_codegen.py can be run by hand.
#   powershell -File tools/codegen.ps1 [-Rexglue <path>] [-Log <file>]
param([string]$Rexglue = "", [string]$Log = "")
$root = Split-Path -Parent $PSScriptRoot
if (-not $Rexglue) { $Rexglue = Join-Path $root "sdk\out\win-amd64\rexglue.exe" }
if (-not $Log) { $Log = Join-Path $root "out\codegen.log" }
$env:REXGLUE_DUMP_IMAGE = Join-Path $root "out\renut_image.bin"
# wc14-nx (2026-12-06): the manifest by its absolute path with forward slashes, as the PC build's codegen step gives it
# (app/generated/rexglue.cmake: ${CMAKE_CURRENT_SOURCE_DIR}/renut_manifest.toml). The generator's fingerprint sorts a
# module's inputs by their whole path (sdk/src/codegen/project_recompiler.cpp CollectModuleInputs), so a relative path
# here gave another order, another fingerprint, and every module "out of date" at the next build: all of them analysed
# and written again, default.xex's post_codegen edits gone, post_codegen and the compile of the whole tree again.
# Shown in out/fp_test: absolute, absolute -> 3 modules up to date; then relative -> 0.
$manifest = (Join-Path $root "app\renut_manifest.toml") -replace '\\', '/'
Push-Location (Join-Path $root "app")
try {
    # --ignore-stamp (port 762): without it the generator finds its configuration unchanged and leaves the old files, which
    # tools/post_codegen.py has been over, where they are.
    & $Rexglue codegen --ignore-stamp $manifest *> $Log
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
Get-Content $Log -Tail 4
exit $code
