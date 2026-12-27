#!/bin/bash
# Assembly Studio 인텔 맥 평가 프로그램. 이 폴더 안에만 파일을 만들고, 끝나면 "보내주세요-....zip" 하나로 묶습니다.
cd "$(dirname "$0")" || exit 1
app="$PWD/AssemblyStudio.app"; py="$app/Contents/Resources/runtime/bin/python3"
[ -x "$py" ] || { echo "AssemblyStudio.app이 이 폴더에 없습니다. zip을 다시 풀어 주세요."; exit 1; }
major=$(sw_vers -productVersion | cut -d. -f1)
[ "$major" -ge 12 ] || { echo "macOS 12 이상이 필요합니다. 지금 버전: $(sw_vers -productVersion)"; exit 1; }
if ! mkdir .running 2>/dev/null; then
  if [ -f .running/pid ] && kill -0 "$(cat .running/pid)" 2>/dev/null; then echo "이미 다른 창에서 실행 중입니다."; exit 1; fi
fi
echo $$ > .running/pid
trap 'rm -f .running/pid; rmdir .running 2>/dev/null' EXIT
trap 'exit 1' INT TERM HUP
xattr -dr com.apple.quarantine "$PWD" 2>/dev/null   # 이 폴더의 파일만 해당: 내려받은 앱을 열 수 있게 합니다
data="$PWD/data"; [ -d "$data" ] || data="$PWD/../AssemblyStudio-ecoli-data"
echo "시작합니다. 앱 창이 여러 번 열렸다 닫힙니다. 끝날 때까지 이 창을 닫지 마세요."
PYTHONDONTWRITEBYTECODE=1 caffeinate -i "$py" -X utf8 test/evaluate.py results "$data"
z="보내주세요-$(date +%m%d-%H%M).zip"
ditto -c -k --keepParent results/send "$z" && echo && echo "끝났습니다. 이 파일을 Claude에게 보내 주세요: $PWD/$z" && open -R "$z"
