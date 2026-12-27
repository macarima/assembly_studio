/* no backtrace() with mingw-w64: crash handlers print the message only */
#pragma once
static inline int backtrace(void **a, int n) { (void) a; (void) n; return 0; }
static inline char **backtrace_symbols(void *const *a, int n) { (void) a; (void) n; return 0; }
