/* Entry point of every engine program; its own main() is compiled as ND_MAIN. */
#include <stdio.h>
#include <sys/resource.h>
#ifndef ND_MAIN
#define ND_MAIN nd_real_main
#endif
int ND_MAIN(int argc, char *argv[]);

int main(int argc, char *argv[])
{
	struct rlimit r;
	int ret;
	/* macOS allows 256 open files by default; sorting opens one per temporary file */
	if (getrlimit(RLIMIT_NOFILE, &r) == 0 && (r.rlim_cur == RLIM_INFINITY || r.rlim_cur < 10240)) {
		r.rlim_cur = r.rlim_max == RLIM_INFINITY || r.rlim_max > 10240 ? 10240 : r.rlim_max;
		setrlimit(RLIMIT_NOFILE, &r);
	}
	ret = ND_MAIN(argc, argv);
	if (fflush(stdout) != 0) {
		fprintf(stderr, "[ERROR] failed to write the output (disk full?)\n");
		if (!ret) ret = 1;
	}
	return ret;
}
