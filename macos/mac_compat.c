#ifndef ND_MAC_COMPAT_IMPL
#define ND_MAC_COMPAT_IMPL
#endif
#include "mac_compat.h"
#include <errno.h>

#define STACK ((size_t) 16 << 20)
#define CHUNK ((size_t) 1 << 30)

int nd_pthread_create(pthread_t *t, const pthread_attr_t *attr, void *(*fn)(void *), void *arg)
{
	pthread_attr_t a;
	size_t size = 0;
	int r, detach = PTHREAD_CREATE_JOINABLE;
	if (attr) {
		pthread_attr_getstacksize(attr, &size);
		pthread_attr_getdetachstate(attr, &detach);
	}
	if (size >= STACK) return pthread_create(t, attr, fn, arg);
	pthread_attr_init(&a); /* the engines set no other attribute */
	pthread_attr_setdetachstate(&a, detach);
	pthread_attr_setstacksize(&a, STACK);
	r = pthread_create(t, &a, fn, arg);
	pthread_attr_destroy(&a);
	return r;
}

int nd_mutex_lock(pthread_mutex_t *m)
{
	int r = pthread_mutex_lock(m);
	if (r == EINVAL) {
		fprintf(stderr, "[ERROR] internal error: mutex not initialized\n");
		abort();
	}
	return r;
}

ssize_t nd_read(int fd, void *buf, size_t n)
{
	return read(fd, buf, n < CHUNK ? n : CHUNK); /* a short count, which callers handle for pipes already */
}

ssize_t nd_write(int fd, const void *buf, size_t n)
{
	size_t done = 0;
	if (n <= CHUNK) return write(fd, buf, n);
	while (done < n) {
		ssize_t w = write(fd, (const char *) buf + done, n - done < CHUNK ? n - done : CHUNK);
		if (w < 0 && errno == EINTR) continue;
		if (w <= 0) return done ? (ssize_t) done : w;
		done += w;
	}
	return done;
}

size_t nd_fread(void *p, size_t size, size_t n, FILE *fp)
{
	size_t total = size * n, done = 0;
	if (total <= CHUNK) return fread(p, size, n, fp);
	while (done < total) {
		size_t k = total - done < CHUNK ? total - done : CHUNK, r = fread((char *) p + done, 1, k, fp);
		done += r;
		if (r < k) break;
	}
	return done / size;
}

size_t nd_fwrite(const void *p, size_t size, size_t n, FILE *fp)
{
	size_t total = size * n, done = 0;
	if (total <= CHUNK) return fwrite(p, size, n, fp);
	while (done < total) {
		size_t k = total - done < CHUNK ? total - done : CHUNK, r = fwrite((const char *) p + done, 1, k, fp);
		done += r;
		if (r < k) break;
	}
	return done / size;
}

static void cp(char *d, const char *s, size_t n)
{
	if (n == 8) memcpy(d, s, 8);
	else if (n == 16) memcpy(d, s, 16);
	else if (n == 4) memcpy(d, s, 4);
	else memcpy(d, s, n);
}

void nd_qsort(void *base, size_t n, size_t size, int (*cmp)(const void *, const void *))
{
	enum { RUN = 8 };
	char stackbuf[2048], *tmp = stackbuf, *a = (char *) base, *src = a, *dst;
	size_t s, i, j, w;
	if (n < 2 || size == 0) return;
	if (n * size > sizeof(stackbuf) && !(tmp = (char *) malloc(n * size))) { qsort(base, n, size, cmp); return; }
	for (s = 0; s < n; s += RUN) { /* insertion-sorted runs */
		size_t e = s + RUN < n ? s + RUN : n;
		for (i = s + 1; i < e; ++i) {
			if (cmp(a + (i - 1) * size, a + i * size) <= 0) continue;
			cp(tmp, a + i * size, size);
			j = i;
			do {
				cp(a + j * size, a + (j - 1) * size, size);
				--j;
			} while (j > s && cmp(a + (j - 1) * size, tmp) > 0);
			cp(a + j * size, tmp, size);
		}
	}
	dst = tmp;
	for (w = RUN; w < n; w *= 2) {
		char *t;
		for (s = 0; s < n; s += 2 * w) {
			size_t m = s + w < n ? s + w : n, e = s + 2 * w < n ? s + 2 * w : n;
			char *l = src + s * size, *le = src + m * size, *r = le, *re = src + e * size, *d = dst + s * size;
			if (r == re || cmp(r - size, r) <= 0) { memcpy(d, l, re - l); continue; }
			while (l < le && r < re) {
				if (cmp(l, r) <= 0) { cp(d, l, size); l += size; }
				else { cp(d, r, size); r += size; }
				d += size;
			}
			if (l < le) memcpy(d, l, le - l);
			else memcpy(d, r, re - r);
		}
		t = src; src = dst; dst = t;
	}
	if (src != a) memcpy(a, src, n * size);
	if (tmp != stackbuf) free(tmp);
}

/* glibc's TYPE_3 generator */
static pthread_mutex_t rand_lock = PTHREAD_MUTEX_INITIALIZER;
static uint32_t rand_state[31];
static int rand_pos = -1; /* index of the oldest of the last 31 values */

static uint32_t rand_step(void)
{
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
	for (i = 0; i < 310; ++i) rand_step();
}

int nd_rand(void)
{
	int r;
	pthread_mutex_lock(&rand_lock);
	if (rand_pos < 0) rand_seed(1);
	r = (int) (rand_step() >> 1);
	pthread_mutex_unlock(&rand_lock);
	return r;
}

void nd_srand(unsigned seed)
{
	pthread_mutex_lock(&rand_lock);
	rand_seed(seed);
	pthread_mutex_unlock(&rand_lock);
}

#ifndef __APPLE__ /* the clang blocks of wtdbg2 need these two names; macOS has them */
void *_NSConcreteStackBlock[32], *_NSConcreteGlobalBlock[32];
#endif
