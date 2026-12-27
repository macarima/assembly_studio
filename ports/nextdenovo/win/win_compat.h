/*
 * win_compat.h - POSIX compatibility layer for the native Windows build.
 *
 * Force-included (-include) in every translation unit by win/build.sh.
 * All char* paths in the engines are UTF-8; the wrappers convert them to
 * UTF-16 so that non-ASCII (e.g. Korean) and long paths work regardless of
 * the system code page. All files are opened in binary mode.
 */
#ifndef ND_WIN_COMPAT_H
#define ND_WIN_COMPAT_H
#ifdef _WIN32

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <inttypes.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <io.h>
#include <fcntl.h>
#include <unistd.h>
#include <direct.h>
#include <time.h>
#ifndef ND_NO_ZLIB
#include <zlib.h>
#endif

#ifdef __cplusplus
extern "C" {
#endif

FILE *nd_fopen(const char *path, const char *mode);
FILE *nd_freopen(const char *path, const char *mode, FILE *fp);
int nd_open(const char *path, int flags, ...);
int nd_mkdir(const char *path);
int nd_access(const char *path, int mode);
int nd_unlink(const char *path);
int nd_rename(const char *from, const char *to); /* replaces an existing target, as POSIX does */
ssize_t nd_getline(char **line, size_t *n, FILE *fp);
void nd_qsort(void *base, size_t n, size_t size, int (*cmp)(const void *, const void *));
char *nd_dirname(char *path);
char *nd_getcwd(char *buf, size_t size);
int64_t nd_peakrss(void);
double nd_cputime(void);

/*
 * The aligners allocate triangular matrices sized for the worst case and touch
 * only a small part. Linux overcommits, Windows charges malloc() in full
 * against RAM + page file. These reserve address space and commit pages when
 * they are first touched. Do not hand such memory to read()/ReadFile().
 */
void *nd_lazy_malloc(size_t size);
void nd_lazy_free(void *p);
#ifndef ND_NO_ZLIB
gzFile nd_gzopen(const char *path, const char *mode);
#endif

#ifdef __cplusplus
}
#endif

/* '/...', '\\...' or 'C:...' */
#define ND_ISABS(p) ((p)[0] == '/' || (p)[0] == '\\' || ((p)[0] && (p)[1] == ':'))

#ifndef ND_WIN_COMPAT_IMPL
#undef fopen
#undef freopen
#undef open
#undef mkdir
#undef access
#undef unlink
#undef rename
#undef qsort
#undef gzopen
#undef getcwd
#undef dirname
#define fopen(p, m) nd_fopen(p, m)
#define freopen(p, m, f) nd_freopen(p, m, f)
#define mkdir(p, ...) nd_mkdir(p)
#define access(p, m) nd_access(p, m)
#define rename(a, b) nd_rename(a, b)
#define getline(l, n, f) nd_getline(l, n, f)
#define qsort(b, n, s, c) nd_qsort(b, n, s, c)
#define gzopen(p, m) nd_gzopen(p, m)
#define getcwd(b, n) nd_getcwd(b, n)
#define ND_DIRNAME(p) nd_dirname(p)
/* htslib has struct members called open/unlink/stat, so only plain calls are redirected there */
#define open(...) nd_open(__VA_ARGS__)
#define unlink(p) nd_unlink(p)
#endif

#else /* !_WIN32 */
#define nd_lazy_malloc(s) malloc(s)
#define nd_lazy_free(p) free(p)
#define ND_ISABS(p) ((p)[0] == '/')
#endif
#endif
