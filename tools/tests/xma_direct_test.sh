#!/bin/sh
# wc14-nx (2026-12-26): xma_direct_test.cpp with this tree's wmaprodec.c and the PC build's FFmpeg libraries (sdk/out/win-amd64).
#   sh tools/tests/xma_direct_test.sh FRAMES.bin   (frames: tools/wc14_xma_grab.py)
set -e
cd "$(dirname "$0")/../.."
O=out/t/xmadirect; mkdir -p $O
F=sdk/thirdparty/FFmpeg
I="-I app/out/pc/rexglue-sdk/thirdparty/ffmpeg-overlay -I $F -I $F/compat/atomics/win32"
C="-march=x86-64-v2 -O3 -DNDEBUG -D_DLL -D_MT -Xclang --dependent-lib=msvcrt -fno-strict-aliasing -ffp-model=strict -w"
clang -c $C -DHAVE_AV_CONFIG_H -DREX_PLATFORM_WINDOWS=1 -D_USE_MATH_DEFINES $I $F/libavcodec/wmaprodec.c -o $O/wmaprodec.obj
clang++ -std=c++20 -c $C $I tools/tests/xma_direct_test.cpp -o $O/test.obj
clang++ $O/test.obj $O/wmaprodec.obj sdk/out/win-amd64/libavcodec.lib sdk/out/win-amd64/libavutil.lib -lbcrypt -luser32 -lole32 -lsecur32 -lws2_32 -o $O/test.exe
$O/test.exe "$1"
