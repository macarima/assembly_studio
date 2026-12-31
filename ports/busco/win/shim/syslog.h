#pragma once
#define LOG_ERR 3
#define LOG_INFO 6
#define LOG_PID 1
#define LOG_USER 8
#define syslog(...) ((void)0)
#define openlog(...) ((void)0)
#define closelog() ((void)0)
#define vsyslog(...) ((void)0)
#define getppid() 0
#define getuid() 0
#define geteuid() 0
#define getgid() 0
#define getegid() 0
