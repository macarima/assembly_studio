#ifndef WIN_BWA_WIN_H
#define WIN_BWA_WIN_H
int fsync(int fd);
#define index(s, c) strchr(s, c)
void srand48(long seed);
long lrand48(void);
double drand48(void);
#endif
