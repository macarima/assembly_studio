/* flye-samtools: only the samtools 1.9 commands that Flye uses */
#include <config.h>
#include <stdio.h>
#include <string.h>
#include "htslib/hts.h"
#include "samtools.h"
#include "version.h"

int main_samview(int argc, char *argv[]);
int bam_sort(int argc, char *argv[]);
int bam_index(int argc, char *argv[]);
int main_depth(int argc, char *argv[]);

const char *samtools_version(void) { return SAMTOOLS_VERSION; }

/* "depth -f" (list of files) is not built */
int read_file_list(const char *file_list, int *n, char **argv[])
{
	(void) file_list; (void) n; (void) argv;
	fprintf(stderr, "option -f is not supported\n");
	return 1;
}

int main(int argc, char *argv[])
{
	if (argc > 1) {
		if (!strcmp(argv[1], "view")) return main_samview(argc - 1, argv + 1);
		if (!strcmp(argv[1], "sort")) return bam_sort(argc - 1, argv + 1);
		if (!strcmp(argv[1], "index")) return bam_index(argc - 1, argv + 1);
		if (!strcmp(argv[1], "depth")) return main_depth(argc - 1, argv + 1);
		if (!strcmp(argv[1], "--version")) {
			printf("samtools %s\nUsing htslib %s\n", samtools_version(), hts_version());
			return 0;
		}
	}
	fprintf(stderr, "Usage: flye-samtools <view|sort|index|depth> [options]\n");
	return 1;
}
