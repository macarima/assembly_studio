#!/bin/bash
# Cross-compiles augustus and etraining for Windows x64. Output: build/win64/bin/{augustus,etraining}.exe
# The port was made in https://github.com/macarima/eukgene (windows/native); needs no library, --cpus does nothing on Windows
set -eo pipefail
cd "$(dirname "$0")/.."; R=$PWD; P=x86_64-w64-mingw32; O=$R/build/augustus; A=$R/build/src/augustus; mkdir -p "$O" build/win64/bin
bash fetch.sh build/src augustus
DEF="-D__USE_MINGW_ANSI_STDIO=1 -D_FILE_OFFSET_BITS=64 -D_WIN32_WINNT=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS"
$P-gcc-posix -O2 -c augustus/win_init.c -o "$O/init.o"
$P-gcc-posix -O2 -c augustus/stable_qsort.c -o "$O/qsort.o"
(cd win && $P-windres utf8.rc -O coff -o "$O/res.o")
cd "$A"; git clean -fdxq; git checkout -q .; git apply "$R/augustus/augustus.patch"
sed -i '/^\tcp -f /d' src/Makefile  # they look for a name without .exe
make -s -j"$(nproc)" -C src CXX=$P-g++-posix ZIPINPUT=false COMPGENEPRED=false SQLITE=false MYSQL=false \
	OPT="-O3 -w $DEF -include $R/augustus/glibc_rand.h" \
	LDLIBS="$O/init.o $O/qsort.o $O/res.o -static -s -Wl,--stack,16777216 -Wl,--dynamicbase,--nxcompat,--high-entropy-va -Wl,--no-insert-timestamp" augustus etraining
cp src/augustus.exe src/etraining.exe "$R/build/win64/bin/"; git checkout -q .; ls -l "$R"/build/win64/bin/{augustus,etraining}.exe
