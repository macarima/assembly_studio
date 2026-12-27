Assembly Studio 0.2.4 (Windows 10/11, 64-bit)
Runs NextDenovo, NextPolish, wtdbg2 and Flye from one window. No installation and no WSL needed.

[Start]
1. Unpack the whole ZIP file, for example to D:\AssemblyStudio.
2. Run AssemblyStudio.exe and choose a program in the list on the left.
   If "Windows protected your PC" appears, click [More info] > [Run anyway]. It appears because the program has no code signature.

[Language]
Choose 한국어 (Korean) or English under [언어 / Language] at the lower left. You can switch during a run, and the choice is
remembered. At first the program opens in Korean on a Korean computer and in English on any other.

[First try]
Click [Try the example], choose an output folder and click the start button. These results are normal:
- NextDenovo: 1 contig, about 305 kb
- NextPolish: 2 contigs, about 111.5 kb
- wtdbg2: 1 contig, about 301 kb
- Flye: 4 contigs, about 417 kb
With several threads, wtdbg2 and Flye give a slightly different result in each run. It is the same on Linux.

[Your data]
- Drop the read files (FASTA/FASTQ, .gz allowed) on the list, then set read type, expected genome size and output folder.
- Use a new output folder for each run, on an SSD with plenty of free space. Intermediate files can be larger than the input.
- If memory runs short, lower "Parallel jobs" or the threads.
- After a stop or an error, start again with the same output folder: finished steps are skipped.
- After an assembly, [Continue in NextPolish] below the result polishes it.
- Large genomes have not been tested yet.

[Saved settings and setting files]
- [Save…] under [Saved settings] saves the current settings under a name; choose the name in the list to apply them.
  Read files and output folder are not saved. Of the numbers filled in automatically, such as jobs and threads,
  only those you changed are saved.
  Place: %LOCALAPPDATA%\AssemblyStudio\presets.json
- [Load setting file…] loads your own run.cfg of NextDenovo or NextPolish, together with its lists of reads (fofn).
  Items without a field go unchanged into [Additional run.cfg items] in the advanced settings. You can also write there.
  If the file was made for another computer, the program offers to adjust jobs, threads and memory to this one.
- wtdbg2 and Flye have no setting file of their own: load a .json file made with [Export to file…], or the studio.json
  of an earlier output folder.

[Result files] (in the output folder)
- NextDenovo: 01_rundir\03.ctg_graph\nd.asm.fasta
- NextPolish: 01_rundir\genome.nextpolish.fasta
- wtdbg2: wtdbg2_out\asm.cns.fa
- Flye: assembly.fasta

[If it does not start]
Run diagnose.cmd to see the error message.

[Licenses]
The four programs were changed to run on Windows. Their complete changed source is in the source\ folder.
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- The licenses of minimap2, samtools and others that come with them are in the folders under engines\.
- Python: PSF License, PySide6/Qt: LGPLv3, psutil: BSD.
- Assembly Studio: GPLv3.
