#!/bin/sh
# Builds and runs tools/write_behind_test.cpp (sdk/src/filesystem/write_behind.cpp alone, with a fake SD card that stops
# answering) on the PC: sh tools/write_behind_test.sh [extra flags, e.g. -fsanitize=address,undefined]
set -e
cd "$(dirname "$0")/.."
D=out/write_behind_test
export PATH=/c/devkitPro/msys2/clang64/bin:$PATH
mkdir -p $D/rex/filesystem
cp sdk/include/rex/filesystem/write_behind.h $D/rex/filesystem/
cp tools/write_behind_stub/*.h $D/rex/
clang++ -std=c++23 -O1 -g -I$D "$@" tools/write_behind_test.cpp -o $D/test.exe
$D/test.exe
