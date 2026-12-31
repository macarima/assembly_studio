/* read-only and anonymous mappings on top of the Win32 API (win_posix.c) */
#pragma once
#include <stddef.h>
#include <sys/types.h>
#include <stdint.h>
#define PROT_NONE 0
#define PROT_READ 1
#define PROT_WRITE 2
#define MAP_SHARED 1
#define MAP_PRIVATE 2
#define MAP_ANONYMOUS 0x20
#define MAP_ANON MAP_ANONYMOUS
#define MAP_POPULATE 0
#define MAP_FAILED ((void *)-1)
#define MADV_NORMAL 0
#define MADV_RANDOM 1
#define MADV_SEQUENTIAL 2
#define MADV_WILLNEED 3
#define POSIX_MADV_NORMAL 0
#define POSIX_MADV_RANDOM 1
#define POSIX_MADV_SEQUENTIAL 2
#define POSIX_MADV_WILLNEED 3
#ifdef __cplusplus
extern "C" {
#endif
void *nd_mmap(void *addr, size_t len, int prot, int flags, int fd, int64_t off);
int nd_munmap(void *addr, size_t len);
#ifdef __cplusplus
}
#endif
#define mmap nd_mmap
#define munmap nd_munmap
static inline int madvise(void *a, size_t l, int h) { (void) a; (void) l; (void) h; return 0; }
static inline int posix_madvise(void *a, size_t l, int h) { (void) a; (void) l; (void) h; return 0; }
#ifndef ND_NO_MLOCK_MACRO
#define mlock(a, l) 0
#define munlock(a, l) 0
#endif
