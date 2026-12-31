#!/bin/bash
# pylib.sh WHEELS OUT: copies igraph and texttable from WHEELS, a folder with unpacked wheels, to OUT, without what only draws
set -e
mkdir -p "$2"; cp -r "$1/igraph" "$1/texttable.py" "$1"/igraph-*.dist-info "$1"/texttable-*.dist-info "$2/"
[ ! -d "$1/igraph.libs" ] || cp -r "$1/igraph.libs" "$2/"
find "$2" -name __pycache__ -prune -exec rm -rf {} +
