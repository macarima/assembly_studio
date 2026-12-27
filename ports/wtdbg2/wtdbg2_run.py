"""Runs the wtdbg2 pipeline: assembly, consensus and one round of polishing, as wtdbg2.pl does on Linux.

  python wtdbg2_run.py run.json

run.json: reads (list), preset (rs|sq|ont|ccs), genome_size, threads, and optionally polish, map_preset,
sort_mem_gb, wtdbg2_args, consensus_args (lists), deltmp. The output goes to wtdbg2_out/ next to run.json.
Finished steps are skipped when it is started again. Prints "progress STAGE DONE/TOTAL" for the window.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.name == 'nt'
MAP = {'rs': 'map-pb', 'sq': 'map-pb', 'ont': 'map-ont', 'ccs': 'asm20'}  # as in wtdbg2.pl
OUT = 'wtdbg2_out'


class Failed(Exception):
    pass


def say(text):
    print(time.strftime('[%Y-%m-%d %H:%M:%S] ') + text, flush=True)


def progress(stage, done, total):
    say(f'progress {stage} {done}/{total}')


def exe(name):
    return os.path.join(HERE, 'bin', name + ('.exe' if WIN else ''))


def reads_args(reads, option, path):
    """file names as arguments; through a file on Windows, where a command line is limited to 32767 characters"""
    args = [a for r in reads for a in ((option, r) if option else (r,))]
    if not WIN:
        return args
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(a + '\n' for a in args)
    return ['@@' + path]


def run(cmds, watch=None, stdout=None):
    """run a pipeline, [(argv, log file), ...]; watch(line) sees what the last program writes to stderr"""
    procs, readers = [], []
    env = dict(os.environ, TMP=os.path.abspath('tmp'), TEMP=os.path.abspath('tmp'), TMPDIR=os.path.abspath('tmp'))
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if WIN else {}

    def pump(proc, log, last):
        with open(log, 'wb') as f:
            buf = b''
            while chunk := proc.stderr.read1(65536):
                f.write(chunk)
                f.flush()
                *lines, buf = re.split(rb'[\r\n]', buf + chunk)
                for line in lines:
                    text = line.decode('utf-8', 'replace').rstrip()
                    if last and watch and text:
                        watch(text)
                    if 'ERROR' in text:
                        say(text)
    try:
        for i, (argv, log) in enumerate(cmds):
            last = i == len(cmds) - 1
            say('$ ' + subprocess.list2cmdline(argv))
            p = subprocess.Popen(argv, stdin=procs[-1].stdout if procs else subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL if last else subprocess.PIPE, stderr=subprocess.PIPE, env=env, **flags)
            if procs:
                procs[-1].stdout.close()  # so that it notices when this program ends early
            procs.append(p)
            t = threading.Thread(target=pump, args=(p, log, last))
            t.start()
            readers.append(t)
        codes = [p.wait() for p in procs]
    except BaseException:
        for p in procs:
            p.kill()
        raise
    for t in readers:
        t.join()
    bad = [(argv, log, c) for (argv, log), c in zip(cmds, codes) if c]
    for argv, log, c in bad:
        say(f'ERROR: {os.path.basename(argv[0])} ended with code {c & 0xFFFFFFFF:#x}')
        say(f'error log: {os.path.abspath(log)}')
    if bad:
        raise Failed


class Throttle:
    def __init__(self, stage):
        self.stage, self.t, self.last = stage, 0, None

    def __call__(self, done, total):
        done = min(done, total - 1)  # the step reports its end itself
        if done != self.last and time.time() - self.t > 1:
            self.t, self.last = time.time(), done
            progress(self.stage, done, total)


def count_seqs(path):
    with open(path, 'rb') as f:
        return sum(line.startswith(b'>') for line in f)


def assembly_threads(c):
    """wtdbg2 skips reads contained in reads aligned before, so what it finds depends on how many are in progress at once.
    With a few hundred reads and 32 threads it loses contig ends, on Linux too: use fewer threads for small data."""
    m = re.match(r'([\d.]+)([kmg]?)', c['genome_size'].lower())
    size = float(m[1]) * {'': 1, 'k': 1e3, 'm': 1e6, 'g': 1e9}[m[2]]
    args = c.get('wtdbg2_args', [])
    depth = float(args[args.index('-X') + 1]) if '-X' in args[:-1] else 50
    n = min(c['threads'], max(4, int(size * depth / 3e6)))
    if n < c['threads']:
        say(f'small data: {n} threads for the assembly step')
    return n


def assemble(c):
    state = {'stage': 'index', 'reads': 0}
    tick = Throttle('align')

    def watch(line):
        if m := re.match(r'\[.*\] Done, (\d+) reads', line):
            state['reads'] = int(m[1])
        elif m := re.match(r'(\d+)\|\d+$', line):
            if state['stage'] == 'index':
                state['stage'] = 'align'
                progress('index', 1, 1)
            if state['reads']:
                tick(int(m[1]), state['reads'])
            return
        elif 'reads|total hits' in line:
            if state['stage'] == 'index':
                progress('index', 1, 1)
            state['stage'] = 'graph'
            progress('align', 1, 1)
            progress('graph', 0, 1)
        if line.startswith('[') or line.startswith('KEY PARAMETERS'):
            print(line, flush=True)
    progress('index', 0, 1)
    run([([exe('wtdbg2'), '-x', c['preset'], '-g', c['genome_size'], '-t', str(assembly_threads(c)), *c.get('wtdbg2_args', []),
           '-fo', 'asm', *reads_args(c['reads'], '-i', 'reads.args')], 'wtdbg2.log')], watch)
    progress('graph', 1, 1)


def consensus_watch(stage, total):
    tick = Throttle(stage)

    def watch(line):
        if m := re.match(r'(\d+) contigs (\d+) edges (\d+) bases', line):
            tick(int(m[1]) - 1, max(1, total))
    return watch


def consensus(c):
    total = 1
    with open('wtdbg2.log', encoding='utf-8', errors='replace') as f:
        for m in re.finditer(r'Estimated: TOT \d+, CNT (\d+)', f.read()):
            total = int(m[1])
    progress('cns', 0, total)
    run([([exe('wtpoa-cns'), '-t', str(c['threads']), *c.get('consensus_args', []), '-i', 'asm.ctg.lay.gz',
           '-fo', 'asm.raw.fa.part'], 'consensus.log')], consensus_watch('cns', total))
    if count_seqs('asm.raw.fa.part') == 0:
        say('ERROR: no contigs. Check the genome size, the read type and the minimum read length (at least 20x coverage is needed).')
        say(f'error log: {os.path.abspath("wtdbg2.log")}')
        raise Failed
    os.replace('asm.raw.fa.part', 'asm.raw.fa')
    progress('cns', 1, 1)


def align(c):
    progress('map', 0, 1)
    t, st = c['threads'], min(4, c['threads'])
    mem = max(64, int(c.get('sort_mem_gb', 4) * 1024 / st))
    for f in os.listdir('tmp'):
        os.unlink(os.path.join('tmp', f))
    run([([exe('minimap2'), '-ax', c.get('map_preset') or MAP[c['preset']], '-t', str(t), '-r2k', 'asm.raw.fa',
           *reads_args(c['reads'], '', 'map.args')], 'minimap2.log'),
         ([exe('samtools'), 'sort', '-m', f'{mem}m', '-@', str(st), '-T', 'tmp/sort', '-o', 'asm.bam.part', '-O', 'bam', '-'],
          'sort.log')])
    os.replace('asm.bam.part', 'asm.bam')
    progress('map', 1, 1)


def polish(c):
    total = count_seqs('asm.raw.fa')
    progress('polish', 0, total)
    run([([exe('samtools'), 'view', '-F0x900', '-@', '2', 'asm.bam'], 'view.log'),
         ([exe('wtpoa-cns'), '-t', str(c['threads']), *c.get('consensus_args', []), '-d', 'asm.raw.fa', '-i', '-',
           '-fo', 'asm.cns.fa.part'], 'polish.log')], consensus_watch('polish', total))
    if count_seqs('asm.cns.fa.part') == 0:
        say('ERROR: polishing gave no sequence')
        raise Failed
    os.replace('asm.cns.fa.part', 'asm.cns.fa')
    progress('polish', 1, 1)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = os.path.abspath(sys.argv[1])
    with open(path, encoding='utf-8') as f:
        c = json.load(f)
    base = os.path.dirname(path)
    c['reads'] = [os.path.normpath(os.path.join(base, r)) for r in c['reads']]
    out = os.path.join(base, OUT)
    if c.pop('restart', False) and os.path.isdir(out):
        n = 1
        while os.path.exists(f'{out}.old{n}'):
            n += 1
        os.rename(out, f'{out}.old{n}')
        with open(path, 'w', encoding='utf-8') as f:  # only once: the next start resumes
            json.dump(c, f, ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(out, 'tmp'), exist_ok=True)
    os.chdir(out)
    steps = [('assemble', assemble, ('index', 'align', 'graph')), ('consensus', consensus, ('cns',))]
    if c.get('polish', True):
        steps += [('map', align, ('map',)), ('polish', polish, ('polish',))]
    try:
        for name, func, stages in steps:
            mark = name + '.done'
            if os.path.exists(mark):
                say('skip finished step: ' + name)
                for s in stages:
                    progress(s, 1, 1)
                continue
            func(c)
            open(mark, 'w').close()
    except Failed:
        return 1
    if c.get('deltmp', True):
        keep = ('.fa', '.log', '.done', '.lay.gz')
        for f in os.listdir('.'):
            if f.startswith('asm.') and not f.endswith(keep):
                os.unlink(f)
        shutil.rmtree('tmp', ignore_errors=True)
    say('result: ' + os.path.abspath('asm.cns.fa' if c.get('polish', True) else 'asm.raw.fa'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
