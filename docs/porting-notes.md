# 포팅 기록

## 새 프로그램 추가하기

1. `app/studio/assemblers/`에 `Assembler`의 하위 클래스를 만들고 `__init__.py`의 목록에 넣습니다. 창은 `fields()`를 보고 양식을 만듭니다.
2. 소스를 `ports/<id>/`에 두고 `win/build.sh`와 `win/install_engine.sh`를 만듭니다. 앱은 `engines/<id>/`에서 프로그램을 찾습니다.
3. `windows/build.sh`, `windows/package.sh`, `macos/build.sh`, `macos/install_engines.sh`에 추가합니다.

소스 폴더에서 창만 고쳐 볼 때는 `STUDIO_ROOT`를 풀어 둔 배포 폴더(`engines`, `examples`가 있는 곳)로 정하고 `python app/main.py`를 실행합니다.

## Windows

- 손대지 않은 `malloc`도 커밋된 메모리로 계산됩니다. 크고 듬성듬성 쓰는 버퍼는 `win_compat`의 `nd_lazy_malloc`을 씁니다 (NextDenovo 예제: 33 GB에서 8.6 GB).
- htslib의 `fd_seek()`은 파이프에도 `lseek()`을 해서 데이터를 잃을 수 있습니다. 실제 Windows에서만 나타나고 Wine에서는 보이지 않습니다.
- `long`이 32비트입니다. 파일 위치와 크기는 64비트 형으로 씁니다.
- bash, fork, 심볼릭 링크를 쓰지 않습니다. 파이프는 Python에서 바로 연결합니다.
- Wine에서 시험할 때는 `XDG_RUNTIME_DIR`이 실제로 있어야 하고 `LC_ALL=C.UTF-8`이 필요합니다. "free(): invalid pointer"가 나오면 `env -i`로 필요한 변수만 넘깁니다.

## macOS

- zig는 최적화할 때 `NDEBUG`를 켭니다. NextDenovo와 NextPolish는 `assert()` 안에서 실제 일을 하므로 `-UNDEBUG`가 필요합니다.
- 0으로 채운 mutex는 macOS에서 잠기지 않습니다. `pthread_mutex_init`을 꼭 부릅니다.
- 스레드끼리 `volatile` 변수로 신호를 주고받는 코드는 ARM에서 `-fms-volatile`이 필요합니다.
- clang에는 중첩 함수가 없어서 wtdbg2의 중첩 함수는 block으로 바꿨습니다.
- 스레드 스택은 512 KB, 열 수 있는 파일은 256개가 기본이라 둘 다 늘립니다.
- libc++의 `std::sort`는 힙 정렬로 넘어갈 때 `it[n]`을 씁니다. Flye의 반복자가 이때 스스로 움직여 멈췄습니다.

## 실행마다 달라지는 결과

리눅스 원본도 마찬가지입니다. 비교할 때는 스레드 수를 고정하세요.

- wtdbg2, Flye: 스레드가 여러 개일 때
- NextDenovo: 작업 수나 입력 파일 순서가 다를 때
- NextPolish: `parallel_jobs`가 다를 때 (예제 111,535 또는 111,536 bp)

## 패치

[patches/](patches/)에는 원본 프로그램에도 도움이 될 수 있는 변경이 따로 있습니다. 모두 이 저장소의 소스에 이미 들어 있습니다.

## 화면 문구 (한국어/영어)

- 문구는 쓰는 자리에 두 언어를 함께 적습니다: `T('한국어', 'English')` (`app/studio/lang.py`).
- 화면에 계속 남는 문구는 `say(위젯, 'setText', '한국어', 'English')`나 `follow()`로 넣어야 언어를 바꿀 때 바로 따라 바뀝니다.
- `T()`를 클래스 변수나 모듈 변수에 넣지 마세요. 프로그램을 불러올 때의 언어로 굳어집니다. `summary`, `stages`처럼 프로퍼티로 만듭니다.
- 고친 뒤 `tests/language.py`를 돌리면 영어 화면에 남은 한국어와 폭을 넘는 문구를 찾아 줍니다.
