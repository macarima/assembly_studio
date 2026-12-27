Assembly Studio 0.2.4 (macOS 12 or later, Intel Macs)
Runs NextDenovo, NextPolish, wtdbg2 and Flye from one window. No installation and no virtual machine needed.

[Start]
1. Move AssemblyStudio.app to the Applications folder and double-click it.
2. If macOS says that it cannot verify the app, close the message and click [Open Anyway]:
   - macOS 12: System Preferences > Security & Privacy > General
   - macOS 13 or later: System Settings > Privacy & Security, near the bottom
   The message appears because the app is not signed by a developer registered with Apple. This is needed only once.
   If the app still does not open, run this once in Terminal:
   xattr -dr com.apple.quarantine /Applications/AssemblyStudio.app
3. macOS asks before the app uses files in Documents, Downloads or on external disks. Click Allow.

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

[Memory]
- The settings filled in at first leave 4 GB of the Mac's memory free.
- During a run, the bottom line shows the memory in use and the peak.
- A run that uses more than 85% of all memory is stopped. [Stop when memory runs short] at the lower left turns this off.
  If that happens, lower the parallel jobs or threads and resume with the same output folder.
- Flye needs 3 to 5 GB for uncorrected CLR/RS and older ONT reads, even with a small genome. On a 16 GB Mac, close other programs first.

[Your data]
- Drop the read files (FASTA/FASTQ, .gz allowed) on the list, then set read type, expected genome size and output folder.
- Use a new output folder for each run, on an SSD with plenty of free space. Intermediate files can be larger than the input.
- Do not use a synchronized folder (iCloud, Dropbox) as output folder.
- After a stop or an error, start again with the same output folder: finished steps are skipped.
- After an assembly, [Continue in NextPolish] below the result polishes it.
- Large genomes have not been tested yet.

[Saved settings and setting files]
- [Save…] under [Saved settings] saves the current settings under a name; choose the name in the list to apply them.
  Read files and output folder are not saved. Of the numbers filled in automatically, such as jobs and threads,
  only those you changed are saved.
  Place: ~/Library/Application Support/AssemblyStudio/presets.json
- [Load setting file…] loads your own run.cfg of NextDenovo or NextPolish, together with its lists of reads (fofn).
  Items without a field go unchanged into [Additional run.cfg items] in the advanced settings. You can also write there.
  If the file was made for another computer, the program offers to adjust jobs, threads and memory to this one.
- wtdbg2 and Flye have no setting file of their own: load a .json file made with [Export to file…], or the studio.json
  of an earlier output folder.

[Result files] (in the output folder)
- NextDenovo: 01_rundir/03.ctg_graph/nd.asm.fasta
- NextPolish: 01_rundir/genome.nextpolish.fasta
- wtdbg2: wtdbg2_out/asm.cns.fa
- Flye: assembly.fasta

[If it does not start]
Run this in Terminal to see the error message:
/Applications/AssemblyStudio.app/Contents/MacOS/AssemblyStudio

[Licenses]
The four programs were changed to run on the Mac. Their complete changed source is in ports/ of https://github.com/macarima/assembly_studio
- NextDenovo, NextPolish (Copyright Nextomics): GPLv3. https://github.com/Nextomics
- wtdbg2: GPLv3. https://github.com/ruanjue/wtdbg2
- Flye: BSD-3-Clause. https://github.com/mikolmogorov/Flye
- The licenses of minimap2, samtools, zlib and others are in Contents/Resources/engines and licenses inside the app.
- Python: PSF License, PySide6/Qt: LGPLv3, psutil: BSD.
- Assembly Studio: GPLv3.
