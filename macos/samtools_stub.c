/* samtools subcommands that NextPolish does not use */
#include <stdio.h>
static int none(const char *cmd) { fprintf(stderr, "[ERROR] samtools %s is not part of this build\n", cmd); return 1; }
int main_split(int argc, char **argv) { return none("split"); }
int bam_tview_main(int argc, char **argv) { return none("tview"); }
