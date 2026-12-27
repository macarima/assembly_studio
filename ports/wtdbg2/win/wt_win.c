#define ND_WIN_COMPAT_IMPL
#define WT_WIN_IMPL
#include "wt_win.h"
#include <windows.h>
#include <psapi.h>
#include <errno.h>

/* ---- waiting ---- */
#ifndef CREATE_WAITABLE_TIMER_HIGH_RESOLUTION
#define CREATE_WAITABLE_TIMER_HIGH_RESOLUTION 2
#endif

static __thread HANDLE nap_timer;
static __thread int nap_state; /* 0: no timer yet, 1: ready, -1: not available */
static __thread long long nap_last;
static __thread int nap_streak;

/*
 * wtdbg2 polls with sleeps of 1-10 ns, which take about 50 us on Linux. Sleep()
 * cannot wait less than 1 ms, so yield for the first rounds of a wait and then
 * use a high resolution timer (0.5 ms).
 */
void wt_nano_sleep(unsigned long long nsec)
{
	LARGE_INTEGER t;
	static long long freq;
	if (nsec >= 1000000) { Sleep((DWORD) (nsec / 1000000)); return; }
	if (!freq) { QueryPerformanceFrequency(&t); freq = t.QuadPart; }
	QueryPerformanceCounter(&t);
	/* a call soon after the last one belongs to the same wait */
	if (t.QuadPart - nap_last > freq / 20000) nap_streak = 0;
	if (nap_streak < 200) {
		int i;
		++nap_streak;
		for (i = 0; i < 20; ++i) YieldProcessor();
		SwitchToThread();
	} else {
		if (nap_state == 0) {
			nap_timer = CreateWaitableTimerExW(NULL, NULL, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
			nap_state = nap_timer ? 1 : -1;
		}
		t.QuadPart = -5000;
		if (nap_state == 1 && SetWaitableTimer(nap_timer, &t, 0, NULL, NULL, FALSE)) WaitForSingleObject(nap_timer, 20);
		else Sleep(1);
	}
	QueryPerformanceCounter(&t);
	nap_last = t.QuadPart;
}

int wt_mutex_lock(wt_lock_t *m) { AcquireSRWLockExclusive((SRWLOCK *) m); return 0; }
int wt_mutex_unlock(wt_lock_t *m) { ReleaseSRWLockExclusive((SRWLOCK *) m); return 0; }
int wt_cond_signal(wt_lock_t *c) { WakeConditionVariable((CONDITION_VARIABLE *) c); return 0; }
int wt_cond_wait_1ms(wt_lock_t *c, wt_lock_t *m)
{
	return SleepConditionVariableSRW((CONDITION_VARIABLE *) c, (SRWLOCK *) m, 1, 0) ? 0 : ETIMEDOUT;
}

/* ---- files ---- */
static int attr_is(const char *path, int dir)
{
	struct _stat64 s;
	int n = MultiByteToWideChar(CP_UTF8, 0, path, -1, NULL, 0), r;
	wchar_t *w = (wchar_t *) malloc((n + 1) * sizeof(wchar_t));
	if (!w || n <= 0) { free(w); return 0; }
	MultiByteToWideChar(CP_UTF8, 0, path, -1, w, n);
	r = _wstat64(w, &s);
	free(w);
	if (r) return 0;
	return (s.st_mode & S_IFMT) == (dir ? S_IFDIR : S_IFREG);
}
int wt_file_exists(const char *path) { return attr_is(path, 0); }
int wt_dir_exists(const char *path) { return attr_is(path, 1); }

FILE *wt_memstream(void)
{
	static volatile LONG serial;
	wchar_t dir[MAX_PATH + 2], path[MAX_PATH + 64];
	HANDLE h;
	FILE *fp = NULL;
	int fd;
	if (!GetTempPathW(MAX_PATH + 1, dir)) wcscpy(dir, L".\\");
	_snwprintf(path, MAX_PATH + 63, L"%lswtdbg2-%lu-%ld.tmp", dir, GetCurrentProcessId(), InterlockedIncrement(&serial));
	h = CreateFileW(path, GENERIC_READ | GENERIC_WRITE | DELETE, FILE_SHARE_DELETE, NULL, CREATE_ALWAYS,
			FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, NULL);
	if (h != INVALID_HANDLE_VALUE) {
		fd = _open_osfhandle((intptr_t) h, _O_RDWR | _O_BINARY);
		if (fd >= 0) fp = _fdopen(fd, "w+b");
	}
	if (!fp) { fprintf(stderr, "[ERROR] cannot create a temporary file in the TEMP folder\n"); exit(1); }
	setvbuf(fp, NULL, _IOFBF, 1 << 20);
	return fp;
}

void wt_memstream_sync(FILE *fp, char **buf, size_t len)
{
	/* positioned reads: the stream itself stays where it is */
	HANDLE h = (HANDLE) _get_osfhandle(_fileno(fp));
	size_t off = 0;
	LARGE_INTEGER zero, pos;
	*buf = (char *) wt_realloc(*buf, len + 1);
	zero.QuadPart = 0;
	SetFilePointerEx(h, zero, &pos, FILE_CURRENT);
	while (off < len) {
		OVERLAPPED o;
		DWORD n = 0, want = len - off > (1 << 30) ? (1 << 30) : (DWORD) (len - off);
		memset(&o, 0, sizeof(o));
		o.Offset = (DWORD) off;
		o.OffsetHigh = (DWORD) (off >> 32);
		if (!ReadFile(h, *buf + off, want, &n, &o) || n == 0) {
			fprintf(stderr, "[ERROR] cannot write to the TEMP folder, the disk may be full\n");
			exit(1);
		}
		off += n;
	}
	SetFilePointerEx(h, pos, NULL, FILE_BEGIN); /* ReadFile() moved it */
	(*buf)[len] = 0;
}

static int is_disk(FILE *fp)
{
	return GetFileType((HANDLE) _get_osfhandle(_fileno(fp))) == FILE_TYPE_DISK;
}
long long wt_ftell(FILE *fp) { return is_disk(fp) ? _ftelli64(fp) : -1; }
int wt_fseek(FILE *fp, long long off, int whence) { return is_disk(fp) ? _fseeki64(fp, off, whence) : -1; }

int wt_fclose(FILE *fp)
{
	int bad = ferror(fp);
	if (fclose(fp) || bad) {
		fprintf(stderr, "\n[ERROR] a file could not be read or written completely (disk full?)\n");
		fflush(stderr);
		TerminateProcess(GetCurrentProcess(), 4);
	}
	return 0;
}

FILE *wt_popen(const char *cmd)
{
	int n = MultiByteToWideChar(CP_UTF8, 0, cmd, -1, NULL, 0);
	wchar_t *w = (wchar_t *) malloc((n + 1) * sizeof(wchar_t));
	FILE *fp;
	if (!w || n <= 0) { free(w); return NULL; }
	MultiByteToWideChar(CP_UTF8, 0, cmd, -1, w, n);
	fp = _wpopen(w, L"rb");
	free(w);
	return fp;
}

void *wt_mmap_read(size_t size, int fd)
{
	HANDLE m = CreateFileMappingW((HANDLE) _get_osfhandle(fd), NULL, PAGE_READONLY, 0, 0, NULL);
	void *p;
	(void) size;
	if (!m) return MAP_FAILED;
	p = MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0);
	CloseHandle(m);
	return p ? p : MAP_FAILED;
}
int munmap(void *p, size_t size) { (void) size; return UnmapViewOfFile(p) ? 0 : -1; }
int getpagesize(void) { return 4096; }

