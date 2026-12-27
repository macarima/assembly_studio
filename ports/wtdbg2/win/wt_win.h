/*
 * wt_win.h - what wtdbg2 needs from Linux beyond win_compat.h.
 * Force-included after win_compat.h by win/build.sh.
 */
#ifndef WT_WIN_H
#define WT_WIN_H
#include "win_compat.h"
#include <stdarg.h>
#include <stddef.h>
#include <signal.h>
#include <malloc.h>
#include <pthread.h>
#include <sys/time.h>

void wt_nano_sleep(unsigned long long nsec);
int wt_file_exists(const char *path);
int wt_dir_exists(const char *path);
int wt_sys_info(unsigned long long *memtotal, unsigned long long *memavail, int *ncpu);
int wt_proc_info(unsigned long long *rss, unsigned long long *commit, double *utime, double *stime);

/* open_memstream() on a temporary file; call wt_memstream_sync() before reading the buffer */
FILE *wt_memstream(void);
void wt_memstream_sync(FILE *fp, char **buf, size_t len);
#define open_memstream(buf, len) wt_memstream()

/*
 * Mutexes and condition variables on top of SRWLOCK and CONDITION_VARIABLE,
 * which stay in user mode when there is nothing to wait for. Timed waits last
 * at most 1 ms: wtdbg2 only uses them to poll.
 */
typedef struct { void *p; } wt_lock_t;
int wt_mutex_lock(wt_lock_t *m);
int wt_mutex_unlock(wt_lock_t *m);
int wt_cond_signal(wt_lock_t *c);
int wt_cond_wait_1ms(wt_lock_t *c, wt_lock_t *m);

/* 64-bit offsets; ftell() is -1 for pipes, as on Linux */
long long wt_ftell(FILE *fp);
int wt_fseek(FILE *fp, long long off, int whence);
FILE *wt_popen(const char *cmd);
/* wtdbg2 does not check its writes; end with an error when some were lost */
int wt_fclose(FILE *fp);

/* same sequence as glibc */
void wt_srand48(long seed);
long wt_lrand48(void);
double wt_drand48(void);

static inline char *index(const char *s, int c) { return strchr(s, c); }
static inline char *rindex(const char *s, int c) { return strrchr(s, c); }

#define PROT_READ 1
#define MAP_PRIVATE 2
#define MAP_FAILED ((void *) -1)
void *wt_mmap_read(size_t size, int fd);
int munmap(void *p, size_t size);
int getpagesize(void);

/*
 * Big blocks live in their own address range with room to grow, so realloc()
 * extends them in place like mremap() on Linux; HeapReAlloc() would need the
 * old and the new copy at the same time. Running out of memory ends the
 * program with a message.
 */
void *wt_malloc(size_t size);
void *wt_calloc(size_t n, size_t size);
void *wt_realloc(void *p, size_t size);
void wt_free(void *p);

#ifndef WT_WIN_IMPL
#define pthread_mutex_t wt_lock_t
#define pthread_cond_t wt_lock_t
#undef PTHREAD_MUTEX_INITIALIZER
#undef PTHREAD_COND_INITIALIZER
#define PTHREAD_MUTEX_INITIALIZER {0}
#define PTHREAD_COND_INITIALIZER {0}
#define pthread_mutex_init(m, a) ((m)->p = NULL)
#define pthread_mutex_destroy(m) ((void) 0)
#define pthread_mutex_lock(m) wt_mutex_lock(m)
#define pthread_mutex_unlock(m) wt_mutex_unlock(m)
#define pthread_cond_signal(c) wt_cond_signal(c)
#define pthread_cond_timedwait(c, m, t) ((void) (t), wt_cond_wait_1ms(c, m))
#undef ftell
#undef fseek
#undef popen
#undef pclose
#define ftell(fp) wt_ftell(fp)
#define fseek(fp, off, whence) wt_fseek(fp, off, whence)
#undef fclose
#define fclose(fp) wt_fclose(fp)
#define popen(cmd, mode) wt_popen(cmd)
#define pclose(fp) _pclose(fp)
#define srand48(s) wt_srand48(s)
#define lrand48() wt_lrand48()
#define drand48() wt_drand48()
#define mmap(addr, size, prot, flags, fd, off) wt_mmap_read(size, fd)
#define malloc(s) wt_malloc(s)
#define calloc(n, s) wt_calloc(n, s)
#define realloc(p, s) wt_realloc(p, s)
#define free(p) wt_free(p)
#endif
#endif
