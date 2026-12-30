#include "metaeuk_compat.h"
#include "sys/statvfs.h"
#undef mkdir
#undef symlink
#include <windows.h>
#include <string>
#include <cerrno>
#include <cstring>

int _CRT_glob = 0; /* do not expand wildcards in arguments */

int me_mkdir(const char *p) { return _mkdir(p); }

int me_rename(const char *a, const char *b)
{
	/* a virus scanner may hold a fresh file for a moment */
	for (int i = 0; i < 50; ++i) {
		if (MoveFileExA(a, b, MOVEFILE_REPLACE_EXISTING | MOVEFILE_COPY_ALLOWED)) return 0;
		DWORD e = GetLastError();
		if (e != ERROR_ACCESS_DENIED && e != ERROR_SHARING_VIOLATION) break;
		Sleep(100);
	}
	errno = EACCES;
	return -1;
}

int me_setenv(const char *k, const char *v, int overwrite)
{
	if (!overwrite && getenv(k)) return 0;
	return _putenv_s(k, v);
}

int me_unsetenv(const char *k) { return _putenv_s(k, ""); }

/* symbolic links need a special privilege: "latest" folders are skipped, files become hard links or copies */
int me_symlink(const char *target, const char *link)
{
	DWORD a = GetFileAttributesA(target);
	if (a == INVALID_FILE_ATTRIBUTES) { errno = ENOENT; return -1; }
	if (a & FILE_ATTRIBUTE_DIRECTORY) return 0;
	if (CreateHardLinkA(link, target, NULL) || CopyFileA(target, link, FALSE)) return 0;
	errno = EACCES;
	return -1;
}

char *me_realpath(const char *path, char *)
{
	if (GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) { errno = ENOENT; return NULL; }
	char *b = (char *) malloc(32768);
	if (!b || !GetFullPathNameA(path, 32768, b, NULL)) { free(b); return NULL; }
	for (char *p = b; *p; ++p) if (*p == '\\') *p = '/';
	return b;
}

long long sysconf(int what)
{
	SYSTEM_INFO si;
	GetSystemInfo(&si);
	if (what == _SC_PAGESIZE) return si.dwPageSize;
	if (what == _SC_NPROCESSORS_ONLN) return si.dwNumberOfProcessors;
	if (what == _SC_PHYS_PAGES) {
		MEMORYSTATUSEX ms;
		ms.dwLength = sizeof(ms);
		GlobalMemoryStatusEx(&ms);
		return (long long) (ms.ullTotalPhys / si.dwPageSize);
	}
	return -1; /* L2 size: the caller has a default */
}

int statvfs(const char *path, struct statvfs *s)
{
	ULARGE_INTEGER avail;
	if (!GetDiskFreeSpaceExA(path, &avail, NULL, NULL)) return -1;
	s->f_frsize = s->f_bsize = 4096;
	s->f_bfree = s->f_bavail = avail.QuadPart / 4096;
	return 0;
}

/* quoting rules of CommandLineToArgvW and the C runtime */
static void quote(std::string &out, const char *a)
{
	if (!out.empty()) out += ' ';
	if (*a && !strpbrk(a, " \t\"")) { out += a; return; }
	out += '"';
	for (;; ++a) {
		size_t bs = 0;
		while (*a == '\\') { ++a; ++bs; }
		if (!*a) { out.append(bs * 2, '\\'); break; }
		if (*a == '"') out.append(bs * 2 + 1, '\\');
		else out.append(bs, '\\');
		out += *a;
	}
	out += '"';
}

void me_exec(const char *program, char *const *argv)
{
	char exe[32768];
	GetModuleFileNameA(NULL, exe, sizeof(exe));
	std::string sh(exe);
	sh = sh.substr(0, sh.find_last_of("\\/") + 1) + "sh.exe";
	std::string cmd;
	quote(cmd, sh.c_str());
	quote(cmd, "-e"); /* the scripts start with "#!/bin/sh -e" */
	quote(cmd, program);
	for (argv += 1; *argv; ++argv) quote(cmd, *argv);
	STARTUPINFOA si;
	PROCESS_INFORMATION pi;
	ZeroMemory(&si, sizeof(si));
	si.cb = sizeof(si);
	if (!CreateProcessA(sh.c_str(), &cmd[0], NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) {
		fprintf(stderr, "Cannot start %s (error %lu)\n", sh.c_str(), GetLastError());
		_exit(1);
	}
	DWORD code = 1;
	WaitForSingleObject(pi.hProcess, INFINITE);
	GetExitCodeProcess(pi.hProcess, &code);
	_exit((int) code);
}

ssize_t me_getline(char **line, size_t *n, FILE *fp)
{
	size_t len = 0;
	int c;
	while ((c = getc(fp)) != EOF) {
		if (len + 2 > *n || !*line) {
			size_t m = *n < 128 ? 256 : *n * 2;
			char *p = (char *) realloc(*line, m);
			if (!p) return -1;
			*line = p;
			*n = m;
		}
		(*line)[len++] = (char) c;
		if (c == '\n') break;
	}
	if (!len) return -1;
	(*line)[len] = 0;
	return (ssize_t) len;
}

/* every file is binary, as on Linux */
__attribute__((constructor)) static void me_init()
{
	*__p__fmode() = _fmode = _O_BINARY;
	_setmode(0, _O_BINARY);
	_setmode(1, _O_BINARY);
	_setmode(2, _O_BINARY);
	SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
}
