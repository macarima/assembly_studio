#define ND_WIN_COMPAT_IMPL
#include "win_compat.h"
#include <windows.h>
#include <psapi.h>
#include <errno.h>
#include <stdarg.h>
#include <wchar.h>

/* UTF-8 -> UTF-16; absolute paths near MAX_PATH get the \\?\ prefix. */
static wchar_t *to_wide(const char *s)
{
	int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, NULL, 0);
	UINT cp = CP_UTF8;
	if (n <= 0) { cp = CP_ACP; n = MultiByteToWideChar(cp, 0, s, -1, NULL, 0); }
	if (n <= 0) return NULL;
	wchar_t *w = (wchar_t *) malloc(n * sizeof(wchar_t));
	if (!w) return NULL;
	MultiByteToWideChar(cp, 0, s, -1, w, n);

	/* the limit applies to the resolved path, so test that and not the string given */
	if (wcsncmp(w, L"\\\\", 2) == 0 || wcsncmp(w, L"//", 2) == 0) return w;
	DWORD need = GetFullPathNameW(w, 0, NULL, NULL);
	if (need < 240) return w;
	wchar_t *full = (wchar_t *) malloc((need + 8) * sizeof(wchar_t));
	if (!full) return w;
	wcscpy(full, L"\\\\?\\");
	if (GetFullPathNameW(w, need, full + 4, NULL) == 0) { free(full); return w; }
	free(w);
	return full;
}

static void bin_mode(const char *mode, wchar_t *out)
{
	int i = 0, b = 0;
	for (; *mode && i < 14; ++mode) {
		if (*mode == 'b' || *mode == 't') b = 1;
		out[i++] = (unsigned char) *mode;
	}
	if (!b) out[i++] = L'b';
	out[i] = 0;
}

FILE *nd_fopen(const char *path, const char *mode)
{
	wchar_t m[16], *w = to_wide(path);
	if (!w) { errno = EINVAL; return NULL; }
	bin_mode(mode, m);
	FILE *fp = _wfopen(w, m);
	int e = errno;
	free(w);
	errno = e;
	return fp;
}

FILE *nd_freopen(const char *path, const char *mode, FILE *fp)
{
	wchar_t m[16], *w = to_wide(path);
	if (!w) { errno = EINVAL; return NULL; }
	bin_mode(mode, m);
	fp = _wfreopen(w, m, fp);
	free(w);
	return fp;
}

int nd_open(const char *path, int flags, ...)
{
	int mode = _S_IREAD | _S_IWRITE;
	wchar_t *w = to_wide(path);
	if (!w) { errno = EINVAL; return -1; }
	int fd = _wopen(w, flags | _O_BINARY, mode);
	int e = errno;
	free(w);
	errno = e;
	return fd;
}

gzFile nd_gzopen(const char *path, const char *mode)
{
	wchar_t *w = to_wide(path);
	if (!w) return NULL;
	gzFile f = gzopen_w(w, mode);
	free(w);
	return f;
}

int nd_mkdir(const char *path)
{
	wchar_t *w = to_wide(path);
	if (!w) return -1;
	int r = _wmkdir(w);
	free(w);
	return r;
}

int nd_access(const char *path, int mode)
{
	wchar_t *w = to_wide(path);
	if (!w) return -1;
	int r = _waccess(w, mode & 6); /* X_OK is not valid on Windows */
	free(w);
	return r;
}

int nd_unlink(const char *path)
{
	wchar_t *w = to_wide(path);
	if (!w) return -1;
	int r = _wunlink(w);
	free(w);
	return r;
}

int nd_rename(const char *from, const char *to)
{
	wchar_t *a = to_wide(from), *b = to_wide(to);
	int r = -1;
	if (a && b) {
		if (MoveFileExW(a, b, MOVEFILE_REPLACE_EXISTING | MOVEFILE_COPY_ALLOWED)) r = 0;
		else errno = EACCES;
	}
	free(a); free(b);
	return r;
}

