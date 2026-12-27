/* Windows has no <regex.h>. Only the =~ operator of htslib filter expressions uses it, which then reports an invalid expression. */
#ifndef WIN_REGEX_STUB_H
#define WIN_REGEX_STUB_H
#include <stddef.h>
#include <string.h>
#define REG_EXTENDED 1
#define REG_NOSUB 2
typedef struct { int unused; } regex_t;
typedef struct { int rm_so, rm_eo; } regmatch_t;
static inline int regcomp(regex_t *r, const char *s, int f) { (void) r; (void) s; (void) f; return 1; }
static inline int regexec(const regex_t *r, const char *s, size_t n, regmatch_t *m, int f) { (void) r; (void) s; (void) n; (void) m; (void) f; return 1; }
static inline size_t regerror(int e, const regex_t *r, char *b, size_t n) { (void) e; (void) r; if (n) { strncpy(b, "not supported on Windows", n - 1); b[n - 1] = 0; } return 0; }
static inline void regfree(regex_t *r) { (void) r; }
#endif
