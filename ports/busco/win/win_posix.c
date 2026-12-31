/* mmap() on top of the Win32 API. Offsets must be multiples of 64 KiB (the engines map whole files). */
#include <windows.h>
#include <io.h>
#include <errno.h>
#include <stdint.h>
#include "sys/mman.h"

void *nd_mmap(void *addr, size_t len, int prot, int flags, int fd, int64_t off)
{
	(void) addr;
	if (len == 0) { errno = EINVAL; return MAP_FAILED; }
	if (flags & MAP_ANONYMOUS) {
		void *p = VirtualAlloc(NULL, len, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
		if (!p) { errno = ENOMEM; return MAP_FAILED; }
		return p;
	}
	int priv = (prot & PROT_WRITE) && (flags & MAP_PRIVATE);
	HANDLE f = (HANDLE) _get_osfhandle(fd);
	if (f == INVALID_HANDLE_VALUE) { errno = EBADF; return MAP_FAILED; }
	HANDLE m = CreateFileMappingW(f, NULL, priv ? PAGE_WRITECOPY : (prot & PROT_WRITE) ? PAGE_READWRITE : PAGE_READONLY, 0, 0, NULL);
	if (!m) { errno = ENOMEM; return MAP_FAILED; }
	void *p = MapViewOfFile(m, priv ? FILE_MAP_COPY : (prot & PROT_WRITE) ? FILE_MAP_WRITE : FILE_MAP_READ,
	                        (DWORD) ((uint64_t) off >> 32), (DWORD) off, len);
	CloseHandle(m); /* the view keeps the mapping alive */
	if (!p) { errno = ENOMEM; return MAP_FAILED; }
	return p;
}

int nd_munmap(void *addr, size_t len)
{
	(void) len;
	if (UnmapViewOfFile(addr)) return 0;
	return VirtualFree(addr, 0, MEM_RELEASE) ? 0 : -1;
}
