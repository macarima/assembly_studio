/* Force-included in every MetaEuk/MMseqs2 source. Paths are UTF-8: the program's manifest sets the
 * process code page to UTF-8 (Windows 10 1903 and later). */
#pragma once
#ifdef _WIN32
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <sys/types.h>
#include <sys/stat.h>
#include <unistd.h>
#include <io.h>
#include <direct.h>
#include <fcntl.h>
#define ND_NO_MLOCK_MACRO
#include "sys/mman.h"
static inline int mlock(const void *, size_t) { return 0; }
static inline int munlock(const void *, size_t) { return 0; }
/* freed with free(): malloc() gives 16 bytes, which is all that the SSE4.1 build needs */
static inline int posix_memalign(void **p, size_t, size_t n) { *p = malloc(n); return *p ? 0 : 12; }
static inline int getpagesize() { return 4096; }
#define F_GETFL 3
#define F_SETFD 2
#define FD_CLOEXEC 0
static inline int fcntl(int, int, ...) { return 0; }
ssize_t me_getline(char **line, size_t *n, FILE *fp);

int me_mkdir(const char *path);
int me_rename(const char *from, const char *to);
int me_setenv(const char *k, const char *v, int overwrite);
int me_unsetenv(const char *k);
int me_symlink(const char *target, const char *link);
char *me_realpath(const char *path, char *buf);
long long me_physpages();
long long me_l2();
/* runs a workflow script with sh.exe from the program folder and exits with its code */
void me_exec(const char *program, char *const *argv);

#define nd_rename_(a, b) me_rename(a, b)
#define ND_BLKSIZE(s) 65536
#define mkdir(p, ...) me_mkdir(p)
#define setenv(k, v, o) me_setenv(k, v, o)
#define unsetenv(k) me_unsetenv(k)
#define symlink(t, l) me_symlink(t, l)
#define realpath(p, b) me_realpath(p, b)
#define lstat(p, s) stat(p, s)
#define execvp(p, a) (me_exec(p, a), -1)
#ifndef S_IRWXG
#define S_IRWXG 0
#endif
#define _SC_PAGESIZE 1
#define _SC_PAGE_SIZE 1
#define _SC_PHYS_PAGES 2
#define _SC_NPROCESSORS_ONLN 3
#define _SC_LEVEL2_CACHE_SIZE 4
long long sysconf(int what);
#else
#define nd_rename_(a, b) std::rename(a, b)
#endif
