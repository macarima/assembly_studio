/* What the parallel writer of fastp needs outside of Linux: positioned writes on Windows, and a wait of a few microseconds
   (Windows rounds short sleeps up to a clock tick, 1 to 15 ms, which would slow down every batch of reads). */
#ifndef FP_PORT_H
#define FP_PORT_H
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#include <sys/types.h>
#include "../../common/utf8_stat.h"
typedef struct _stat64 fp_stat_t;
#define fp_stat utf8_stat64
extern "C" int nd_open(const char *path, int flags, ...); /* flye/win/win_compat.c: UTF-8 */
#define fp_open nd_open
ssize_t fp_pwrite(int fd, const void *buf, size_t n, long long offset);
int fp_truncate(int fd, long long size);
void fp_short_wait(void);
#define pwrite fp_pwrite
#define ftruncate fp_truncate
#else
typedef struct stat fp_stat_t;
#define fp_stat stat
#define fp_open open
#ifndef O_BINARY
#define O_BINARY 0
#endif
static inline void fp_short_wait(void) { usleep(1); }
#endif
#endif
