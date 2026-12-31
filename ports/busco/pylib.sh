#!/bin/bash
# pylib.sh WHEELS OUT: unpacks the wheels of requirements.txt into OUT, without tests
#   pip download --only-binary=:all: --no-deps --python-version 3.13 -r requirements.txt -d WHEELS --platform win_amd64
#   for Macs: --platform macosx_11_0_arm64 --platform macosx_10_13_universal2
# numpy is not among them: Assembly Studio's own copy is used
set -e
mkdir -p "$2"; for w in "$1"/*.whl; do unzip -q -o "$w" -d "$2"; done
cd "$2"; rm -rf pandas/tests BioSQL ./*.data; find . \( -name __pycache__ -o -name tests \) -prune -exec rm -rf {} +
find . \( -name '*.pyi' -o -name '*.c' -o -name '*.h' -o -name '*.pyx' \) -delete
