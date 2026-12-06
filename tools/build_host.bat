@echo off
rem wc14-nx (2026-12-05): configures (the first time) and builds the host SDK's code generator in sdk\out\win-amd64,
rem where tools\codegen.ps1 and tools\post_codegen.py look for rexglue.exe.
rem Usage: tools\build_host.bat [target, default rexglue]
call "%~dp0pc_env.bat" || exit /b 1
set "HOST_DIR=%~dp0..\sdk\out\win-amd64"
set "TARGET=%1"
if "%TARGET%"=="" set "TARGET=rexglue"
if not exist "%HOST_DIR%\CMakeCache.txt" (
  cmake -S "%~dp0..\sdk" -B "%HOST_DIR%" -G Ninja -DCMAKE_BUILD_TYPE=Release %REX_CMAKE_COMPILERS% -DREXGLUE_ENABLE_TRACY=OFF || exit /b 1
)
cmake --build "%HOST_DIR%" --target %TARGET% -j %NUMBER_OF_PROCESSORS%
