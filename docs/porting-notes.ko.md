# 포팅 기록

[English](porting-notes.md) | 한국어

## 새 프로그램 추가하기

1. `app/studio/assemblers/`에 `Assembler`의 하위 클래스를 만들고 `__init__.py`의 목록에 넣습니다. `section`이 왼쪽 목록의 자리(전처리, 조립, 다듬기, 후처리/스캐폴딩, 평가)를, `group`이 그 안의 작은 제목(`GROUPS`, 없어도 됨)을 정하고, 창은 `fields()`를 보고 양식을 만듭니다.
   여러 명령을 차례로 돌리는 프로그램은 `steps.py`의 `ScriptTool`과 `ports/common/steps.py`를 쓰면 됩니다. `follows()`와 `from_run()`을 채우면 앞 단계의 결과 아래에 이어서 실행하는 버튼이 생깁니다.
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

## 전처리 프로그램과 Racon

- GenomeScope는 R과 `minpack.lm`에 의존해서 계산을 numpy로 옮겼습니다 (`ports/genomescope/genomescope`). LM 반복까지 원본과 같아서 배수성 1~3에서는 출력이 원본과 같습니다. 배수성 4 이상에서 봉우리가 뚜렷하지 않으면 반올림 차이로 원본의 오차 범위 안에서 달라질 수 있습니다.
- fastp는 실행한 명령을 JSON에 그대로 적어서 Windows 경로의 역슬래시가 JSON을 깨뜨렸습니다. 이제 이스케이프합니다.
- FastQC는 Java 그대로이고, `jlink`로 만든 약 50 MB의 Java를 함께 넣습니다. Fast5 입력은 뺐습니다. Windows의 Java는 앱 폴더 경로에 한글이 있으면 시작하지 못해서, 그럴 때만 Java를 `%LOCALAPPDATA%\AssemblyStudio`(이 경로에도 한글이 있으면 `%PROGRAMDATA%`)에 한 번 복사해 씁니다.
- fastp 보고서는 원래 plotly를 인터넷에서 불러옵니다. 실행 스크립트가 함께 든 plotly를 보고서 안에 넣습니다.
- `std::sort`는 같은 값의 순서를 정하지 않아 libc++와 libstdc++에서 Racon 결과가 달라집니다. `ports/racon/src/gnu_sort.hpp`가 libstdc++의 순서를 씁니다.
- AVX2로 컴파일한 오브젝트는 맨 뒤에 링크합니다. 링커가 겹치는 인라인 함수의 첫 번째 것을 남기므로, 앞에 두면 AVX2가 없는 컴퓨터에서 멈춥니다.
- Windows에서 `stat()`은 한글 경로를 찾지 못합니다. `ports/common/utf8_stat.h`를 씁니다.

## hifiasm

- `ports/hifiasm/src`는 hifiasm 0.25.0입니다. 바꾼 것은 두 가지입니다. Windows에서 32비트인 `long`을 `int64_t`나 `long long`으로 바꾸었고(printf 형식 포함), `sys.cpp`가 Windows에서 프로세스의 시간과 메모리를 읽습니다.
- `port.h`가 모든 소스 앞에 들어갑니다. 256 MB가 넘는 `fread`, `fwrite`를 나누고, 파일을 끝까지 쓰지 못하면 프로그램을 끝내고, `X.bin`은 다 쓸 때까지 `X.bin.part`라는 이름으로 씁니다. hifiasm은 이 파일들에서 이어서 실행하는데, 중간에 잘린 파일을 알아채지 못합니다.
- Windows: 32 MB 이상의 블록은 wtdbg2의 `wt_malloc`으로 잡아 Linux처럼 제자리에서 늘어납니다.
- hifiasm은 옵션이 틀려도 코드 0으로 끝납니다. `run_hifiasm.py`가 조립 결과가 있는지 확인합니다.
- `run_hifiasm.py`가 리드 양에 맞춰 블룸 필터 크기(`-f`)를 정합니다. 기본값 37은 16 GB를 씁니다. 사용자의 추가 옵션이 맨 뒤에 붙어 우선합니다.
- 결과는 스레드 수에 따라 달라지지 않습니다.

## purge_dups

- 1.2.6의 C 프로그램 다섯 개를 wtdbg2의 minimap2와 함께 씁니다. `run_purge_dups.py`가 purge_dups 설명서의 순서대로 실행합니다. 원본 스크립트는 작업 관리자 `runner`가 필요합니다.
- 바꾼 곳: `PB.stat`의 64비트 개수(Windows의 `long`은 32비트), `calcuts`에서 한 칸 모자라던 배열, 디스크가 가득 찼을 때 덜 써진 파일 확인, `get_seqs`의 빈 `dups.bed` 처리, `purge_dups`에서 `:`나 `-`가 든 컨티그 이름. 다른 이름에서는 출력이 원본과 같습니다.
- `purge_dups`는 키가 같은 항목을 정렬하므로 `win_compat`와 `mac_compat`의 안정 정렬 `qsort`가 필요합니다.
- 정렬(alignment) 뒤의 단계는 금방 끝나므로 항상 다시 실행합니다. 그 설정들은 `resource` 항목이라, 기준값을 바꿔도 창이 이어서 실행할지 묻습니다.
- `ngscstat`(숏리드용)은 원저자가 시험하지 않았다고 해서 뺐습니다.
- 예제는 모의 데이터입니다(`test_data/simulate.py`). 크기가 작고 정답을 알아야 하기 때문입니다.

