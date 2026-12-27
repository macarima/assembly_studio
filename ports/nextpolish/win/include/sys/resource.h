/* getrusage() for the native Windows build: user time only */
#ifndef WIN_SYS_RESOURCE_H
#define WIN_SYS_RESOURCE_H
#include <sys/time.h>
#include <string.h>
#include "../../win_compat.h"
#define RUSAGE_SELF 0
struct rusage { struct timeval ru_utime, ru_stime; };
static inline int getrusage(int who, struct rusage *r)
{
	double t = nd_cputime();
	(void) who;
	memset(r, 0, sizeof(*r));
	r->ru_utime.tv_sec = (long) t;
	r->ru_utime.tv_usec = (long) ((t - (long) t) * 1e6);
	return 0;
}
#endif
