"""What the scripts that run fastp, FastQC, GenomeScope, Racon and purge_dups have in common.

Each is started as `python run_X.py run.json` in the output folder and prints lines the window reads:
"progress STAGE DONE/TOTAL", "error log: PATH", "ERROR: ..." and "result: PATH".
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

WIN = os.name == 'nt'


class Failed(Exception):
    """the reason has been printed"""


def say(text):
    print(time.strftime('[%Y-%m-%d %H:%M:%S] ') + text, flush=True)


def progress(stage, done, total):
    say(f'progress {stage} {done}/{total}')


def fail(text, log=''):
    say('ERROR: ' + text)
    if log:
        say('error log: ' + os.path.abspath(log))
    raise Failed


class Throttle:
    """progress of a running step, not more than once a second"""

    def __init__(self, stage):
        self.stage, self.t, self.last = stage, 0, None

    def __call__(self, done, total):
        done = min(done, total - 1)  # the step reports its end itself
        if done != self.last and time.time() - self.t > 1:
            self.t, self.last = time.time(), done
            progress(self.stage, done, total)


def program(script, name):
    """path of a program in the bin folder next to `script`"""
    return os.path.join(os.path.dirname(os.path.abspath(script)), 'bin', name + ('.exe' if WIN else ''))


def run(argv, log, watch=None, stdout=None, env=None, cwd=None):
    """run a program: its messages go to the file `log` and line by line to watch(), its output to the file `stdout`
    or, without one, to the messages"""
    say('$ ' + subprocess.list2cmdline(argv))
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}
    out = open(stdout, 'wb') if stdout else subprocess.PIPE
    lock = threading.Lock()

    def pump(pipe):
        buf = b''
        while chunk := pipe.read1(65536):
            *lines, buf = re.split(rb'[\r\n]', buf + chunk)
            with lock:
                f.write(b''.join(x + b'\n' for x in lines if x))
                f.flush()
                for line in lines:
                    if watch and line:
                        watch(line.decode('utf-8', 'replace').rstrip())
        f.write(buf)
        if watch and buf:
            watch(buf.decode('utf-8', 'replace'))

    with open(log, 'wb') as f:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.PIPE, cwd=cwd,
                             env={k: v for k, v in {**os.environ, **(env or {})}.items() if v is not None}, **flags)
        readers = [threading.Thread(target=pump, args=(x,)) for x in (p.stdout, p.stderr) if x]
        try:
            for t in readers:
                t.start()
            code = p.wait()
        except BaseException:
            p.kill()
            raise
        finally:
            if stdout:
                out.close()
        for t in readers:
            t.join()
    if code:
        with open(log, encoding='utf-8', errors='replace') as f:
            for line in f.read().splitlines()[-15:]:
                say('  ' + line)
        fail(f'{os.path.basename(argv[0])} ended with code {code & 0xFFFFFFFF:#x}', log)


def main(steps, folder):
    """steps(config): the work, with the current directory in `folder` next to the setting file.
    "restart" in the settings keeps an older folder under another name; otherwise the work goes on there"""
    if len(sys.argv) != 2:
        sys.exit(f'usage: python {os.path.basename(sys.argv[0])} run.json')
    path = os.path.abspath(sys.argv[1])
    with open(path, encoding='utf-8') as f:
        c = json.load(f)
    base = os.path.dirname(path)
    out = os.path.join(base, folder)
    if c.pop('restart', False):
        if os.path.isdir(out):
            n = 1
            while os.path.exists(f'{out}.old{n}'):
                n += 1
            os.rename(out, f'{out}.old{n}')
        with open(path, 'w', encoding='utf-8') as f:  # only once: the next start resumes
            json.dump(c, f, ensure_ascii=False, indent=1)
    os.makedirs(out, exist_ok=True)
    c['base'] = base
    os.chdir(out)
    try:
        steps(c)
    except Failed:
        return 1
    return 0
