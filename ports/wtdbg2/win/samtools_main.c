/* The samtools commands that polishing needs: view, sort, merge, index. */
#include <stdio.h>
#include <string.h>
#include "htslib/hts.h"
#include "samtools.h"
#include "version.h"

int main_samview(int argc, char *argv[]);
int bam_sort(int argc, char *argv[]);
int bam_merge(int argc, char *argv[]);
int bam_index(int argc, char *argv[]);

const char *samtools_version(void) { return SAMTOOLS_VERSION; }

int main(int argc, char *argv[])
{
	const char *c = argc > 1 ? argv[1] : "";
	if (!strcmp(c, "view")) return main_samview(argc - 1, argv + 1);
	if (!strcmp(c, "sort")) return bam_sort(argc - 1, argv + 1);
	if (!strcmp(c, "merge")) return bam_merge(argc - 1, argv + 1);
	if (!strcmp(c, "index")) return bam_index(argc - 1, argv + 1);
	if (!strcmp(c, "--version")) { printf("samtools %s\nUsing htslib %s\n", samtools_version(), hts_version()); return 0; }
	fprintf(stderr, "Usage: samtools <view|sort|merge|index> [options]\n");
	return 1;
}
