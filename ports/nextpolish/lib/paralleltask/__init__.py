"""
In-process replacement for the ParallelTask package (local jobs only).

ParallelTask writes bash scripts and forks a shell for each of them, neither of
which exists on Windows. This module keeps its on-disk layout (task.sh,
task.sh.work/<name>N/<prefix>.sh, *.done, .o/.e logs), so a run can be resumed,
but starts the engine programs directly.

The job lines may use the only shell syntax NextDenovo and NextPolish generate:
	prog args ; prog args | prog args ; ln -sf SRC DST ; cat FILE... > DST
`group` consecutive lines of task.sh make one job.
"""
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from kit import plog, pmkdir, open

__all__ = ['Task', 'plog']

log = plog()
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def parse_line(line):
	"""-> list of pipelines, each a list of argv lists"""
	lex = shlex.shlex(line, posix=True, punctuation_chars=';|')
	lex.whitespace_split = True
	lex.commenters = ''
	pipelines, cur = [], [[]]
	for tok in lex:
		if tok and not tok.strip(';'):
			if cur[-1]:
				pipelines.append(cur)
			cur = [[]]
		elif tok == '|':
			cur.append([])
		else:
			cur[-1].append(tok)
	if cur[-1]:
		pipelines.append(cur)
	return pipelines


def link(src, dst, cwd):
	"""ln -sf; symbolic links need a privilege on Windows, so hard-link or copy"""
	src, dst = os.path.join(cwd, src), os.path.join(cwd, dst)
	if os.path.lexists(dst):
		os.remove(dst)
	try:
		os.link(src, dst)
	except OSError:  # FAT/exFAT and some network drives
		shutil.copyfile(src, dst)


def concat(srcs, dst, cwd):
	"""cat SRC... > DST"""
	with open(os.path.join(cwd, dst), 'wb') as OUT:
		for src in srcs:
			with open(os.path.join(cwd, src), 'rb') as IN:
				shutil.copyfileobj(IN, OUT, 1 << 20)


class Job(object):

	def __init__(self, path):
		self.path = path
		self.out = path + '.o'
		self.err = path + '.e'

	def is_finished(self):
		return os.path.exists(self.path + '.done')

	def set_task_finished(self):
		with open(self.path + '.done', 'w'):
			pass


class Task(object):

	def __init__(self, path, group=1, max_subtask=300, job_prefix='subjob', dir_prefix='work', convert_path=True, **_):
		self.job = Job(path)
		self.max_subtask = max_subtask
		self.group = group
		self.job_prefix = job_prefix
		self.dir_prefix = dir_prefix
		self.run = None
		self._jobs = [] if self.is_finished() else self._write_subtasks()

	def _write_subtasks(self):
		with open(self.job.path) as IN:
			tasks = [l.strip() for l in IN if l.strip() and not l.startswith('#')]
		tasks = ['\n'.join(tasks[i:i + self.group]) for i in range(0, len(tasks), self.group)]
		n = len(tasks)
		width = len(str(n))
		jobs = []
		for i, task in enumerate(tasks):
			d = self.job.path + '.work/'
			if n > self.max_subtask:
				d += '%s%0*d/' % (self.dir_prefix, len(str(n // self.max_subtask)), (i + 1) // self.max_subtask)
			d += '%s%0*d' % (self.dir_prefix, width, i + 1)
			job = Job(d + '/' + self.job_prefix + '.sh')
			if not job.is_finished():
				pmkdir(d)
				with open(job.path, 'w') as OUT:
					OUT.write(task + '\n')
			jobs.append(job)
		return jobs

	@property
	def jobs(self):
		if not self._jobs:
			self._jobs = self._write_subtasks()
		return self._jobs

	def is_finished(self):
		return self.job.is_finished()

	def set_task_finished(self):
		self.job.set_task_finished()

	def set_run(self, max_parallel_job=5, job_type='local', **_):
		if job_type != 'local':
			log.error('Error, this build only supports job_type = local')
			sys.exit(1)
		self.run = Local(self.jobs, int(max_parallel_job), os.path.basename(self.job.path)[3:-3])
		return self.run


class Local(object):

	def __init__(self, jobs, max_parallel_job, name):
		self.jobs = jobs
		self.max_parallel_job = max(1, max_parallel_job)
		self.name = name
		self.lock = threading.Lock()
		self.unfinished_jobs = []
		self.is_finished()

	def is_finished(self):
		self.unfinished_jobs = [job for job in self.jobs if not job.is_finished()]
		return not self.unfinished_jobs

	def start(self):
		todo = list(self.unfinished_jobs)
		self.total = len(self.jobs)
		self.done = self.total - len(todo)
		log.info('Total jobs: %d' % len(todo))
		self._progress()
		with ThreadPoolExecutor(self.max_parallel_job) as pool:
			for _ in pool.map(self._run_job, todo):
				pass

	rerun = start

	def _progress(self):
		log.info('progress %s %d/%d' % (self.name, self.done, self.total))

	def _run_job(self, job):
		log.info('Start job: ' + job.path)
		cwd = os.path.dirname(job.path)
		start = time.time()
		ok = False
		with open(job.path) as IN:
			lines = [l for l in IN if l.strip()]
		with open(job.out, 'wb') as out, open(job.err, 'wb') as err:
			def note(msg):
				err.write((msg + '\n').encode('utf-8'))
				err.flush()
			try:
				ok = all(self._run_pipeline(p, cwd, out, err, note) for l in lines for p in parse_line(l))
			except (OSError, ValueError) as e:
				note('[ERROR] %s' % e)
			note('elapsed: %.1f sec' % (time.time() - start))
		if ok:
			job.set_task_finished()
			with self.lock:
				self.done += 1
				self._progress()
		else:
			log.warning('Job failed: ' + job.path)

	@staticmethod
	def _run_pipeline(argvs, cwd, out, err, note):
		note('+ ' + ' | '.join(' '.join(a) for a in argvs))
		if argvs[0][0] == 'ln':
			link(argvs[0][-2], argvs[0][-1], cwd)
			return True
		if argvs[0][0] == 'cat':
			concat(argvs[0][1:-2], argvs[0][-1], cwd)
			return True
		procs = []
		stdin = subprocess.DEVNULL
		try:
			for i, argv in enumerate(argvs):
				last = i == len(argvs) - 1
				p = subprocess.Popen(argv, cwd=cwd, stdin=stdin, stdout=out if last else subprocess.PIPE,
					stderr=err, creationflags=_NO_WINDOW)
				if procs:
					procs[-1].stdout.close()  # so that the producer notices when the consumer dies
				procs.append(p)
				stdin = p.stdout
		except OSError:
			for p in procs:
				p.kill()
			raise
		codes = [p.wait() for p in procs]
		for argv, code in zip(argvs, codes):
			if code:
				note('[ERROR] %s exited with status %d (0x%x)' % (os.path.basename(argv[0]), code, code & 0xffffffff))
		return not any(codes)