/* ---- system information ---- */
int wt_sys_info(unsigned long long *memtotal, unsigned long long *memavail, int *ncpu)
{
	MEMORYSTATUSEX ms;
	ms.dwLength = sizeof(ms);
	GlobalMemoryStatusEx(&ms);
	if (memtotal) *memtotal = ms.ullTotalPhys;
	if (memavail) *memavail = ms.ullAvailPhys;
	if (ncpu) *ncpu = (int) GetActiveProcessorCount(ALL_PROCESSOR_GROUPS);
	return 0;
}

int wt_proc_info(unsigned long long *rss, unsigned long long *commit, double *utime, double *stime)
{
	PROCESS_MEMORY_COUNTERS p;
	FILETIME c, e, k, u;
	memset(&p, 0, sizeof(p));
	GetProcessMemoryInfo(GetCurrentProcess(), &p, sizeof(p));
	*rss = p.WorkingSetSize;
	*commit = p.PagefileUsage;
	*utime = *stime = 0;
	if (GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u)) {
		*utime = 1e-7 * (((unsigned long long) u.dwHighDateTime << 32) | u.dwLowDateTime);
		*stime = 1e-7 * (((unsigned long long) k.dwHighDateTime << 32) | k.dwLowDateTime);
	}
	return 0;
}

/* ---- rand48 ---- */
static unsigned long long r48; /* glibc starts from 0 when srand48() was not called */
static unsigned long long next48(void) { return r48 = (r48 * 0x5DEECE66DULL + 0xB) & 0xFFFFFFFFFFFFULL; }
void wt_srand48(long seed) { r48 = ((unsigned long long) (unsigned) seed << 16) | 0x330E; }
long wt_lrand48(void) { return (long) (next48() >> 17); }
double wt_drand48(void) { return (double) next48() / 281474976710656.0; }

