/* Windows replacements for bwashm.c (no shared memory index) and kopen.c (no pipes, http or ftp) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include "bwa.h"
#include "bwa_win.h"

bwaidx_t *bwa_idx_load_from_shm(const char *hint) { return 0; }

int main_shm(int argc, char *argv[])
{
	fprintf(stderr, "[E::%s] not supported on Windows\n", __func__);
	return 1;
}

void *kopen(const char *fn, int *_fd)
{
	*_fd = strcmp(fn, "-") == 0? STDIN_FILENO : open(fn, O_RDONLY);
	return *_fd >= 0? calloc(1, 1) : 0;
}

int kclose(void *a)
{
	free(a);
	return 0;
}

/* the 48-bit generator of POSIX: bases that are N get the same random base as on Linux */
static uint64_t rand48_x = 0x1234abcd330eULL;

static uint64_t next48(void) { return rand48_x = (rand48_x * 0x5deece66dULL + 0xb) & 0xffffffffffffULL; }
void srand48(long seed) { rand48_x = (uint64_t)(uint32_t)seed << 16 | 0x330e; }
long lrand48(void) { return (long)(next48() >> 17); }
double drand48(void) { return (double)next48() / 281474976710656.0; }

int fsync(int fd) { return _commit(fd); }
