#pragma once
struct statvfs { unsigned long long f_bfree, f_frsize, f_bavail, f_bsize; };
int statvfs(const char *path, struct statvfs *s);
