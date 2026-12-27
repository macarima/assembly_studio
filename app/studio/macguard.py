"""Runs an engine on macOS: python macguard.py PROGRAM ARGS...

Kills the whole engine (its process group) when the window disappears, which Windows does with a job object.
Also lowers the priority, so that the Mac stays usable, and allows more open files than the default of 256.
"""
import os
import resource
import signal
import subprocess
import sys
import threading
import time


def main():
    parent = os.getppid()
    os.nice(5)
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    want = 10240 if hard == resource.RLIM_INFINITY else min(10240, hard)
    if soft != resource.RLIM_INFINITY and soft < want:
        resource.setrlimit(resource.RLIMIT_NOFILE, (want, hard))

    def watch():
        while os.getppid() == parent:
            time.sleep(1)
        os.killpg(0, signal.SIGKILL)
    if os.getpgrp() == os.getpid():  # never kill a group that somebody else started
        threading.Thread(target=watch, daemon=True).start()
    code = subprocess.call(sys.argv[1:])
    if code < 0:
        print(f'ERROR: stopped by signal {-code} ({signal.strsignal(-code)})', flush=True)
        code = 128 - code
    return code


if __name__ == '__main__':
    sys.exit(main())
