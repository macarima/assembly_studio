/* stat() on Windows for a path in UTF-8 and files over 2 GB */
#ifndef UTF8_STAT_H
#define UTF8_STAT_H
#ifdef _WIN32
#include <errno.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <wchar.h>
extern "C" __declspec(dllimport) int __stdcall MultiByteToWideChar(unsigned, unsigned long, const char *, int, wchar_t *, int);

static inline int utf8_stat64(const char *path, struct _stat64 *st)
{
	int r = -1, n = MultiByteToWideChar(65001 /* CP_UTF8 */, 0, path, -1, NULL, 0);
	wchar_t *w = n > 0 ? (wchar_t *) malloc(n * sizeof(wchar_t)) : NULL;
	if (!w) { errno = ENOENT; return -1; }
	MultiByteToWideChar(65001, 0, path, -1, w, n);
	r = _wstat64(w, st);
	free(w);
	return r;
}
#endif
#endif
