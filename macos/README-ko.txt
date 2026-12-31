Assembly Studio 0.5 (macOS 12 이상, 애플 실리콘 M1/M2/M3/M4...)
리드 전처리, 게놈 조립, 다듬기(Polishing), 후처리, 완성도 평가 프로그램을 창 하나에서 골라 실행합니다. 설치나 가상 머신은 필요 없습니다.

[실행]
1. AssemblyStudio.app 을 "응용 프로그램" 폴더로 옮기고 더블클릭합니다.
2. 처음에 "확인할 수 없습니다"라는 창이 뜨면 창을 닫고,
   시스템 설정 > 개인정보 보호 및 보안 > 아래쪽의 [확인 없이 열기]를 누르세요.
   애플에 등록한 개발자 서명이 없어서 나오는 창이며, 한 번만 하면 됩니다.
   그래도 열리지 않으면 터미널에서 다음 명령을 한 번 실행하세요.
   xattr -dr com.apple.quarantine /Applications/AssemblyStudio.app
3. 문서, 다운로드, 외장 디스크 폴더의 파일을 쓰면 접근을 허용할지 묻는 창이 뜹니다. 허용을 누르세요.

[프로그램]
왼쪽 목록이 작업 순서대로 다섯 부분으로 나뉘어 있습니다.
- 전처리: fastp (숏리드 정리), FastQC (리드 품질 검사), GenomeScope (k-mer로 게놈 크기와 이형접합도 추정)
- 조립: NextDenovo, wtdbg2, Flye (롱리드)
- 다듬기: NextPolish (숏리드, 롱리드), Racon (롱리드)
- 후처리/스캐폴딩: purge_dups (이배체 조립 결과에 두 번 들어간 서열 빼기, 롱리드 사용)
- 게놈 평가: BUSCO (게놈, 단백질, 전사체의 완성도)
한 단계가 끝나면 결과 아래의 버튼으로 다음 프로그램에 결과를 넘길 수 있습니다.

[언어]
왼쪽 아래의 [언어 / Language]에서 한국어와 English를 고릅니다. 실행 중에도 바꿀 수 있고, 다음에 열 때도 그대로입니다.
처음에는 컴퓨터가 한국어이면 한국어로, 아니면 영어로 열립니다.

[처음 시험해 보기]
[예제로 시험]을 누르고 저장 폴더를 고른 뒤 시작 버튼을 누르세요. 대략 다음과 같으면 정상입니다.
- fastp: 리드 112,428개, Q30 약 94 %
- FastQC: 파일 2개, 실패 항목 없음
- GenomeScope: 게놈 크기 약 113.5 kb
- NextDenovo: 컨티그 1개, 약 305 kb
- NextPolish: 컨티그 2개, 약 111.5 kb
- wtdbg2: 컨티그 1개, 약 301 kb
- Flye: 컨티그 4개, 약 417 kb
- Racon: 컨티그 2개, 약 111.3 kb
- purge_dups: 컨티그 3개 중 2개가 남고 250,010 bp (모의 데이터)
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
- GenomeScope에는 정확한 리드(Illumina, HiFi)가 필요합니다. 배수성 4 이상은 봉우리가 뚜렷하지 않으면 추정값이 흔들리니
  보고서의 그림을 꼭 확인하세요.
- Racon은 리드 전체를 메모리에 올립니다. 압축을 푼 리드 크기의 2~3배 정도 메모리가 필요합니다.
- 큰 게놈은 아직 시험하지 않았습니다.

[BUSCO]
- 먼저 [ODB 데이터셋] 탭에서 데이터셋을 받으세요. 분석할 생물에 가장 가까운 분류를 고릅니다. 이미 받아 둔 데이터가 있으면
  [직접 받은 데이터 위치 지정 (폴더)…]을 누르세요. BUSCO Studio에서 쓰던 데이터셋과 작업 목록은 그대로 가져오므로 BUSCO Studio는 더 필요 없습니다.
- 왼쪽에서 작업을 추가하고 [시작]을 누르면 위에서부터 차례로 실행합니다. 여러 작업의 결과를 HTML 리포트 하나로 저장할 수 있습니다.
- HTML 리포트는 화면 언어로 만들어집니다. 영문 리포트가 필요하면 왼쪽 아래의 [언어 / Language]를 English로 바꾸고, 끝난 작업을 골라
  [Open report]를 누르세요. BUSCO를 다시 실행하지 않아도 됩니다. [Save HTML report…]로 저장한 파일은 나중에 언어를 바꿔도 그대로이므로,
  한글판과 영문판을 따로 저장해 둘 수 있습니다.
- 조립이나 다듬기 결과 아래의 [BUSCO로 완성도 평가]를 누르면 작업 칸이 채워집니다.
- [자동 선택]은 가장 가까운 분류를 찾고, 그 데이터셋을 실행 중에 내려받습니다.
- 진핵생물 유전자는 miniprot으로 찾습니다. 고급 설정에서 MetaEuk나 Augustus를 고를 수 있습니다. Augustus는 훨씬 오래 걸립니다. Augustus는 macOS 14 이상에서 쓸 수 있습니다.
- 시험: examples/busco/bacteria.fna 를 bacteria_odb12.2로 분석하면 C:20.7%, eukaryota.fna 를 eukaryota_odb12.2로 분석하면 C:7.2%가 나옵니다.
  게놈의 작은 조각이라 값이 낮은 것이 정상입니다.
  앱 안의 Contents/Resources/examples 에 있습니다.

