# Patches

English | [한국어](README.ko.md)

All of them are already applied in `ports/`. Use them to propose the changes to the original projects or to apply them to a new version.

- `01-flye-iterator.patch`: Flye built with libc++ stopped in the repeat stage. `BFIterator::operator[]` moved the iterator itself.
- `02-ctg_cns-memory.patch`: `ctg_cns.c` of NextDenovo and NextPolish reserved 10 places per node; now it starts with 2 and grows. One round of NextPolish on E. coli RS II 100x: 4.38 GB instead of 8.36 GB, same result.
- `03-flye-memory.patch`: less memory for the k-mer counter, the k-mer index and the correction stage of Flye. Apply it in the Flye source folder with `patch -p1`. The numbers are in [../testing.md](../testing.md).
- `04-wtdbg2-macos.patch`: changes needed to build wtdbg2 with clang and on macOS.