ssize_t nd_getline(char **line, size_t *n, FILE *fp)
{
	size_t len = 0;
	int c;
	if (!*line || !*n) {
		char *p = (char *) realloc(*line, 256);
		if (!p) return -1;
		*line = p;
		*n = 256;
	}
	_lock_file(fp);
	while ((c = _getc_nolock(fp)) != EOF) {
		if (len + 2 > *n) {
			size_t m = *n * 2;
			char *p = (char *) realloc(*line, m);
			if (!p) { _unlock_file(fp); return -1; }
			*line = p;
			*n = m;
		}
		(*line)[len++] = (char) c;
		if (c == '\n') break;
	}
	_unlock_file(fp);
	if (!len) return -1;
	/* accept lists written by Windows editors */
	if (len >= 2 && (*line)[len - 1] == '\n' && (*line)[len - 2] == '\r') (*line)[--len - 1] = '\n';
	(*line)[len] = '\0';
	return (ssize_t) len;
}

/*
 * glibc's qsort() is a stable merge sort, the Windows CRT's is an unstable
 * quicksort. Several engines sort records with ties, so the assembly would
 * depend on the platform. This is a bottom-up stable merge sort; like glibc it
 * falls back to an in-place sort when the scratch copy would need more than a
 * quarter of the physical memory.
 */
static inline void cp(char *d, const char *s, size_t size)
{
	switch (size) {
	case 4: memcpy(d, s, 4); break;
	case 8: memcpy(d, s, 8); break;
	case 16: memcpy(d, s, 16); break;
	case 32: memcpy(d, s, 32); break;
	default: memcpy(d, s, size);
	}
}

void nd_qsort(void *base, size_t n, size_t size, int (*cmp)(const void *, const void *))
{
	enum { RUN = 8 };
	char stackbuf[2048], *tmp = stackbuf, *a = (char *) base;
	if (n < 2 || size == 0) return;
	if (n * size > sizeof(stackbuf)) {
		tmp = NULL;
		if (n * size > ((size_t) 64 << 20)) {
			MEMORYSTATUSEX ms;
			ms.dwLength = sizeof(ms);
			if (GlobalMemoryStatusEx(&ms) && n * size > ms.ullTotalPhys / 4) {
				qsort(base, n, size, cmp);
				return;
			}
		}
		tmp = (char *) malloc(n * size);
		if (!tmp) { qsort(base, n, size, cmp); return; }
	}
	{ /* insertion-sorted runs; one element of scratch is enough */
		size_t s;
		for (s = 0; s < n; s += RUN) {
			size_t e = s + RUN < n ? s + RUN : n, i;
			for (i = s + 1; i < e; ++i) {
				size_t j = i;
				if (cmp(a + (i - 1) * size, a + i * size) <= 0) continue;
				cp(tmp, a + i * size, size);
				do {
					cp(a + j * size, a + (j - 1) * size, size);
					--j;
				} while (j > s && cmp(a + (j - 1) * size, tmp) > 0);
				cp(a + j * size, tmp, size);
			}
		}
	}
	{
		char *src = a, *dst = tmp;
		size_t w, s;
		for (w = RUN; w < n; w *= 2) {
			for (s = 0; s < n; s += 2 * w) {
				size_t m = s + w < n ? s + w : n, e = s + 2 * w < n ? s + 2 * w : n;
				char *l = src + s * size, *le = src + m * size, *r = le, *re = src + e * size;
				char *d = dst + s * size;
				if (r == re || cmp(r - size, r) <= 0) { memcpy(d, l, re - l); continue; }
				while (l < le && r < re) {
					if (cmp(l, r) <= 0) { cp(d, l, size); l += size; }
					else { cp(d, r, size); r += size; }
					d += size;
				}
				if (l < le) memcpy(d, l, le - l);
				else if (r < re) memcpy(d, r, re - r);
			}
			char *t = src; src = dst; dst = t;
		}
		if (src != a) memcpy(a, src, n * size);
	}
	if (tmp != stackbuf) free(tmp);
}

char *nd_dirname(char *path)
{
	size_t i = strlen(path);
	while (i > 0 && path[i - 1] != '/' && path[i - 1] != '\\') --i;
	if (i == 0) { strcpy(path, "."); return path; } /* callers never pass "" */
	while (i > 1 && (path[i - 1] == '/' || path[i - 1] == '\\')) --i;
	if (i == 2 && path[1] == ':') ++i; /* keep the root of "C:/file" */
	path[i] = '\0';
	return path;
}

char *nd_getcwd(char *buf, size_t size)
{
	wchar_t *w = _wgetcwd(NULL, 0);
	char *p;
	if (!w) return NULL;
	int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, buf, (int) size, NULL, NULL);
	free(w);
	if (n <= 0) { errno = ERANGE; return NULL; }
	for (p = buf; *p; ++p) if (*p == '\\') *p = '/'; /* never part of a UTF-8 multibyte sequence */
	return buf;
}