[purge_dups]
- 두 벌의 서열 차이가 큰 이배체 게놈의 조립 결과에 씁니다. 두 번 조립된 부분(haplotig)과 컨티그 끝의 겹침을 빼서, 조립 결과가
  실제 게놈보다 길어지지 않게 합니다. 세균 같은 반수체나 순계에는 쓰지 마세요.
- 다듬기가 끝난 뒤 조립에 쓴 롱리드로 실행합니다. 결과 아래의 [purge_dups에서 이어서 중복 제거]를 누르면 칸이 채워집니다.
  숏리드는 쓸 수 없습니다.
- [보고서 열기]의 그래프를 꼭 확인하세요. "중간" 점선이 반수체 봉우리(왼쪽)와 이배체 봉우리(오른쪽) 사이의 골에 있어야 합니다.
  봉우리가 하나뿐이면 자동으로 정한 기준값이 틀려서 너무 많이 빼거나 덜 뺄 수 있습니다.
- 기준값을 고치려면 고급 설정에 낮음, 중간, 높음을 넣고 같은 저장 폴더로 시작해 [이어서 실행]을 누르세요. 정렬은 다시 하지 않습니다.
- 깊이가 대부분 "높음"을 넘는 컨티그도 빠집니다. 엽록체나 미토콘드리아일 수 있습니다. 빠진 서열은 haplotigs.fasta에 있고,
  [깊이가 아주 높은 컨티그도 남기기]를 켜면 남습니다.
- [컨티그 끝의 중복만 빼기]를 켜면 원본 프로그램처럼 컨티그 이름 뒤에 "_1"이 붙습니다.
- 결과를 확인하려면 전후의 BUSCO에서 중복 유전자(D)를 비교하세요. D는 줄고 C는 거의 그대로여야 합니다.

[자주 쓰는 설정과 설정 파일]
- [자주 쓰는 설정]의 [저장…]을 누르면 지금 설정에 이름을 붙여 저장하고, 목록에서 고르면 바로 적용합니다.
  리드 파일과 저장 폴더는 저장하지 않습니다. 작업 수, 스레드 수처럼 자동으로 채워진 값은 직접 고친 것만 저장합니다.
  저장 위치: ~/Library/Application Support/AssemblyStudio/presets.json
- [설정 파일 불러오기…]로 직접 쓴 NextDenovo, NextPolish의 run.cfg를 불러올 수 있습니다. 리드 목록(fofn)도 함께 읽습니다.
  칸이 없는 항목은 고급 설정의 [run.cfg 추가 항목]에 그대로 들어갑니다. 여기에 직접 적어도 됩니다.
  다른 컴퓨터에 맞춘 파일이면 작업 수, 스레드 수, 메모리를 이 컴퓨터에 맞게 바꿀지 묻습니다.
- 나머지 프로그램은 원래 설정 파일이 없어서, [파일로 내보내기…]로 만든 .json 파일이나 이전 저장 폴더의 studio.json을 불러옵니다.

[결과 파일] (저장 폴더 안)
- fastp: fastp_out/*.clean.fastq.gz, 보고서 *.html
- FastQC: fastqc_out/index.html
- GenomeScope: genomescope_out/genomescope.html
- NextDenovo: 01_rundir/03.ctg_graph/nd.asm.fasta
- NextPolish: 01_rundir/genome.nextpolish.fasta
- wtdbg2: wtdbg2_out/asm.cns.fa
- Flye: assembly.fasta
- Racon: racon_out/racon.fasta
- purge_dups: purge_dups_out/purged.fasta, 빼낸 서열 haplotigs.fasta, 보고서 coverage.html

[실행이 안 될 때]
터미널에서 다음을 실행하면 오류 내용이 보입니다.
/Applications/AssemblyStudio.app/Contents/MacOS/AssemblyStudio

[라이선스]
각 프로그램은 맥용으로 수정한 것이며, 수정한 전체 소스는 https://github.com/macarima/assembly_studio 의 ports/ 폴더에 있습니다.
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- fastp: MIT. https://github.com/OpenGene/fastp
- FastQC: GPLv3. https://github.com/s-andrews/FastQC (OpenJDK 21, GPLv2 + Classpath Exception으로 실행)
- GenomeScope 2.0: Apache 2.0. https://github.com/tbenavi1/genomescope2.0 (R 코드를 Python으로 옮긴 것)
- KMC: GPLv3. https://github.com/refresh-bio/KMC
- Racon: MIT. https://github.com/isovic/racon
- purge_dups: MIT. https://github.com/dfguan/purge_dups
- 함께 쓰는 minimap2, samtools, sse2neon, zlib 등의 라이선스는 앱 안의 Contents/Resources/engines 와 licenses 에 있습니다.
- BUSCO: MIT. https://gitlab.com/ezlab/busco   miniprot: MIT, MetaEuk, Prodigal: GPLv3, HMMER: BSD
- Augustus: Artistic License. https://github.com/Gaius-Augustus/Augustus   NCBI BLAST+: public domain
- SEPP, pplacer, GSL: GPLv3 (bioconda, conda-forge에서 가져옴)
- Python: PSF License, PySide6/Qt: LGPLv3, psutil, numpy, pandas: BSD, Biopython: BSD, requests: Apache 2.0.
- Assembly Studio: GPLv3.
