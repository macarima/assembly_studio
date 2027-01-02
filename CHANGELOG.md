# Changes

English | [한국어](CHANGELOG.ko.md)

The three packages (Windows, macOS Apple silicon, macOS Intel) share the same version number and the same features from 0.2.3 on.

## 0.5 (in development)
- New section "Post-processing / Scaffolding" with purge_dups 1.2.6, on all three systems: removes sequence that a diploid assembly holds twice, by the depth of its long reads.
- [Continue in purge_dups] below the result of an assembly or polishing run fills in the form. The purged assembly goes on to BUSCO, or back to NextPolish and Racon.
- The report of purge_dups shows the read depth with the cutoffs. Cutoffs can be changed and tried again without repeating the alignments.
- Fixed in purge_dups: names of contigs with ":" or "-" gave wrong results, and it crashed when there was nothing to remove.
- New in the same section: RagTag 2.1.1 and ntJoin 1.1.7, on all three systems. They order and orient contigs along a related genome of chromosome level and join them into scaffolds. RagTag takes one reference, ntJoin several.
- The app measures how much the assembly differs from the reference and chooses the settings for it. If only a small part can be placed, it says so.
- [Continue in RagTag] and [Continue in ntJoin] below a result fill in the assembly; the scaffolds go on to BUSCO.
- Not included: RagTag's patch and merge. ntJoin cuts contigs only if this is turned on. Its AGP file now has the gap lengths of the FASTA file where overlaps were trimmed.
- Manuals: how to get the HTML report of BUSCO in Korean or English.
- Assembly: added hifiasm 0.25.0, on all three systems. It assembles PacBio HiFi or ONT R10 simplex reads and separates the haplotypes, on request with Hi-C or ultra-long ONT reads. Trio binning is not offered (it needs yak).
- The size of hifiasm's bloom filter follows the amount of reads. The original always starts with 16 GB, which suits a human genome; the result is the same.
- The other nine programs are the same as in 0.4.

## 0.4 (2026-12-30)
- New section "Genome assessment" with BUSCO 6.1.0 (Windows and Apple silicon; the Intel version does not have it yet). It takes over BUSCO Studio, which ends with 0.2.1: menu for ODB datasets, job queue, HTML report, now in Korean and English.
- [Assess with BUSCO] below the result of an assembly or polishing run hands it to BUSCO.
- BUSCO can predict genes with Augustus 3.6.0 (advanced settings). miniprot stays the default. On a Mac this needs macOS 14 or later. BUSCO's option `--long` is not offered.
- Windows: BUSCO can also check transcriptomes of prokaryotes.
- Datasets, folders and the list of jobs of BUSCO Studio are taken over at the first start.
- The other eight programs are the same as in 0.3.1.

## 0.3.1 (2026-12-30)
- [Continue in ...] below a result fills in a new output folder for the next program, inside the folder of the earlier run.
- If the chosen output folder holds results of another program, or results that the new run reads, the app offers a new folder inside it.
  Before, it only offered to start over; from NextDenovo to NextPolish that moved the assembly away, and the run failed.
- Windows: the suggested settings use 90% of the threads and leave 4 GB of memory to Windows. Before, they used all of both. You can still enter higher numbers.
- Windows: the app shows the memory of a run and stops it when the computer is about to run out, as on the Mac. With a page file of a fixed size, it also watches how much memory Windows can still hand out. The check box at the lower left turns this off.
- NextDenovo: with 5 Gb of reads or more, one parallel job is suggested for every 32 GB of memory. A PC with 64 GB got two jobs, which can each need 32 to 64 GB.
- NextDenovo: in the last step (`ctg_cns`), jobs running at the same time now share the free memory. Before, each one planned with all of it.

## 0.3 (2026-12-27)
- The program list is split into three sections: preprocessing, assembly and polishing.
- Preprocessing: added fastp 1.4.0, FastQC 0.13.0 and GenomeScope 2.1 (k-mers are counted by KMC 3.2.4). Their reports open in the browser.
- Polishing: added Racon 1.5.0.
- Buttons below a result hand it to the next program. Reads cleaned by fastp go to FastQC, GenomeScope and NextPolish, assemblies go to NextPolish and Racon.
- NextDenovo, NextPolish, wtdbg2 and Flye are the same as in 0.2.4.

## 0.2.4 (2026-12-27)
- The window, messages and manuals are available in Korean and English. Choose the language at the lower left, also during a run.
- At first the app follows the language of the computer: Korean on a Korean computer, English on any other.
- The four programs (engines) are the same as in 0.2.3.

## 0.2.3 (2026-12-26)
- Flye needs less memory: 3.4 GB instead of 10.5 GB for E. coli RS II 100x.
- Settings you use often can be saved under a name and loaded again.
- Loads `run.cfg` of NextDenovo and NextPolish, `.json` files exported from the app and the `studio.json` of an earlier run.

## 0.2.2 (2026-12-26, Windows)
- The contig correction (`ctg_cns`) of NextDenovo and NextPolish needs less memory. The results are the same.

## 0.2.1 (2026-12-26)
- Windows: fixed NextDenovo losing contigs when less than about 7.7 GB of memory was free.
- macOS: fixed Flye stopping in the repeat stage on real data, and reduced the memory of `ctg_cns`.
- First version for Intel Macs.

## 0.2 (2026-12-26)
- Added NextPolish, wtdbg2 and Flye, and a button that polishes a finished assembly in NextPolish.
- Windows: fixed an htslib problem that could lose data read from a pipe.
- First version for macOS on Apple silicon.

## 0.1 (2026-12-26)
- Native Windows port of NextDenovo and the first version of the window.

Do not use 0.2 or earlier, because of the problems listed above.
