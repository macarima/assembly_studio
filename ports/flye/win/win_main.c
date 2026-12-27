/* Entry point for the engine executables: UTF-8 argv, binary stdio. The engines' own main() is compiled as flye_real_main. */
#include <windows.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <io.h>
#include <fcntl.h>

int flye_real_main(int argc, char *argv[]);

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
	SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX); /* fail with an exit code, not a dialog */
	_setmode(0, _O_BINARY);
	_setmode(1, _O_BINARY);
	_setmode(2, _O_BINARY);
	setvbuf(stdout, NULL, _IOFBF, 1 << 16);
	i = flye_real_main(argc, argv);
	if (fflush(stdout) != 0) { fprintf(stderr, "[ERROR] failed to write the output (disk full?)\n"); if (!i) i = 1; }
	return i;
}
