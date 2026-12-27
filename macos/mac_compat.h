/*
 * mac_compat.h - force-included (-include) in every translation unit by mac/build.sh.
 * Makes macOS behave like the Linux the engines were written for:
 *  - pthread_create: threads get 16 MB of stack, not 512 KB
 *  - read/write/fread/fwrite: more than 2 GB in one call (macOS fails with EINVAL)
 *  - pthread_mutex_lock: ends the program when a mutex was never initialized; an all-zero mutex works on
 *    Linux, but on macOS locking it only returns an error and the threads would go on unprotected
 *  - qsort: stable merge sort, as in glibc, so that ties come out in the same order
 *  - rand/srand: the generator of glibc, so that sampling steps pick the same reads
 */
#ifndef ND_MAC_COMPAT_H
#define ND_MAC_COMPAT_H
#ifdef __cplusplus
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <random>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <sys/types.h>
#include <unistd.h>
#include <pthread.h>

#ifdef __cplusplus
extern "C" {
#endif
int nd_pthread_create(pthread_t *t, const pthread_attr_t *attr, void *(*fn)(void *), void *arg);
int nd_mutex_lock(pthread_mutex_t *m);
ssize_t nd_read(int fd, void *buf, size_t n);
ssize_t nd_write(int fd, const void *buf, size_t n);
size_t nd_fread(void *p, size_t size, size_t n, FILE *fp);
size_t nd_fwrite(const void *p, size_t size, size_t n, FILE *fp);
void nd_qsort(void *base, size_t n, size_t size, int (*cmp)(const void *, const void *));
int nd_rand(void);
void nd_srand(unsigned seed);
#ifdef __cplusplus
}
#endif

/* names from win_compat.h; untouched malloc() memory costs nothing here */
#define nd_lazy_malloc(s) malloc(s)
#define nd_lazy_free(p) free(p)
#define ND_ISABS(p) ((p)[0] == '/')

#ifndef ND_MAC_COMPAT_IMPL
#define pthread_create nd_pthread_create
#define qsort nd_qsort
#define rand nd_rand
#define srand nd_srand
#ifndef __cplusplus /* libc++ uses these names itself */
#define pthread_mutex_lock nd_mutex_lock
#define fread nd_fread
#define fwrite nd_fwrite
#define read nd_read
#define write nd_write
#endif
#ifdef __APPLE__
#define pthread_spinlock_t pthread_mutex_t
#define pthread_spin_init(l, s) pthread_mutex_init(l, NULL)
#define pthread_spin_destroy(l) pthread_mutex_destroy(l)
#define pthread_spin_lock(l) pthread_mutex_lock(l)
#define pthread_spin_unlock(l) pthread_mutex_unlock(l)
#endif
#endif
#endif
