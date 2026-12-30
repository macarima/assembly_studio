# coding: utf-8
"""
Toolset.py

Control all job calls to external tools.

Author(s): Matthew Berkeley, Mathieu Seppey, Mose Manni, Guennadi Klioutchnikov, Felipe Simao, Rob Waterhouse

Copyright (c) 2015-2026, Evgeny Zdobnov (ez@ezlab.org). All rights reserved.

License: Licensed under the MIT license. See LICENSE.md file.

"""
import copy
import gzip
import os
import shutil
import tempfile
import subprocess
import threading
from subprocess import TimeoutExpired
from multiprocessing import Process, Pool, Value, set_start_method
from multiprocessing.pool import ThreadPool
import time
from abc import ABCMeta, abstractmethod
from busco.BuscoLogger import BuscoLogger
from busco.BuscoLogger import LogDecorator as log
from busco.Exceptions import BatchFatalError, BuscoError
from busco import _portable
from busco._augustus_scripts import SCRIPTS, ScriptError

logger = BuscoLogger.get_logger(__name__)


class Job(object if _portable.THREADS else Process):
    """
    Build and executes one work item in an external process
    """

    def __init__(
        self,
        tool_name,
        cmd,
        job_outlogger,
        job_errlogger,
        timeout,
        cwd,
        stdin=None,
        **kwargs
    ):
        """
        :param name: a name of an executable / script ("a tool") to be run
        :type cmd: list
        :param thread_id: an int id for the thread
        :type thread_id: int
        """
        # initialize parent
        super().__init__()

        self.tool_name = tool_name
        self.cmd_line = [cmd]
        self.job_outlogger = job_outlogger
        self.job_errlogger = job_errlogger
        self.timeout = timeout
        self.cwd = cwd
        self.stdin = stdin
        self.kwargs = kwargs
        # Set for a job that runs alone: its output can be gigabytes and does not have to fit in memory.
        self.direct_output = False
        self.stdin_file = None  # path of a FASTA file, may be gzipped, to give to the program

    def add_parameter(self, parameter):
        """
        Append parameter to the command line
        :parameter: a parameter
        :type parameter: str
        """
        self.cmd_line.append(parameter)

    @log("cmd call: {}", logger, attr_name="cmd_line", apply="join", debug=True)
    def run(self):
        """
        Start external process and block the current thread's execution
        till the process' run is over
        """

        script = SCRIPTS.get(self.tool_name) if _portable.THREADS else None
        if script:
            try:
                text = script(self.cmd_line[1:])
            except (ScriptError, OSError) as e:
                raise BuscoError("{} failed: {}".format(self.tool_name, e))
            with open(self.job_outlogger, "wb") as f_out:
                f_out.write(text.encode("utf-8"))
            with cnt.get_lock():
                cnt.value += 1
            return

        stdin = {"input": self.stdin}
        if self.stdin_file:
            stdin = {"stdin": self.open_input()}

        with open(self.job_outlogger, "wb") as f_out:
            with open(self.job_errlogger, "wb") as f_err:
                try:
                    process = subprocess.run(
                        self.cmd_line,
                        stdout=f_out if self.direct_output else subprocess.PIPE,  # by default, both streams are stored and written to file after job completion
                        stderr=subprocess.PIPE,
                        **stdin,
                        cwd=self.cwd,
                        shell=False,
                        timeout=self.timeout,
                        check=True,
                        **_portable.RUN_KWARGS,
                    )
                    if not self.direct_output:
                        f_out.write(process.stdout)
                    f_err.write(process.stderr)

                except subprocess.CalledProcessError as e:
                    err_msg = e.stderr.decode(errors="replace")
                    if "Invalid block no" in err_msg:
                        logger.debug(
                            "The following job failed with the error code {}:\n{}\nThis is a minor augustus bug and not considered fatal".format(
                                e.returncode, " ".join(self.cmd_line)
                            )
                        )
                        logger.debug("Error message: {}".format(err_msg))
                    elif (
                        self.tool_name == "makeblastdb"
                        and " " in self.cwd
                        and "No alias or index file found" in err_msg
                        and self.log_has(e.stdout, b"; added ")
                    ):
                        # The database is complete. Only the check at the end, which uses the whole path, cannot
                        # find it because of the space.
                        logger.debug("makeblastdb: {}".format(err_msg.strip()))
                    else:
                        logger.error(
                            "The following job failed with the error code {}:\n{}".format(
                                e.returncode, " ".join(self.cmd_line)
                            )
                        )
                        logger.error("Error message: {}".format(err_msg))

                        raise BuscoError(
                            "Job failed with error code {}".format(e.returncode)
                        )

                except TimeoutExpired:
                    logger.warning(
                        "The following job was killed as it was taking too long (>1hr) to "
                        "complete.\n{}".format(" ".join(self.cmd_line))
                    )

        if self.stdin_file:
            stdin["stdin"].close()
        with cnt.get_lock():
            cnt.value += 1

    def log_has(self, stdout, text):
        if stdout is None:  # direct_output
            with open(self.job_outlogger, "rb") as f:
                stdout = f.read()
        return text in stdout

    def open_input(self):
        """The file for standard input. An unpacked copy of a gzipped one is deleted when it is closed."""
        if not self.stdin_file.endswith(".gz"):
            return open(self.stdin_file, "rb")
        f = tempfile.TemporaryFile(dir=self.cwd)
        with gzip.open(self.stdin_file, "rb") as g:
            shutil.copyfileobj(g, f, 1 << 20)
        f.flush()
        f.seek(0)
        return f