int64_t nd_peakrss(void)
{
	PROCESS_MEMORY_COUNTERS pmc;
	if (!GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc))) return 0;
	return (int64_t) pmc.PeakWorkingSetSize;
}

double nd_cputime(void)
{
	FILETIME c, e, k, u;
	if (!GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u)) return 0;
	return 1e-7 * ((((uint64_t) k.dwHighDateTime << 32) | k.dwLowDateTime)
		+ (((uint64_t) u.dwHighDateTime << 32) | u.dwLowDateTime));
}

/* ---- lazily committed memory ---- */
#define LAZY_MIN ((size_t) 1 << 20)
#define LAZY_CHUNK ((size_t) 1 << 18)
#define LAZY_SLOTS 4096

static struct { char *volatile base; volatile size_t size; } lazy_tab[LAZY_SLOTS];
static volatile LONG lazy_hi = 0;
static INIT_ONCE lazy_once = INIT_ONCE_STATIC_INIT;

static LONG CALLBACK lazy_fault(EXCEPTION_POINTERS *ep)
{
	const EXCEPTION_RECORD *r = ep->ExceptionRecord;
	if (r->ExceptionCode != EXCEPTION_ACCESS_VIOLATION || r->NumberParameters < 2) return EXCEPTION_CONTINUE_SEARCH;
	char *a = (char *) r->ExceptionInformation[1];
	LONG i, n = lazy_hi;
	for (i = 0; i < n; ++i) {
		char *b = lazy_tab[i].base;
		size_t size = lazy_tab[i].size;
		if (!b || a < b || a >= b + size) continue;
		size_t off = (size_t) (a - b) / LAZY_CHUNK * LAZY_CHUNK;
		size_t len = size - off < LAZY_CHUNK ? size - off : LAZY_CHUNK;
		if (VirtualAlloc(b + off, len, MEM_COMMIT, PAGE_READWRITE)) return EXCEPTION_CONTINUE_EXECUTION;
		static const char msg[] = "[ERROR] out of memory: reduce the number of parallel processes/threads or close other programs\n";
		DWORD w;
		WriteFile(GetStdHandle(STD_ERROR_HANDLE), msg, sizeof(msg) - 1, &w, NULL);
		TerminateProcess(GetCurrentProcess(), 3);
	}
	return EXCEPTION_CONTINUE_SEARCH;
}

static BOOL CALLBACK lazy_init(PINIT_ONCE o, PVOID p, PVOID *c)
{
	(void) o; (void) p; (void) c;
	return AddVectoredExceptionHandler(1, lazy_fault) != NULL;
}

void *nd_lazy_malloc(size_t size)
{
	if (size < LAZY_MIN || !InitOnceExecuteOnce(&lazy_once, lazy_init, NULL, NULL)) return malloc(size);
	char *b = (char *) VirtualAlloc(NULL, size, MEM_RESERVE, PAGE_READWRITE);
	if (!b) return NULL;
	LONG i;
	for (i = 0; i < LAZY_SLOTS; ++i) {
		if (lazy_tab[i].base) continue;
		/* a free slot always has size 0, so a concurrent fault never sees a stale size */
		if (InterlockedCompareExchangePointer((PVOID volatile *) &lazy_tab[i].base, b, NULL) == NULL) {
			lazy_tab[i].size = size;
			LONG h = lazy_hi;
			while (h < i + 1) {
				LONG o = InterlockedCompareExchange(&lazy_hi, i + 1, h);
				if (o == h) break;
				h = o;
			}
			MemoryBarrier();
			return b;
		}
	}
	VirtualFree(b, 0, MEM_RELEASE);
	return malloc(size);
}

void nd_lazy_free(void *p)
{
	LONG i, n = lazy_hi;
	if (!p) return;
	for (i = 0; i < n; ++i) {
		if (lazy_tab[i].base != (char *) p) continue;
		lazy_tab[i].size = 0;
		MemoryBarrier();
		InterlockedExchangePointer((PVOID volatile *) &lazy_tab[i].base, NULL);
		VirtualFree(p, 0, MEM_RELEASE);
		return;
	}
	free(p);
}
