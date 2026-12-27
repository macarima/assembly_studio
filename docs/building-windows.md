# Windows용 빌드

리눅스(Ubuntu 24.04에서 확인)에서 mingw-w64로 교차 컴파일합니다.

```
sudo apt install mingw-w64 libz-mingw-w64-dev zip unzip
windows/build.sh                      # 실행 파일과 네 엔진. 하나만: windows/build.sh flye
windows/package.sh PY_DIR WHEEL_DIR OUT
```

- `PY_DIR`: [NuGet python 3.13](https://www.nuget.org/packages/python) 패키지를 푼 뒤 그 안의 `tools/`
- `WHEEL_DIR`: win_amd64용 wheel. `pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 3.13 -d WHEEL_DIR PySide6-Essentials==6.9.3 shiboken6==6.9.3 psutil`
- 결과는 `OUT/AssemblyStudio/`이며, 압축하면 그대로 배포 파일이 됩니다. 마지막 커밋의 소스가 `source/`에 함께 들어가므로, 커밋한 뒤에 포장하세요.

PySide6는 6.9.3을 씁니다. 더 새 Qt는 Wine 9에 없는 `icuuc.dll`이 필요해서 리눅스에서 시험할 수 없습니다.

## 버전 번호

`windows/launcher.rc`, `windows/README.txt`, `macos/package.py`, `macos/README.txt`, `macos/README-intel.txt`, `README.md`를 함께 바꿉니다.
