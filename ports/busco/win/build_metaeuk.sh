#!/bin/bash
# Cross-compiles MetaEuk for Windows x64 (SSE4.1). Output: build/win64/bin/metaeuk.exe
set -eo pipefail
cd "$(dirname "$0")/.."; R=$PWD; M=$R/build/metaeuk; mkdir -p $M $R/build/win64/bin
X=x86_64-w64-mingw32
$X-g++-posix -O2 -I$R/win/shim_me -I$R/win/shim -c win/metaeuk_compat.cpp -o $M/compat.o
$X-gcc-posix -O2 -D_WIN32_WINNT=0x0A00 -I$R/win/shim -c win/win_posix.c -o $M/posix.o
$X-gcc-posix -O2 -w -Iwin/regex -c win/regex/regex.c -o $M/regex.o
(cd win && $X-windres utf8.rc -o $M/res.o)
F="-D_WIN32_WINNT=0x0A00 -D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_POSIX_THREAD_SAFE_FUNCTIONS -I$R/win/shim_me -I$R/win/shim -I$R/win/regex"
cd $M; cmake $R/metaeuk -DCMAKE_TOOLCHAIN_FILE=$R/win/mingw.cmake -DCMAKE_BUILD_TYPE=Release -DNATIVE_ARCH=0 -DHAVE_SSE4_1=1 -DDISABLE_IPS4O=1 \
  -DVERSION_OVERRIDE=7.bba0d80 -DHAVE_POSIX_FADVISE=0 -DHAVE_POSIX_MADVISE=0 -DCMAKE_LINK_SEARCH_START_STATIC=ON -DCMAKE_LINK_SEARCH_END_STATIC=ON -DZLIB_LIBRARY=/usr/$X/lib/libz.a \
  -DCMAKE_C_FLAGS="$F" -DCMAKE_CXX_FLAGS="$F -include $R/win/metaeuk_compat.h -w" \
  -DCMAKE_EXE_LINKER_FLAGS="-static -Wl,--stack,16777216 $M/compat.o $M/posix.o $M/regex.o $M/res.o -lpsapi" > cmake.log 2>&1
make -k -j$(nproc) > make.log 2>&1 || { grep -E "error|undefined" make.log | head -${1:-40}; exit 1; }
cp src/metaeuk.exe $R/build/win64/bin/; $X-strip $R/build/win64/bin/metaeuk.exe; ls -l $R/build/win64/bin/metaeuk.exe
