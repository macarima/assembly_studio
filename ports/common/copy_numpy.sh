#!/bin/bash
# copy_numpy.sh WHEELS SITE: numpy for GenomeScope, without its tests, headers and build tools
set -e
rm -rf "$2/numpy"; cp -r "$1/numpy" "$2/"; [ ! -d "$1/numpy.libs" ] || cp -r "$1/numpy.libs" "$2/"
cd "$2/numpy"; find . -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +
rm -rf f2py _pyinstaller _core/include _core/lib; find . \( -name '*.pyi' -o -name '*.a' -o -name '*.lib' \) -delete
