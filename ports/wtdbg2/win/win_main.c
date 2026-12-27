/* Entry point for the engine executables: UTF-8 argv, binary stdio. The engines' own main() is compiled as nd_real_main. */
#include "win_compat.h"
#undef fopen
#undef qsort
#include <windows.h>
#include <shellapi.h>
#include <timeapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <io.h>
#include <fcntl.h>

int nd_real_main(int argc, char *argv[]);

/* "@@file" stands for the lines of that UTF-8 file: a Windows command line holds only 32767 characters */
static char **expand(int *argc, char **argv)
{
	int i, n = 0, m = *argc + 1;
	char **out = (char **) malloc(m * sizeof(char *));
	for (i = 0; i < *argc; ++i) {
		FILE *fp;
		char *line = NULL;
		size_t cap = 0;
		ssize_t len;
		if (strncmp(argv[i], "@@", 2) != 0) { out[n++] = argv[i]; continue; }
		if (!(fp = nd_fopen(argv[i] + 2, "r"))) { fprintf(stderr, "[ERROR] cannot open %s\n", argv[i] + 2); exit(1); }
		while ((len = nd_getline(&line, &cap, fp)) > 0) {
			if (line[len - 1] == '\n') line[--len] = 0;
			if (!len) continue;
			if (n + *argc - i >= m) { m *= 2; out = (char **) realloc(out, m * sizeof(char *)); }
			out[n++] = _strdup(line);
		}
		free(line);
		fclose(fp);
	}
	out[n] = NULL;
	*argc = n;
	return out;
}

int main(void)
{
	int argc, i;
	wchar_t **w = CommandLineToArgvW(GetCommandLineW(), &argc);
	char **argv = (char **) calloc(argc + 1, sizeof(char *));
	for (i = 0; i < argc; ++i) {
		int n = WideCharToMultiByte(CP_UTF8, 0, w[i], -1, NULL, 0, NULL, NULL);
		argv[i] = (char *) malloc(n);
		WideCharToMultiByte(CP_UTF8, 0, w[i], -1, argv[i], n, NULL, NULL);
	}
	LocalFree(w);
	argv = expand(&argc, argv);
	SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX); /* fail with an exit code, not a dialog */
	timeBeginPeriod(1); /* waits with a timeout otherwise take up to 16 ms */
	_setmode(0, _O_BINARY);
	_setmode(1, _O_BINARY);
	_setmode(2, _O_BINARY);
	setvbuf(stdout, NULL, _IOFBF, 1 << 16);
	i = nd_real_main(argc, argv);
	if (fflush(stdout) != 0) { fprintf(stderr, "[ERROR] failed to write the output (disk full?)\n"); if (!i) i = 1; }
	return i;
}
