# Programs of BUSCO for Apple silicon

`macos/build.sh macos-arm64 OUT zlib busco` builds bbstats, augustus and etraining. The others are the ones of bioconda, because SEPP and pplacer
have no other build for the Mac.

1. ENV: a conda environment made with micromamba, `--platform osx-arm64`, channels conda-forge and bioconda:
   `miniprot=0.18 prodigal=2.6.3 metaeuk=7.bba0d80 dendropy llvm-openmp gsl=2.8`
2. HMMER: hmmsearch, hmmalign and hmmbuild of `hmmer-3.4-haef7865_3` (the newest build needs MPI);
   PPLACER: pplacer of `pplacer-1.1.alpha22-hc5748a4_0` (alpha23 is built for macOS 26)
3. SEPP: site-packages with bioconda's `sepp` 4.5.5 (noarch) and dendropy
4. `ports/busco/fetch.sh ports/busco/build/src blast-macos-arm64`: NCBI's makeblastdb and tblastn, made for macOS 14 or later
5. `ports/busco/mac/programs.py ENV HMMER PPLACER SEPP OUT/busco/bin ports/busco/build/src/blast-macos-arm64 PROGRAMS`

PROGRAMS is an argument of `macos/package.py`.
