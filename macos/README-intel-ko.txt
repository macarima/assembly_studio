Assembly Studio 0.2.4 (macOS 12 이상, 인텔 맥)
NextDenovo, NextPolish, wtdbg2, Flye를 창 하나에서 골라 실행합니다. 설치나 가상 머신은 필요 없습니다.

[실행]
1. AssemblyStudio.app 을 "응용 프로그램" 폴더로 옮기고 더블클릭합니다.
2. 처음에 "확인할 수 없습니다"라는 창이 뜨면 창을 닫고, 버전에 맞는 곳에서 [확인 없이 열기]를 누르세요.
   - macOS 12: 시스템 환경설정 > 보안 및 개인 정보 보호 > 일반
   - macOS 13 이상: 시스템 설정 > 개인정보 보호 및 보안 > 아래쪽
   애플에 등록한 개발자 서명이 없어서 나오는 창이며, 한 번만 하면 됩니다.
   그래도 열리지 않으면 터미널에서 다음 명령을 한 번 실행하세요.
   xattr -dr com.apple.quarantine /Applications/AssemblyStudio.app
3. 문서, 다운로드, 외장 디스크 폴더의 파일을 쓰면 접근을 허용할지 묻는 창이 뜹니다. 허용을 누르세요.

[언어]
왼쪽 아래의 [언어 / Language]에서 한국어와 English를 고릅니다. 실행 중에도 바꿀 수 있고, 다음에 열 때도 그대로입니다.
처음에는 컴퓨터가 한국어이면 한국어로, 아니면 영어로 열립니다.

[처음 시험해 보기]
[예제로 시험]을 누르고 저장 폴더를 고른 뒤 시작 버튼을 누르세요. 대략 다음과 같으면 정상입니다.
- NextDenovo: 컨티그 1개, 약 305 kb
- NextPolish: 컨티그 2개, 약 111.5 kb
- wtdbg2: 컨티그 1개, 약 301 kb
- Flye: 컨티그 4개, 약 417 kb
wtdbg2와 Flye는 스레드를 여러 개 쓰면 실행할 때마다 결과가 조금씩 다릅니다. 리눅스에서도 같습니다.

[메모리]
- 처음에 채워지는 설정값은 맥의 메모리에서 4 GB를 남겨 두고 계산한 것입니다.
- 실행 중에는 아래쪽에 지금 쓰는 메모리와 최대값이 보입니다.
- 작업이 전체 메모리의 85%를 넘게 쓰면 스스로 중지합니다. 왼쪽 아래의 [메모리 부족 시 자동 중지]로 끌 수 있습니다.
  이때는 동시에 실행할 작업 수나 스레드 수를 줄이고 같은 저장 폴더로 이어서 실행하세요.
- Flye는 교정하지 않은 CLR/RS와 구형 ONT 리드에서 작은 게놈도 3~5 GB를 씁니다. 16 GB 맥에서는 다른 프로그램을 닫고 실행하세요.

[실제 데이터]
- 리드 파일(FASTA/FASTQ, .gz 가능)을 끌어다 놓고, 리드 종류와 예상 게놈 크기, 저장 폴더를 정합니다.
- 저장 폴더는 실행마다 새 폴더를 쓰고, 빈 공간이 넉넉한 SSD에 두는 것이 좋습니다. 중간 파일이 입력보다 커질 수 있습니다.
- iCloud나 Dropbox처럼 동기화되는 폴더는 저장 폴더로 쓰지 마세요.
- 중지하거나 오류로 멈춰도, 같은 저장 폴더로 다시 시작하면 끝난 단계는 건너뜁니다.
- 큰 게놈은 아직 시험하지 않았습니다.

[자주 쓰는 설정과 설정 파일]
- [자주 쓰는 설정]의 [저장…]을 누르면 지금 설정에 이름을 붙여 저장하고, 목록에서 고르면 바로 적용합니다.
  리드 파일과 저장 폴더는 저장하지 않습니다. 작업 수, 스레드 수처럼 자동으로 채워진 값은 직접 고친 것만 저장합니다.
  저장 위치: ~/Library/Application Support/AssemblyStudio/presets.json
- [설정 파일 불러오기…]로 직접 쓴 NextDenovo, NextPolish의 run.cfg를 불러올 수 있습니다. 리드 목록(fofn)도 함께 읽습니다.
  칸이 없는 항목은 고급 설정의 [run.cfg 추가 항목]에 그대로 들어갑니다. 여기에 직접 적어도 됩니다.
  다른 컴퓨터에 맞춘 파일이면 작업 수, 스레드 수, 메모리를 이 컴퓨터에 맞게 바꿀지 묻습니다.
- wtdbg2와 Flye는 원래 설정 파일이 없어서, [파일로 내보내기…]로 만든 .json 파일이나 이전 저장 폴더의 studio.json을 불러옵니다.

[결과 파일] (저장 폴더 안)
- NextDenovo: 01_rundir/03.ctg_graph/nd.asm.fasta
- NextPolish: 01_rundir/genome.nextpolish.fasta
- wtdbg2: wtdbg2_out/asm.cns.fa
- Flye: assembly.fasta

[실행이 안 될 때]
터미널에서 다음을 실행하면 오류 내용이 보입니다.
/Applications/AssemblyStudio.app/Contents/MacOS/AssemblyStudio

[라이선스]
네 프로그램은 맥용으로 수정한 것이며, 수정한 전체 소스는 https://github.com/macarima/assembly_studio 의 ports/ 폴더에 있습니다.
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- 함께 쓰는 minimap2, samtools, zlib 등의 라이선스는 앱 안의 Contents/Resources/engines 와 licenses 에 있습니다.
- Python: PSF License, PySide6/Qt: LGPLv3, psutil: BSD.
- Assembly Studio: GPLv3.