class _ThreadCounter:
    """The part of multiprocessing.Value that is used here, for threads."""

    def __init__(self):
        self.value = 0
        self._lock = threading.Lock()

    def get_lock(self):
        return self._lock


class Tool(metaclass=ABCMeta):
    """
    Collection of utility methods used by all tools
    """

    set_start_method("spawn", force=True)

    def __init__(self):
        """
        Initialize job list for a tool
        """
        if self.name == "augustus":
            self.kwargs = {"augustus_out": True}
            self.timeout = 3600  # Possibly no longer necessary from 5.2.0 with the new logging system in place,
            # but no harm to leave it here
        else:
            self.kwargs = {}
            self.timeout = None
        self.jobs_to_run = []
        self.jobs_running = []
        self.nb_done = 0
        self.total = 0
        self.cpus = None
        self.chunksize = None
        self.cwd = os.getcwd()

    @abstractmethod
    def configure_job(self, *args):
        pass

    @abstractmethod
    def generate_job_args(self):
        pass

    @property
    @abstractmethod
    def name(self):
        raise NotImplementedError

    @abstractmethod
    def write_checkpoint_file(self):
        pass

    def create_job(self):
        """
        Create one work item
        """
        job = Job(
            self.name,
            self.cmd[:],
            self.logfile_path_out,
            self.logfile_path_err,
            self.timeout,
            self.cwd,
            **self.kwargs,
        )
        self.jobs_to_run.append(job)
        return job

    def remove_job(self, job):
        """
        Remove one work item
        :param job: the Job to remove
        :type job: Job
        """
        self.jobs_to_run.remove(job)

    def log_jobs_to_run(self):
        logger.info(
            "Running {} job(s) on {}, starting at {}".format(
                self.total, self.name, time.strftime("%m/%d/%Y %H:%M:%S")
            )
        )
        return

    @log("No jobs to run on {}", logger, attr_name="name", iswarn=True)
    def log_no_jobs(self):
        return

    def run_jobs(self):
        if self.total > 0:
            self.log_jobs_to_run()
        else:
            self.log_no_jobs()
            return

        if self.cpus is None:
            raise BatchFatalError("Number of CPUs not specified.")
        elif self.cpus == 0:
            raise BatchFatalError("Number of CPUs must be greater than 0.")

        if _portable.THREADS:
            # Every job only waits for an external program, so threads do the same work as processes. New
            # processes are slow to start on Windows and macOS, and on Windows a Pool of them is limited to 61.
            job_pool = ThreadPool(
                min(self.cpus, self.total),
                initializer=Tool.init_globals,
                initargs=(_ThreadCounter(),),
            )
        else:
            job_pool = Pool(
                self.cpus,
                initializer=Tool.init_globals,
                initargs=(Value("i", 0),),
            )
        with job_pool:
            job_pool.map(
                self.run_job, self.generate_job_args(), chunksize=self.chunksize
            )
        self.write_checkpoint_file()

    def run_job(self, args):
        args = (
            (args,) if isinstance(args, str) else tuple(args or (args,))
        )  # Ensure args are tuples that can be unpacked. If no args, args=None, which is falsy,
        # and this evaluates to (None,)
        if _portable.THREADS:
            # A process pool works on a copy of the tool. Do the same here, so that threads stay independent.
            self = copy.copy(self)
            self.jobs_to_run = []
        job = self.configure_job(*args)
        job.direct_output = self.total == 1
        job.run()
        self.nb_done = cnt.value
        if (
            self.nb_done == self.total
            or int(self.nb_done % float(self.total / 10)) == 0
        ):
            self._track_progress()

    @log(
        "[{0}]\t{1} of {2} task(s) completed",
        logger,
        attr_name=["name", "nb_done", "total"],
        on_func_exit=True,
    )
    def _track_progress(self):
        return

    @classmethod
    def init_globals(cls, counter):
        """Counter code adapted from the answer here: https://stackoverflow.com/a/53621343/4844311"""
        global cnt
        cnt = counter
