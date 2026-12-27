Assembly Studio 0.2.4 (Windows 10/11, 64비트)
NextDenovo, NextPolish, wtdbg2, Flye를 창 하나에서 골라 실행합니다. 설치나 WSL은 필요 없습니다.

[실행]
1. ZIP 파일의 압축을 모두 풉니다. (예: D:\AssemblyStudio)
2. AssemblyStudio.exe 를 실행하고 왼쪽 목록에서 프로그램을 고릅니다.
   "Windows의 PC 보호" 창이 뜨면 [추가 정보] > [실행]을 누르세요. 코드 서명이 없어서 나오는 창입니다.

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

[실제 데이터]
- 리드 파일(FASTA/FASTQ, .gz 가능)을 끌어다 놓고, 리드 종류와 예상 게놈 크기, 저장 폴더를 정합니다.
- 저장 폴더는 실행마다 새 폴더를 쓰고, 빈 공간이 넉넉한 SSD에 두는 것이 좋습니다. 중간 파일이 입력보다 커질 수 있습니다.
- 메모리가 부족하면 "동시에 실행할 작업 수"나 스레드 수를 줄이세요.
- 중지하거나 오류로 멈춰도, 같은 저장 폴더로 다시 시작하면 끝난 단계는 건너뜁니다.
- 조립이 끝나면 결과 아래의 [NextPolish에서 이어서 다듬기]로 바로 다듬을 수 있습니다.
- 큰 게놈은 아직 시험하지 않았습니다.

[자주 쓰는 설정과 설정 파일]
- [자주 쓰는 설정]의 [저장…]을 누르면 지금 설정에 이름을 붙여 저장하고, 목록에서 고르면 바로 적용합니다.
  리드 파일과 저장 폴더는 저장하지 않습니다. 작업 수, 스레드 수처럼 자동으로 채워진 값은 직접 고친 것만 저장합니다.
  저장 위치: %LOCALAPPDATA%\AssemblyStudio\presets.json
- [설정 파일 불러오기…]로 직접 쓴 NextDenovo, NextPolish의 run.cfg를 불러올 수 있습니다. 리드 목록(fofn)도 함께 읽습니다.
  칸이 없는 항목은 고급 설정의 [run.cfg 추가 항목]에 그대로 들어갑니다. 여기에 직접 적어도 됩니다.
  다른 컴퓨터에 맞춘 파일이면 작업 수, 스레드 수, 메모리를 이 컴퓨터에 맞게 바꿀지 묻습니다.
- wtdbg2와 Flye는 원래 설정 파일이 없어서, [파일로 내보내기…]로 만든 .json 파일이나 이전 저장 폴더의 studio.json을 불러옵니다.

[결과 파일] (저장 폴더 안)
- NextDenovo: 01_rundir\03.ctg_graph\nd.asm.fasta
- NextPolish: 01_rundir\genome.nextpolish.fasta
- wtdbg2: wtdbg2_out\asm.cns.fa
- Flye: assembly.fasta

[실행이 안 될 때]
diagnose.cmd 를 실행하면 오류 내용이 보입니다.

[라이선스]
네 프로그램은 윈도우용으로 수정한 것이며, 수정한 전체 소스는 source\ 폴더에 있습니다.
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- 함께 쓰는 minimap2, samtools 등의 라이선스는 engines\ 아래 각 폴더에 있습니다.
- Python: PSF License, PySide6/Qt: LGPLv3, psutil: BSD.
- Assembly Studio: GPLv3.
