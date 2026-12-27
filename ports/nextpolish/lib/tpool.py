"""Ordered, bounded map over threads.

Replaces multiprocessing.Pool: Windows has no fork(), so worker processes could
not share the reads that are cached in memory. The heavy work happens inside
ctypes calls, which release the GIL. Results come back in input order, which
also makes the output independent of thread timing.
"""
import threading

STACK_SIZE = 64 << 20  # address space only; pages are committed on use


def imap_ordered(func, items, threads, initializer=None):
	"""yield func(state, item) for each item; state = initializer() is private to a thread"""
	items = iter(items)
	backlog = threads * 32
	pull = threading.Lock()
	cond = threading.Condition()
	results = {}
	st = {'pulled': 0, 'emitted': 0, 'alive': threads, 'error': None}

	def work():
		try:
			state = initializer() if initializer else None
			while True:
				with pull:
					with cond:
						while st['pulled'] - st['emitted'] >= backlog and not st['error']:
							cond.wait()
						if st['error']:
							return
					try:
						item = next(items)
					except StopIteration:
						return
					i = st['pulled']
					st['pulled'] += 1
				r = func(state, item)
				del item
				with cond:
					results[i] = r
					cond.notify_all()
		except BaseException as e:
			with cond:
				st['error'] = st['error'] or e
		finally:
			with cond:
				st['alive'] -= 1
				cond.notify_all()

	old = threading.stack_size(STACK_SIZE)
	try:
		for _ in range(threads):
			threading.Thread(target=work, daemon=True).start()
	finally:
		threading.stack_size(old)

	try:
		while True:
			with cond:
				while st['emitted'] not in results and st['alive'] and not st['error']:
					cond.wait(1)  # the timeout keeps Ctrl-C responsive
				if st['error']:
					raise st['error']
				if st['emitted'] not in results:
					return
				r = results.pop(st['emitted'])
				st['emitted'] += 1
				cond.notify_all()
			yield r
	except GeneratorExit:
		with cond:
			st['error'] = st['error'] or RuntimeError('stopped')
			cond.notify_all()
		raise