## RagTag와 ntJoin

- 둘이 함께 쓰는 코드는 `ports/common/scaffold.py`에 있습니다. 가까운 정도를 제안하려고 조립 결과의 20 kb 조각 200개를 `minimap2 -cx asm20`으로 레퍼런스에 정렬하고 `de`의 중앙값을 씁니다.
- RagTag는 FASTA를 읽고 samtools를 부르는 데만 pysam을 씁니다. `ports/ragtag/ragtag/pysam.py`가 NextPolish의 samtools 1.9로 그 일을 합니다. `patch`와 `merge`는 뺐고, 그래서 networkx도 필요 없습니다.
- RagTag의 asm5와 asm10은 배치 결과가 같습니다. 염기 단위 정렬(`-c`) 없이 정렬하는데, 두 설정의 차이는 정렬 점수에 있기 때문입니다.
- ntJoin: `src/indexlr.cpp`가 btllib의 `indexlr`을 대신하며 해시 함수와 출력이 같습니다. `_portable.py`는 bedtools와 btllib의 FASTA 읽기를, `run_ntjoin.py`는 makefile을 대신합니다. python-igraph와 texttable은 wheel로 넣습니다(`pylib.sh`). Mann-Kendall 검정(`mkt`)은 뺐습니다.
- ntJoin은 Python 집합의 순서대로 스캐폴드 번호를 붙입니다. `PYTHONHASHSEED=0`으로 실행할 때마다 같게 했습니다.
- ntJoin에서 고친 곳: `get_adjusted_sequence`가 실제로 쓴 빈칸 길이를 저장해서, 겹침을 잘라 낸 뒤에도 AGP와 path 파일이 FASTA와 맞습니다.
- 원본과 달리 기본으로는 컨티그를 자르지 않습니다(`--no_cut`).
- 예제는 실제 효모 게놈으로 만들었습니다. `ports/ragtag/test_data/make_example.py`를 보세요.

## BUSCO

- BUSCO는 여러 작업을 차례로 돌리므로 화면을 따로 만들었습니다 (`app/studio/busco/`). `ports/busco/busco`는 원본 Python 코드이고, Windows와 Mac에서 달라지는 부분은 `_portable.py`에 모았습니다: 프로세스 대신 스레드, 하드 링크, LF 줄 끝, 임시 파일 이름. 리눅스에서 `BUSCO_THREADS=1`로 실행하면 같은 길을 타므로 대부분을 리눅스에서 시험할 수 있습니다.
- `bbstats`는 Java 프로그램 `stats.sh`를 대신합니다. MetaEuk는 단계를 셸 스크립트로 실행해서, Windows에는 작은 BusyBox를 `sh.exe`로 넣었습니다.
- Augustus: Perl 스크립트 `gff2gbSmallDNA.pl`과 `new_species.pl`은 `_augustus_scripts.py`가 대신하며 결과가 같습니다. `optimize_augustus.pl`(BUSCO의 `--long`)은 옮기지 않았습니다.
- Augustus는 학습한 값을 자기 설정 폴더에 씁니다. 그래서 실행마다 저장 폴더 안에 복사본(`augustus_config`, 끝나면 지움)을 만들고, 필요한 종만 `species.zip`에서 풉니다.
- Augustus의 결과는 C 라이브러리의 난수와 값이 같은 항목의 순서에 따라 달라집니다. `glibc_rand.h`와 `stable_qsort.c`가 리눅스와 같은 값을 줍니다.
- Augustus의 `pp_scoring.cc`는 map의 첫 항목보다 앞으로 반복자를 옮겼습니다. GCC 라이브러리에서는 넘어가지만 clang 라이브러리에서는 죽습니다. 패치에서 고쳤습니다.
- BLAST는 경로에 빈칸이 있으면 파일 이름이 둘인 것으로 봅니다. 그래서 저장 폴더에서 실행하고 상대 경로를 줍니다. `makeblastdb`는 마지막에 전체 경로로 결과를 확인하다가, 데이터베이스가 온전한데도 오류를 냅니다. BUSCO가 이 오류 하나만 받아들입니다.
- BLAST는 `BLAST_USAGE_REPORT=false`가 없으면 실행할 때마다 NCBI에 알립니다. 여기서는 끄고 실행합니다.
- Windows용 BLAST 옆에 있는 NCBI의 manifest 파일을 바꿔서, 경로에 한글이 있어도 됩니다.
- SEPP와 pplacer는 Windows용이 없습니다. 그래서 Windows의 자동 선택은 세균, 고세균, 진핵생물 데이터셋만 비교합니다.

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
