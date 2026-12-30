#!/bin/bash
# fetch.sh DIR WHAT...: downloads what BUSCO needs for Augustus and tblastn and is not kept in this repository
#   augustus: source and species parameters, DIR/augustus; busybox: source of the shell for Windows, DIR/busybox; blast-win64, blast-macos-arm64, blast-linux64: NCBI's programs, DIR/<name>
set -eo pipefail
AUGUSTUS=ed9e443d3de87d17715a2edad19de4a39ad4e097   # v3.6.0
BUSYBOX=ce2786d80bd5bf6eae0ad724c6a314fa8d8ca391
BLAST=2.17.0
declare -A FILE=([blast-win64]=x64-win64 [blast-macos-arm64]=aarch64-macosx [blast-linux64]=x64-linux)
declare -A SHA=([blast-win64]=ccde8788641e8f4137536aaadedfeac2f3599dbbc6166e701b5d89d19fa79038 [blast-macos-arm64]=8d6739fa133107bce91dbb6b143ec993c9983416244fe502f9c36d585850dc00 [blast-linux64]=3888112d8207831aa47371d93583c601f058f88b5db22dc782438b039a3a411b)
mkdir -p "$1"; cd "$1"; shift
for w in "$@"; do
	if [ $w = augustus ] || [ $w = busybox ]; then
		url=https://github.com/Gaius-Augustus/Augustus; want=$AUGUSTUS
		[ $w = busybox ] && { url=https://github.com/rmyorston/busybox-w32; want=$BUSYBOX; }
		[ "$(git -C $w rev-parse HEAD 2>/dev/null)" = $want ] && continue
		rm -rf $w; git init -q $w; git -C $w fetch -q --depth 1 $url $want; git -C $w checkout -q FETCH_HEAD
	else
		[ -f $w/LICENSE ] && continue
		f=ncbi-blast-$BLAST+-${FILE[$w]}.tar.gz
		curl -fsSLO "https://ftp.ncbi.nlm.nih.gov/blast/executables/blast+/$BLAST/$f"
		echo "${SHA[$w]}  $f" | sha256sum -c - >&2
		mkdir -p $w; tar xzf $f -C $w --strip-components=1; rm $f
	fi
done
