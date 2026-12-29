# 패치

[English](README.md) | 한국어

모두 `ports/`에 이미 적용되어 있습니다. 원본에 제안하거나 새 버전에 다시 적용할 때 쓰세요.

- `01-flye-iterator.patch`: libc++에서 빌드한 Flye가 repeat 단계에서 멈추는 문제. `BFIterator::operator[]`가 반복자 자신을 움직였습니다.
- `02-ctg_cns-memory.patch`: NextDenovo와 NextPolish의 `ctg_cns.c`가 노드마다 10칸을 미리 잡던 것을 2칸에서 늘려 가도록 바꿨습니다. 대장균 RS II 100x NextPolish 1회: 8.36 GB에서 4.38 GB, 결과 같음.
- `03-flye-memory.patch`: Flye의 k-mer 계수기, k-mer 색인, 교정 단계의 메모리 절감. Flye 소스 폴더에서 `patch -p1`로 적용합니다. 수치는 [../testing.ko.md](../testing.ko.md)에 있습니다.
- `04-wtdbg2-macos.patch`: wtdbg2를 clang과 macOS에서 빌드하기 위한 변경.
