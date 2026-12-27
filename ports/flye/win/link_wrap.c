/*
 * Used with -Wl,--wrap=...: redirects C library calls of flye-modules, also those
 * made inside the static libstdc++ (std::ifstream/std::ofstream).
 *  - fopen/gzopen: UTF-8 and long paths, always binary (LF line ends)
 *  - rand: the Windows CRT returns 15 bits only, so "rand() % n" would never reach
 *    reads after the first 32768. Same generator (TYPE_3) and seed as glibc, which
 *    also makes the sampling steps give the same numbers as on Linux.
 */
#define ND_WIN_COMPAT_IMPL
#include "win_compat.h"
#include <windows.h>

FILE *__wrap_fopen(const char *p, const char *m) { return nd_fopen(p, m); }
FILE *__wrap_fopen64(const char *p, const char *m) { return nd_fopen(p, m); }
gzFile __wrap_gzopen(const char *p, const char *m) { return nd_gzopen(p, m); }

static SRWLOCK rand_lock = SRWLOCK_INIT;
static uint32_t rand_state[34];
static int rand_pos = -1; /* index of the oldest of the last 31 values */

static uint32_t rand_step(void)
{
	/* ring of 31 values: x[i] = x[i-31] + x[i-3] */
	uint32_t v = rand_state[rand_pos] += rand_state[(rand_pos + 28) % 31];
	rand_pos = (rand_pos + 1) % 31;
	return v;
}

static void rand_seed(unsigned seed)
{
	int i;
	int32_t w = seed ? (int32_t) seed : 1;
	rand_state[0] = (uint32_t) w;
	for (i = 1; i < 31; ++i) {
		w = (int32_t) ((16807LL * w) % 2147483647);
		if (w < 0) w += 2147483647;
		rand_state[i] = (uint32_t) w;
	}
	rand_pos = 0;
	/* glibc starts with the "front" pointer 3 ahead of the "rear" one and drops 310 values */
	for (i = 0; i < 3; ++i) rand_state[31 + i] = 0;
	for (i = 0; i < 310; ++i) rand_step();
}

int __wrap_rand(void)
{
	int r;
	AcquireSRWLockExclusive(&rand_lock);
	if (rand_pos < 0) rand_seed(1);
	r = (int) (rand_step() >> 1);
	ReleaseSRWLockExclusive(&rand_lock);
	return r;
}

void __wrap_srand(unsigned seed)
{
	AcquireSRWLockExclusive(&rand_lock);
	rand_seed(seed);
	ReleaseSRWLockExclusive(&rand_lock);
}
