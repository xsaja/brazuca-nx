@echo off
rem Sets up the Windows host toolchain for building ReXGlue projects:
rem   - MSVC 14.5x headers/libs + Windows SDK (VS 18, vcvars64)
rem   - VS-bundled CMake 4.x and Ninja 1.13 (never the MSYS2 cmake: it mangles Windows paths)
rem   - MSYS2 clang driving the MSVC ABI (-target x86_64-pc-windows-msvc), linked with lld-link
rem Usage: call tools\pc_env.bat, then run cmake with %REX_CMAKE_COMPILERS%.
rem wc14-nx (2026-12-05): VSROOT, PYTHON_DIR and LLVM_BIN may be set beforehand; otherwise VS 18 Build Tools, then VS 18
rem Community, and the py launcher's Python 3.14.
if "%VSROOT%"=="" if exist "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC" set "VSROOT=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools"
if "%VSROOT%"=="" if exist "C:\Program Files\Microsoft Visual Studio\18\Community\VC" set "VSROOT=C:\Program Files\Microsoft Visual Studio\18\Community"
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "PATH=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
if "%PYTHON_DIR%"=="" for /f "usebackq delims=" %%i in (`py -3.14 -c "import sys, os; print(os.path.dirname(sys.executable))"`) do set "PYTHON_DIR=%%i"
if "%PYTHON_DIR%"=="" set "PYTHON_DIR=C:\Python314"
set "PATH=%PYTHON_DIR%;%PATH%"
set "PYTHON_CMAKE=%PYTHON_DIR:\=/%/python.exe"
if "%LLVM_BIN%"=="" set "LLVM_BIN=C:/devkitPro/msys2/clang64/bin"
set REX_CMAKE_COMPILERS=-DCMAKE_C_COMPILER=%LLVM_BIN%/clang.exe -DCMAKE_CXX_COMPILER=%LLVM_BIN%/clang++.exe -DCMAKE_C_COMPILER_TARGET=x86_64-pc-windows-msvc -DCMAKE_CXX_COMPILER_TARGET=x86_64-pc-windows-msvc -DCMAKE_LINKER_TYPE=LLD -DCMAKE_RC_COMPILER=%LLVM_BIN%/llvm-rc.exe -DCMAKE_AR=%LLVM_BIN%/llvm-ar.exe "-DCMAKE_C_FLAGS=-march=x86-64-v2" "-DCMAKE_CXX_FLAGS=-march=x86-64-v2" "-DPYTHON_EXECUTABLE=%PYTHON_CMAKE%" "-DPython3_EXECUTABLE=%PYTHON_CMAKE%"
rem The code generator writes the loaded game image here (tools\post_codegen.py: ro_constants.py and the entry modes
rem of flush_mode_flow.py read it). Game data: never committed or distributed.
set "REXGLUE_DUMP_IMAGE=%~dp0..\out\renut_image.bin"
