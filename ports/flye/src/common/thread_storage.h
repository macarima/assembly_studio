//This file is a part of the Flye package.
//Released under the BSD license (see LICENSE file)

#pragma once

//PER_THREAD(type, name): "name" is a reference to an object of this thread
//that is kept between the calls and destroyed when the thread ends.
//
//With mingw-w64, "thread_local" is emulated, and at the end of a thread the
//storage can be freed before the destructors run, which crashes for types that own
//memory. An access is also a function call, which is slow in tight loops.

#ifdef _WIN32

#include <pthread.h>
#include <new>

template <class T>
class PerThread
{
public:
	PerThread()
	{
		if (pthread_key_create(&_key, [](void* p) {delete static_cast<T*>(p);})) 
		{
			throw std::bad_alloc();
		}
	}

	T& get()
	{
		T* p = static_cast<T*>(pthread_getspecific(_key));
		if (!p)
		{
			p = new T();
			if (pthread_setspecific(_key, p)) 
			{
				delete p;
				throw std::bad_alloc();
			}
		}
		return *p;
	}

private:
	pthread_key_t _key;
};

#define PER_THREAD(type, name) \
	static PerThread<type> name##Tls; \
	type& name = name##Tls.get()

#else

#define PER_THREAD(type, name) \
	thread_local type name##Tls; \
	type& name = name##Tls

#endif
