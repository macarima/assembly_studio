"""Runs one engine process tree, off the UI thread."""
import os
import re
import signal
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Signal

ANSI = re.compile(r'\x1b\[[0-9;]*m')


def page_file_limit(entries):
    """bytes that the page files of Windows can reach, from the registry value PagingFiles; None: Windows sets the size"""
    total = 0
    for e in entries:
        m = re.fullmatch(r'(.+?)\s+(\d+)\s+(\d+)', e.strip())
        if e.strip() and (not m or e.startswith('?') or m[3] == '0'):
            return None
        total += int(m[3]) << 20 if m else 0
    return total


if os.name == 'nt':
    import ctypes
    from ctypes import wintypes as w

    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateJobObjectW.restype = w.HANDLE
    k32.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
    k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k32.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
    k32.CloseHandle.argtypes = [w.HANDLE]
    k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    k32.SetThreadExecutionState.argtypes = [w.DWORD]

    class _Basic(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                    ('LimitFlags', w.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                    ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', w.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', w.DWORD), ('SchedulingClass', w.DWORD)]

    class _Extended(ctypes.Structure):
        _fields_ = [('Basic', _Basic), ('Io', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
                    ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                    ('PeakJobMemoryUsed', ctypes.c_size_t)]

    def _create_job():
        """all engine processes die with this job, also when the window crashes"""
        job = k32.CreateJobObjectW(None, None)
        info = _Extended()
        info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        return job

    class _Memory(ctypes.Structure):
        _fields_ = [('dwLength', w.DWORD), ('dwMemoryLoad', w.DWORD)] + [(n, ctypes.c_uint64) for n in (
            'TotalPhys', 'AvailPhys', 'TotalPageFile', 'AvailPageFile', 'TotalVirtual', 'AvailVirtual', 'AvailExtended')]

    k32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(_Memory)]

    def _page_files():
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management') as key:
            return winreg.QueryValueEx(key, 'PagingFiles')[0]

    def commit_left():
        """bytes that programs can still get before Windows refuses; None if the page file grows by itself"""
        m = _Memory(dwLength=ctypes.sizeof(_Memory))
        try:
            largest = page_file_limit(_page_files())
        except OSError:
            return None
        if largest is None or not k32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return max(m.TotalPageFile, m.TotalPhys + largest) - (m.TotalPageFile - m.AvailPageFile)

    def keep_awake(on):
        k32.SetThreadExecutionState(0x80000000 | (0x1 if on else 0))  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
elif sys.platform == 'darwin':
    _awake = None

    def keep_awake(on):
        """no idle sleep during a run; caffeinate ends together with this program"""
        global _awake
        if on and not _awake:
            try:
                _awake = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
            except OSError:
                pass
        elif not on and _awake:
            _awake.terminate()
            _awake.wait()
            _awake = None
else:
    def keep_awake(on):
        pass

if os.name != 'nt':
    def commit_left():
        return None

if sys.platform == 'darwin':
    import ctypes
    _proc = ctypes.CDLL('/usr/lib/libproc.dylib')

    def _footprint(pid):
        """memory as Activity Monitor counts it, with what macOS has compressed or swapped out"""
        buf = (ctypes.c_uint64 * 64)()
        return buf[9] if _proc.proc_pid_rusage(pid, 0, buf) == 0 else 0  # rusage_info_v0.ri_phys_footprint


class Runner(QObject):
    line = Signal(str)
    finished = Signal(int)

    def __init__(self):
        super().__init__()
        self.proc = None
        self.job = None
        self.stopped = False

    def running(self):
        return self.proc is not None

    def start(self, argv, cwd):
        self.stopped = False
        env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
        kw = {}
        if sys.platform == 'darwin':
            argv = [argv[0], '-u', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'macguard.py'), *argv]
        if os.name == 'nt':
            # below normal, so that the PC stays usable during a run; the engines inherit it
            kw['creationflags'] = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
        else:
            kw['start_new_session'] = True
        self.proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', **kw)
        if os.name == 'nt':
            self.job = _create_job()
            k32.AssignProcessToJobObject(self.job, int(self.proc._handle))
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        for l in proc.stdout:
            self.line.emit(ANSI.sub('', l.rstrip('\r\n')).rstrip())
        self.finished.emit(proc.wait())

    def memory(self):
        """bytes that the engine and its children use now; 0 where it is not measured"""
        if sys.platform == 'darwin':
            return self._sum(lambda p: _footprint(p.pid))
        if os.name == 'nt':
            return self._sum(lambda p: p.memory_info().rss)
        return 0

    def committed(self):
        """like memory(), with what Windows has moved to the disk"""
        if os.name == 'nt':
            return self._sum(lambda p: p.memory_info().pagefile)  # commit charge
        return self.memory()

    def _sum(self, size):
        if not self.proc:
            return 0
        import psutil
        total = 0
        try:
            p = psutil.Process(self.proc.pid)
            tree = [p, *p.children(recursive=True)]
        except psutil.Error:
            return 0
        for q in tree:
            try:
                total += size(q)
            except psutil.Error:  # it has just ended
                pass
        return total

    def cleanup(self):
        """call from the finished handler"""
        self.proc = None
        if self.job:
            k32.CloseHandle(self.job)
            self.job = None

    def stop(self):
        if not self.proc:
            return
        self.stopped = True
        if os.name == 'nt':
            k32.TerminateJobObject(self.job, 1)
        else:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
