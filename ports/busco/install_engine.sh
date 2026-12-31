#!/bin/bash
# install_engine.sh DEST WHEELS PROGRAMS...: puts BUSCO together in DEST (engines/busco), for windows/package.sh and macos/package.py
#   WHEELS: see pylib.sh; PROGRAMS: folders whose bin/, lib/, pylib/ and licenses/ are copied as they are
set -e
S=$(cd "$(dirname "$0")" && pwd); D=$1; W=$2; shift 2
mkdir -p "$D"/{bin,augustus/config,licenses}; D=$(cd "$D" && pwd)
bash "$S/pylib.sh" "$W" "$D/pylib"
for p in "$@"; do for d in bin lib pylib licenses; do [ ! -d "$p/$d" ] || cp -r "$p/$d" "$D/"; done; done
cp "$S/run_busco.py" "$D/"; cp -r "$S/busco" "$D/"
[ ! -f "$D/bin/pplacer" ] || cp "$S"/sepp_{run,merge}.py "$D/"
# Augustus: the parameters of all species in one archive, because most runs need none or one of them
bash "$S/fetch.sh" "$S/build/src" augustus; A=$S/build/src/augustus; Z=$S/build/species.zip
cp -r "$A"/config/{cgp,extrinsic,model,parameters,profile} "$D/augustus/config/"
[ -f "$Z" ] || python3 - "$A/config/species" "$Z" <<'P'
import os, sys, zipfile
src, out = sys.argv[1:]
tmp = f'{out}.{os.getpid()}'
with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for d, dirs, files in os.walk(src):
        dirs.sort()
        for n in sorted(files):
            p = os.path.join(d, n)
            info = zipfile.ZipInfo(os.path.relpath(p, src).replace(os.sep, '/'), (2025, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            with open(p, 'rb') as f:
                z.writestr(info, f.read())
os.replace(tmp, out)
P
cp "$Z" "$D/augustus/species.zip"
cp "$S/LICENSE" "$D/licenses/BUSCO.txt"; cp "$S/hmmer/LICENSE" "$D/licenses/HMMER.txt"; cp "$S/miniprot/LICENSE.txt" "$D/licenses/miniprot.txt"
cp "$S/prodigal/LICENSE" "$D/licenses/Prodigal.txt"; cp "$S/metaeuk/LICENCE.md" "$D/licenses/MetaEuk.txt"
cp "$(ls "$A"/LICENSE* "$A"/src/LICENSE* 2>/dev/null | head -1)" "$D/licenses/Augustus.txt"
find "$D" -name __pycache__ -prune -exec rm -rf {} +