/* ---- big blocks ---- */
#define BIG ((size_t) 32 << 20)
#define PAGE ((size_t) 4096)
#define RNDUP(x, a) (((x) + (a) - 1) / (a) * (a))
#define NBUCKET 4096

typedef struct big_s {
	struct big_s *next;
	char *base; /* the user pointer is base + PAGE */
	size_t size, committed, reserved; /* committed and reserved include the first page */
} big_t;
static big_t *big_tab[NBUCKET];
static SRWLOCK big_lock = SRWLOCK_INIT;
#define HASH(p) (((uintptr_t) (p) >> 16) * 2654435761U >> 7 & (NBUCKET - 1))

static void no_memory(size_t size)
{
	MEMORYSTATUSEX ms;
	ms.dwLength = sizeof(ms);
	GlobalMemoryStatusEx(&ms);
	fprintf(stderr, "\n[ERROR] out of memory: could not allocate %.1f GB more (%.1f GB of RAM and page file left)\n",
		size / 1073741824.0, ms.ullAvailPageFile / 1073741824.0);
	fflush(stderr);
	TerminateProcess(GetCurrentProcess(), 3);
}

/* only pointers at offset 4096 of a 64 KB unit can be big blocks, so the lock is rarely taken */
static big_t *big_find(void *p, int unlink_it)
{
	char *base = (char *) p - PAGE;
	big_t **q, *b;
	if (((uintptr_t) p & 0xFFFF) != PAGE) return NULL;
	AcquireSRWLockExclusive(&big_lock);
	for (q = &big_tab[HASH(base)]; (b = *q) && b->base != base; q = &b->next);
	if (b && unlink_it) *q = b->next;
	ReleaseSRWLockExclusive(&big_lock);
	return b;
}

static void *big_new(size_t size)
{
	size_t need = RNDUP(size, PAGE) + PAGE, room = RNDUP(size * 4 + ((size_t) 4 << 30), 65536);
	big_t *b = (big_t *) malloc(sizeof(big_t));
	if (!b) no_memory(size);
	b->base = (char *) VirtualAlloc(NULL, room, MEM_RESERVE, PAGE_READWRITE);
	if (!b->base) { room = need; b->base = (char *) VirtualAlloc(NULL, room, MEM_RESERVE, PAGE_READWRITE); }
	if (!b->base || !VirtualAlloc(b->base, need, MEM_COMMIT, PAGE_READWRITE)) no_memory(size);
	b->size = size; b->committed = need; b->reserved = room;
	AcquireSRWLockExclusive(&big_lock);
	b->next = big_tab[HASH(b->base)];
	big_tab[HASH(b->base)] = b;
	ReleaseSRWLockExclusive(&big_lock);
	return b->base + PAGE;
}

void *wt_malloc(size_t size)
{
	void *p;
	if (size >= BIG) return big_new(size);
	if (!(p = malloc(size ? size : 1))) no_memory(size);
	return p;
}

void *wt_calloc(size_t n, size_t size)
{
	void *p;
	if (size && n > (size_t) -1 / size) no_memory((size_t) -1);
	if (n * size >= BIG) return big_new(n * size); /* fresh pages are zero */
	if (!(p = calloc(n ? n : 1, size ? size : 1))) no_memory(n * size);
	return p;
}

void wt_free(void *p)
{
	big_t *b;
	if (!p) return;
	if ((b = big_find(p, 1))) { VirtualFree(b->base, 0, MEM_RELEASE); free(b); }
	else free(p);
}

void *wt_realloc(void *p, size_t size)
{
	big_t *b;
	void *q;
	if (!p) return wt_malloc(size);
	if ((b = big_find(p, 0))) {
		size_t need = RNDUP(size, PAGE) + PAGE;
		if (need <= b->reserved) {
			if (need > b->committed && !VirtualAlloc(b->base + b->committed, need - b->committed, MEM_COMMIT, PAGE_READWRITE))
				no_memory(need - b->committed);
			if (need < b->committed) VirtualFree(b->base + need, b->committed - need, MEM_DECOMMIT);
			b->committed = need;
			b->size = size;
			return p;
		}
		q = wt_malloc(size);
		memcpy(q, p, size < b->size ? size : b->size);
		wt_free(p);
		return q;
	}
	if (size >= BIG) {
		size_t old = _msize(p);
		q = big_new(size);
		memcpy(q, p, old < size ? old : size);
		free(p);
		return q;
	}
	if (!(q = realloc(p, size ? size : 1))) no_memory(size);
	return q;
}
