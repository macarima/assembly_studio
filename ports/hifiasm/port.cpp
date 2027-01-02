/* see port.h */
/* compiled with -DHF_PORT_IMPL */
#include "port.h"
#include <pthread.h>

#define PIECE ((size_t) 1 << 28)
#define SLOTS 64

static struct { FILE *fp; char *name; } open_bins[SLOTS];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static void stop(const char *what, const char *name)
{
	fprintf(stderr, "\n[ERROR] %s%s\n", what, name);
	fflush(stderr);
	_Exit(4);
}

FILE *hf_fopen(const char *path, const char *mode)
{
	size_t n = strlen(path);
	char *part;
	FILE *fp;
	int i;
	if (mode[0] != 'w') return fopen(path, mode);
	if (n < 4 || strcmp(path + n - 4, ".bin") != 0) {
		if (!(fp = fopen(path, mode))) stop("cannot write ", path);
		return fp;
	}
	part = (char *) malloc(n + 6);
	sprintf(part, "%s.part", path);
	if (!(fp = fopen(part, mode))) stop("cannot write ", part);
	pthread_mutex_lock(&lock);
	for (i = 0; i < SLOTS && open_bins[i].fp; ++i);
	if (i == SLOTS) stop("too many open files: ", path);
	open_bins[i].fp = fp;
	open_bins[i].name = part;
	pthread_mutex_unlock(&lock);
	return fp;
}

int hf_fclose(FILE *fp)
{
	char *part = NULL, *name;
	int i, bad = ferror(fp);
	pthread_mutex_lock(&lock);
	for (i = 0; i < SLOTS; ++i)
		if (open_bins[i].fp == fp) { part = open_bins[i].name; open_bins[i].fp = NULL; break; }
	pthread_mutex_unlock(&lock);
	if (fclose(fp) || bad) stop("a file could not be read or written completely (disk full?)", "");
	if (!part) return 0;
	name = strdup(part);
	name[strlen(name) - 5] = 0;
	if (rename(part, name)) stop("cannot write ", name);
	free(part); free(name);
	return 0;
}

size_t hf_fread(void *p, size_t size, size_t n, FILE *fp)
{
	size_t left = size * n, done = 0, k, r;
	if (!left) return 0;
	while (left) {
		k = left < PIECE ? left : PIECE;
		r = fread((char *) p + done, 1, k, fp);
		done += r; left -= r;
		if (r < k) break;
	}
	return done / size;
}

size_t hf_fwrite(const void *p, size_t size, size_t n, FILE *fp)
{
	size_t left = size * n, done = 0, k, r;
	if (!left) return 0;
	while (left) {
		k = left < PIECE ? left : PIECE;
		r = fwrite((const char *) p + done, 1, k, fp);
		done += r; left -= r;
		if (r < k) break;
	}
	return done / size;
}
