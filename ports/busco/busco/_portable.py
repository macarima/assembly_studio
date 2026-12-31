# coding: utf-8
"""
_portable.py

Helpers that let BUSCO run on Windows without WSL. Not part of upstream BUSCO.
On other systems every function here behaves like the call that it replaces.
"""
import builtins
import logging
import os
import shutil
import subprocess
import sys

WINDOWS = os.name == "nt"
# Run jobs from threads instead of processes. On macOS every new process would load all of BUSCO again.
THREADS = WINDOWS or sys.platform == "darwin" or bool(os.environ.get("BUSCO_THREADS"))

# Keyword arguments for subprocess calls: no console window may open for each of the thousands of jobs.
RUN_KWARGS = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


def check_output(*args, **kwargs):
    return subprocess.check_output(*args, **{**RUN_KWARGS, **kwargs})


def link(src, dest):
    """
    Make dest show the content of src. A relative src is relative to the folder of dest, as for os.symlink.
    Symbolic links need special rights on Windows, so files are hard linked (or copied) and folders are copied.
    """
    if not WINDOWS:
        os.symlink(src, dest)
        return
    src = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(dest)), src))
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    if os.path.isdir(src):
        shutil.copytree(src, dest, copy_function=_link_file)
    else:
        _link_file(src, dest)


def _link_file(src, dest):
    try:
        os.link(src, dest)
    except OSError:  # another drive, or a file system without hard links
        shutil.copy2(src, dest)
    return dest


def has_separator(path):
    """True for a path, False for a bare name."""
    return "/" in path or (WINDOWS and "\\" in path)


def strip_separators(path):
    """Remove trailing separators but keep a drive root such as C:\\ intact."""
    if not WINDOWS:
        return path.rstrip("/")
    stripped = path.rstrip("/\\")
    return path if stripped.endswith(":") else stripped


def seq_file(name):
    """
    Name of the temporary file for one sequence. On Windows a sequence name can hold characters that file names
    cannot, and there and on macOS names that differ only in upper and lower case would be one file.
    """
    if not THREADS:
        return "{}.temp".format(name[:100])
    import re
    import zlib

    return "{}-{:08x}.temp".format(re.sub(r"[^A-Za-z0-9._-]", "_", name)[:60], zlib.crc32(name.encode("utf-8")))


def blast_path(path, folder):
    """
    Path for the BLAST programs, relative to the folder that they run in: they take a space in a path for the
    start of another file, and older Windows versions do not give them names in every language.
    """
    return os.path.relpath(path, folder).replace("\\", "/") if THREADS else path


def augustus_config(main_out, species):
    """
    Augustus writes the parameters that it learns into its own configuration folder. Each run gets a folder of its
    own, so that the program folder is never written to: the general part and the species that are needed.
    """
    source = os.environ.get("BUSCO_AUGUSTUS")
    if not source:
        return
    folder = os.path.join(main_out, "augustus_config")
    if not os.path.isdir(folder):
        shutil.copytree(os.path.join(source, "config"), folder + ".part", dirs_exist_ok=True, copy_function=shutil.copyfile)
        os.makedirs(os.path.join(folder + ".part", "species"), exist_ok=True)
        os.rename(folder + ".part", folder)
    import zipfile

    with zipfile.ZipFile(os.path.join(source, "species.zip")) as z:
        for name in ("generic", species):
            if not os.path.isdir(os.path.join(folder, "species", name)):
                z.extractall(
                    os.path.join(folder, "species"), [n for n in z.namelist() if n.startswith(name + "/")]
                )
    os.environ["AUGUSTUS_CONFIG_PATH"] = folder


def url_join(*parts):
    return "/".join([p.rstrip("/") for p in parts[:-1]] + [parts[-1]])


def tool_path(path):
    """Path form for programs that build shell scripts or split paths at '/'."""
    return str(path).replace("\\", "/") if WINDOWS else path


def short_tmp(path):
    """MetaEuk adds up to 150 characters to its temporary folder, and Windows allows 259 in all."""
    if not WINDOWS or len(path) < 100:
        return path
    import hashlib
    import tempfile

    return os.path.join(
        tempfile.gettempdir(), "busco_" + hashlib.md5(path.encode("utf-8")).hexdigest()[:12]
    )


def close_log_files():
    """Close the log file in every logger: Windows cannot move or delete a file that is open."""
    if not WINDOWS:
        return
    for log in list(logging.Logger.manager.loggerDict.values()):
        for handler in list(getattr(log, "handlers", [])):
            if isinstance(handler, logging.FileHandler):
                handler.close()
                log.removeHandler(handler)


def remove_log(filename):
    close_log_files()
    os.remove(filename)


if WINDOWS:
    _open = builtins.open

    def _open_lf(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, *args, **kwargs):
        """Write text files with the same line ends as on Linux, so that results are identical."""
        if newline is None and "b" not in mode and any(c in mode for c in "wax+"):
            newline = "\n"
        return _open(file, mode, buffering, encoding, errors, newline, *args, **kwargs)

    builtins.open = _open_lf
