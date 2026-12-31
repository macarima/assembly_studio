Assembly Studio 0.5 (Windows 10/11, 64-bit)
Runs programs for read preprocessing, genome assembly, polishing, post-processing and assessment from one window. No installation and no WSL needed.

[Start]
1. Unpack the whole ZIP file, for example to D:\AssemblyStudio.
2. Run AssemblyStudio.exe and choose a program in the list on the left.
   If "Windows protected your PC" appears, click [More info] > [Run anyway]. It appears because the program has no code signature.

[Programs]
The list on the left has five sections, in the order of the work.
- Preprocessing: fastp (cleans short reads), FastQC (checks read quality), GenomeScope (genome size and heterozygosity from k-mers)
- Assembly: NextDenovo, wtdbg2, Flye (long reads)
- Polishing: NextPolish (short and long reads), Racon (long reads)
- Post-processing / Scaffolding: purge_dups (removes duplicated sequence from a diploid assembly, with long reads)
- Genome assessment: BUSCO (completeness of a genome, protein set or transcriptome)
When a step is done, buttons below the result hand it to the next program.

[Language]
Choose 한국어 (Korean) or English under [언어 / Language] at the lower left. You can switch during a run, and the choice is
remembered. At first the program opens in Korean on a Korean computer and in English on any other.

[First try]
Click [Try the example], choose an output folder and click the start button. These results are normal:
- fastp: 112,428 reads, Q30 about 94 %
- FastQC: 2 files, no failed check
- GenomeScope: genome size about 113.5 kb
- NextDenovo: 1 contig, about 305 kb
- NextPolish: 2 contigs, about 111.5 kb
- wtdbg2: 1 contig, about 301 kb
- Flye: 4 contigs, about 417 kb
- Racon: 2 contigs, about 111.3 kb
- purge_dups: 2 contigs left of 3, 250,010 bp (simulated data)
With several threads, wtdbg2 and Flye give a slightly different result in each run. It is the same on Linux.

[Your data]
- Drop the read files (FASTA/FASTQ, .gz allowed) on the list, then set read type, expected genome size and output folder.
- Use a new output folder for each run, on an SSD with plenty of free space. Intermediate files can be larger than the input.
- If memory runs short, lower "Parallel jobs" or the threads.
- A run that is about to use up the memory of the PC is stopped. [Stop when memory runs short] at the lower left turns this off.
- After a stop or an error, start again with the same output folder: finished steps are skipped.
- After an assembly, [Continue in NextPolish] below the result polishes it. A new output folder inside the first one is filled in.
- GenomeScope needs accurate reads (Illumina, HiFi). For ploidy 4 and above the estimate is unstable when the peaks are not clear:
  always look at the plots of the report.
- Racon keeps all reads in memory: about 2 to 3 times the size of the unpacked reads.
- Large genomes have not been tested yet.
- If the path of the program has letters other than English ones, FastQC copies its Java (about 50 MB) once to
  %LOCALAPPDATA%\AssemblyStudio.

[BUSCO]
- First download a dataset in the [ODB datasets] tab. Choose the lineage closest to your organism. If you have datasets already,
  click [Use datasets in a folder…]. Datasets and jobs of BUSCO Studio are taken over; BUSCO Studio is no longer needed.
- Add jobs on the left and press [Start]: they run from top to bottom. Results of several jobs can be saved as one HTML report.
- The HTML report is written in the language of the window. For a report in Korean or English, choose it under [언어 / Language] at the
  lower left, select the finished job and click [Open report]; BUSCO does not run again. Files made with [Save HTML report…] keep
  their language, so you can save one in each.
- [Assess with BUSCO] below the result of an assembly or polishing run fills in the job.
- [Automatic] compares the datasets of bacteria, archaea and eukaryotes. For a result you can publish, choose the closest lineage yourself.
- Genes of eukaryotes are found with miniprot. MetaEuk and Augustus are in the advanced settings. Augustus takes much longer.
- To test: examples\busco\bacteria.fna with bacteria_odb12.2 gives C:20.7%, eukaryota.fna with eukaryota_odb12.2 gives C:7.2%.
  These are small pieces of genomes, so the low values are right.

