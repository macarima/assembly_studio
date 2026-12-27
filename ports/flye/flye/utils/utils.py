#(c) 2013-2016 by Authors
#This file is a part of ABruijn program.
#Released under the BSD license (see LICENSE file)

from __future__ import absolute_import
import os
import signal
import subprocess
import time
import multiprocessing
import logging


logger = logging.getLogger()

#same as in src/common/utils.h
READS_DELIM = "|" if os.name == "nt" else ","


def which(program):
    """
    Mimics UNIX "which" command
    """
    def is_exe(fpath):
        return os.path.isfile(fpath) and os.access(fpath, os.X_OK)

    fpath, _ = os.path.split(program)
    if fpath:
        if is_exe(program):
            return program
    else:
        for path in os.environ["PATH"].split(os.pathsep):
            path = path.strip('"')
            exe_file = os.path.join(path, program)
            if is_exe(exe_file):
                return exe_file
            if os.name == "nt" and is_exe(exe_file + ".exe"):
                return exe_file + ".exe"

    return None


def run_pipeline(commands, stderr_file):
    """
    Runs commands connected with pipes, without a shell. As with "pipefail",
    the failure of any of them is an error
    """
    procs = []
    with open(stderr_file, "wb") as stderr:
        try:
            for i, cmd in enumerate(commands):
                last = i + 1 == len(commands)
                stdin = procs[-1].stdout if procs else subprocess.DEVNULL
                procs.append(subprocess.Popen(cmd, stdin=stdin, stderr=stderr,
                                              stdout=subprocess.DEVNULL if last else subprocess.PIPE))
                #only the child should hold the pipe, otherwise the previous
                #command will not notice if this one fails
                if len(procs) > 1:
                    procs[-2].stdout.close()
            for p in procs:
                p.wait()
        except BaseException:
            for p in procs:
                p.kill()
            raise
    #the last failed command is the cause: the ones before it fail with a broken pipe
    for p in reversed(procs):
        if p.returncode != 0:
            raise subprocess.CalledProcessError(p.returncode, p.args)


def remove_file(path):
    """
    os.remove(), but waits if another program (e.g. antivirus) briefly
    holds the file, which is an error on Windows
    """
    for attempt in range(20):
        try:
            os.remove(path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.25)


def process_in_parallel(function, arguments, num_proc):
    """
    Run given function in parallel using multithreading
    """
    #making sure the main process catches SIGINT
    threads = []
    orig_sigint = signal.signal(signal.SIGINT, signal.SIG_IGN)
    for _ in range(num_proc):
        threads.append(multiprocessing.Process(target=function, args=arguments))
    signal.signal(signal.SIGINT, orig_sigint)

    for t in threads:
        t.start()
    try:
        for t in threads:
            t.join()
            if t.exitcode == -9:
                logger.error("Looks like the system ran out of memory")
            if t.exitcode != 0:
                raise Exception("One of the processes exited with code: {0}"
                                .format(t.exitcode))
    except KeyboardInterrupt:
        for t in threads:
            t.terminate()
        raise


def get_median(lst):
    if not lst:
        raise ValueError("_get_median() arg is an empty sequence")
    sorted_list = sorted(lst)
    if len(lst) % 2 == 1:
        return sorted_list[len(lst) // 2]
    else:
        mid1 = sorted_list[(len(lst) // 2) - 1]
        mid2 = sorted_list[(len(lst) // 2)]
        return (mid1 + mid2) / 2
