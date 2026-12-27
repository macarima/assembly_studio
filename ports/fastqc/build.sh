#!/bin/bash
# Compiles FastQC (Java, the same for all computers) and, if a JDK of the target is given, the small Java it runs on.
#   apt install openjdk-21-jdk-headless
#   build.sh OUT [JMODS]     OUT gets fastqc.jar, lib/ and, with JMODS, jre/
#   JMODS: folder "jmods" of a JDK 21 for the target, e.g. conda-forge openjdk (win-64: Library/lib/jvm/jmods);
#          the jlink used must have the same major version
set -eo pipefail
S=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; OUT=$(cd "$1" && pwd); JMODS=$2
unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cd "$S"
find uk net org studio -name '*.java' | sort > "$T/sources"
mkdir "$T/classes"
javac -nowarn -encoding UTF-8 --release 21 -cp "lib/*" -d "$T/classes" "@$T/sources" 2>&1 | { grep -v '^Note:' || true; }
find uk net org -type f ! -name '*.java' | tar -cf - -T - | tar -xf - -C "$T/classes"
cp -r Configuration Templates "$T/classes/"
printf 'Class-Path: lib/htsjdk.jar lib/commons-compress-1.28.0.jar lib/commons-io-2.22.0.jar\nMain-Class: StudioRun\n' > "$T/manifest"
rm -rf "$OUT"/{fastqc.jar,lib}
jar -c -f "$OUT/fastqc.jar" -m "$T/manifest" --date=2026-01-01T00:00:00Z -C "$T/classes" .
cp -r lib LICENSE run_fastqc.py "$OUT/"
if [ -n "$JMODS" ]; then
	rm -rf "$OUT/jre"
	jlink --module-path "$JMODS" --add-modules java.base,java.desktop,java.xml,java.logging,java.naming \
		--strip-java-debug-attributes --no-header-files --no-man-pages --compress zip-6 --output "$OUT/jre"
fi
