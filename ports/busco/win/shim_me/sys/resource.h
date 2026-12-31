#pragma once
#include <climits>
typedef unsigned long long rlim_t;
#define RLIMIT_NOFILE 7
#define RLIM_INFINITY (~0ULL)
struct rlimit { rlim_t rlim_cur, rlim_max; };
#ifdef __cplusplus
extern "C" int _setmaxstdio(int);
static inline int getrlimit(int, struct rlimit *l) { l->rlim_cur = 512; l->rlim_max = 2048; return 0; }
static inline int setrlimit(int, const struct rlimit *l) { return _setmaxstdio((int) l->rlim_cur) < 0 ? -1 : 0; }
#endif