[purge_dups]
- For assemblies of diploid genomes whose two copies differ: parts assembled twice (haplotigs) and overlapping contig ends are
  removed, so that the assembly is not longer than the genome. Do not use it for bacteria, other haploids or inbred lines.
- Run it after polishing, with the long reads of the assembly: [Continue in purge_dups] below the result fills in the form.
  Short reads cannot be used.
- Always look at the plot under [Open report]. The dashed "mid" line belongs in the valley between the haploid peak (left) and the
  diploid peak (right). If there is only one peak, the automatic cutoffs can be wrong and too much or too little is removed.
- To correct them, enter low, mid and high in the advanced settings and start again with the same output folder > [Resume]. The
  alignments are not repeated.
- Contigs that are mostly deeper than "high" are removed too. This can be chloroplasts and mitochondria: they are in haplotigs.fasta, or
  turn on [Keep contigs of very high depth].
- With [Only cut at the ends of contigs], "_1" is added to the names of the contigs, as the original does.
- To check the result, compare the duplicated genes (D) in BUSCO before and after: D should go down and C stay about the same.

[Saved settings and setting files]
- [Save…] under [Saved settings] saves the current settings under a name; choose the name in the list to apply them.
  Read files and output folder are not saved. Of the numbers filled in automatically, such as jobs and threads,
  only those you changed are saved.
  Place: %LOCALAPPDATA%\AssemblyStudio\presets.json
- [Load setting file…] loads your own run.cfg of NextDenovo or NextPolish, together with its lists of reads (fofn).
  Items without a field go unchanged into [Additional run.cfg items] in the advanced settings. You can also write there.
  If the file was made for another computer, the program offers to adjust jobs, threads and memory to this one.
- The other programs have no setting file of their own: load a .json file made with [Export to file…], or the studio.json
  of an earlier output folder.

[Result files] (in the output folder)
- fastp: fastp_out\*.clean.fastq.gz, report *.html
- FastQC: fastqc_out\index.html
- GenomeScope: genomescope_out\genomescope.html
- NextDenovo: 01_rundir\03.ctg_graph\nd.asm.fasta
- NextPolish: 01_rundir\genome.nextpolish.fasta
- wtdbg2: wtdbg2_out\asm.cns.fa
- Flye: assembly.fasta
- Racon: racon_out\racon.fasta
- purge_dups: purge_dups_out\purged.fasta, removed sequence haplotigs.fasta, report coverage.html

[If it does not start]
Run diagnose.cmd to see the error message.

[Licenses]
The programs were changed to run on Windows. Their complete changed source is in the source\ folder.
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- fastp: MIT. https://github.com/OpenGene/fastp
- FastQC: GPLv3. https://github.com/s-andrews/FastQC (runs on OpenJDK 21, GPLv2 with Classpath Exception)
- GenomeScope 2.0: Apache 2.0. https://github.com/tbenavi1/genomescope2.0 (R code rewritten in Python)
- KMC: GPLv3. https://github.com/refresh-bio/KMC
- Racon: MIT. https://github.com/isovic/racon
- purge_dups: MIT. https://github.com/dfguan/purge_dups
- The licenses of minimap2, samtools and others that come with them are in the folders under engines\.
- BUSCO: MIT. https://gitlab.com/ezlab/busco   miniprot: MIT, MetaEuk, Prodigal: GPLv3, HMMER: BSD
- Augustus: Artistic License. https://github.com/Gaius-Augustus/Augustus   NCBI BLAST+: public domain
- sh.exe (BusyBox for Windows): GPLv2, source in source\busybox-w32-src.zip
- Python: PSF License, PySide6/Qt: LGPLv3, psutil, numpy, pandas: BSD, Biopython: BSD, requests: Apache 2.0.
- Assembly Studio: GPLv3.
