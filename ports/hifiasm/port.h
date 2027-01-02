/*
 * port.h - force-included (-include) in every source file of hifiasm, after win_compat.h or mac_compat.h.
 *  - fread/fwrite in pieces: Windows and macOS fail with more than 2 to 4 GB in one call
 *  - X.bin, from which hifiasm goes on after it was stopped, is written as X.bin.part and gets its
 *    name when it is complete; hifiasm does not notice a file that was cut off
 *  - a file that could not be written completely (disk full) ends the program
 *  - Windows: big blocks grow in place (see ports/wtdbg2/win/wt_win.h); running out of memory gives a message
 */
#ifndef HF_PORT_H
#define HF_PORT_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <zlib.h>

FILE *hf_fopen(const char *path, const char *mode);
int hf_fclose(FILE *fp);
size_t hf_fread(void *p, size_t size, size_t n, FILE *fp);
size_t hf_fwrite(const void *p, size_t size, size_t n, FILE *fp);

#ifdef _WIN32
extern "C" {
void *wt_malloc(size_t size);
void *wt_calloc(size_t n, size_t size);
void *wt_realloc(void *p, size_t size);
void wt_free(void *p);
}
#endif

#ifndef HF_PORT_IMPL
#undef fopen
#undef fclose
#undef fread
#undef fwrite
#define fopen(p, m) hf_fopen(p, m)
#define fclose(f) hf_fclose(f)
#define fread(p, s, n, f) hf_fread(p, s, n, f)
#define fwrite(p, s, n, f) hf_fwrite(p, s, n, f)
#ifdef _WIN32
#define fseek(f, o, w) _fseeki64(f, o, w)
#define malloc(s) wt_malloc(s)
#define calloc(n, s) wt_calloc(n, s)
#define realloc(p, s) wt_realloc(p, s)
#define free(p) wt_free(p)
#define bzero(p, n) memset(p, 0, n)
/* only for the bloom filter; a big one starts at a page */
#define posix_memalign(p, a, s) (*(p) = wt_malloc(s), 0)
#endif
#endif
#endif
