#ifndef KTHREAD_H
#define KTHREAD_H
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

void kt_for(int n_threads, void (*func)(void*,int64_t,int), void *data, int64_t n);
void kt_pipeline(int n_threads, void *(*func)(void*, int, void*), void *shared_data, int n_steps);

#ifdef __cplusplus
}
#endif

#endif
