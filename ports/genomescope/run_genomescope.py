"""Counts the k-mers of the reads with KMC and estimates genome size, heterozygosity and repeats as GenomeScope does.

  python run_genomescope.py run.json

run.json: reads (list) or histogram (file), k, ploidy, threads, memory (GB), and optionally kcov (expected k-mer coverage
of one copy), max_kcov, lang (ko|en, for the report). The output goes to genomescope_out/ next to run.json.
"""
import os
import re
import shutil
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')  # small matrices; many threads only slow it down

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from steps import fail, main, program, progress, run, say  # noqa: E402

TOP = 10000  # highest coverage counted, as GenomeScope recommends


def kind(path):
    """-> '-fq' or '-fm' (sequences on several lines) for KMC"""
    import gzip
    with open(path, 'rb') as f:
        gz = f.read(2) == b'\x1f\x8b'
    with (gzip.open if gz else open)(path, 'rb') as f:
        first = f.read(1)
    if first not in b'@>' or not first:
        fail(f'not a FASTA or FASTQ file: {path}')
    return '-fq' if first == b'@' else '-fm'


def count(c):
    kinds = {kind(r) for r in c['reads']}
    if len(kinds) > 1:
        fail('FASTA and FASTQ files cannot be counted together')
    with open('reads.txt', 'w', encoding='utf-8', newline='\n') as f:
        f.writelines(r + '\n' for r in c['reads'])
    shutil.rmtree('tmp', ignore_errors=True)
    os.makedirs('tmp')
    stage = 0

    def watch(line):
        nonlocal stage
        m = re.match(r'Stage (\d): (\d+)%', line)
        if m:
            done = (int(m[1]) - 1) * 100 + int(m[2])
            if done >= stage + 2:
                stage = done
                progress('count', min(done, 199), 200)
        elif line.startswith(('Error', 'Warning', 'Info')) or 'ot enough' in line:
            say(line)
    progress('count', 0, 200)
    run([program(__file__, 'kmc'), f'-k{c["k"]}', f'-t{c["threads"]}', f'-m{max(2, c["memory"])}', '-ci1', f'-cs{TOP}', kinds.pop(),
         '@reads.txt', 'kmers', 'tmp'], 'kmc.log', watch)
    run([program(__file__, 'kmc_histogram'), 'kmers', 'kmers.hist.part', str(TOP)], 'histogram.log')
    os.replace('kmers.hist.part', 'kmers.hist')
    for f in ('kmers.kmc_pre', 'kmers.kmc_suf'):
        os.unlink(f)
    shutil.rmtree('tmp', ignore_errors=True)
    progress('count', 1, 1)


def read_histogram(path):
    import numpy as np
    x, y = [], []
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            p = line.split()
            if p:
                try:
                    x.append(float(p[0])), y.append(float(p[1]))
                except (ValueError, IndexError):
                    fail(f'not a k-mer histogram (two numbers on each line): {path}')
    if x != sorted(x):
        fail(f'the coverages of the histogram are not in order: {path}')
    return np.array(x), np.array(y)


def steps(c):
    source = c.get('histogram') or 'kmers.hist'
    if c.get('histogram'):
        progress('count', 1, 1)
    elif os.path.exists(source):
        say('skip finished step: count')
        progress('count', 1, 1)
    else:
        count(c)
    from genomescope import fit, report
    x, y = read_histogram(source)
    progress('fit', 0, 1)
    try:
        r = fit.analyse(x, y, c['k'], c['ploidy'], c.get('kcov') or 0, c.get('max_kcov') or 0, lambda i, n: progress('fit', min(i, n - 1), n))
    except ValueError as e:
        fail(f'{e}: there is too little data in the histogram')
    if r is None:
        fail('no model fits this histogram. The coverage may be too low (at least 25x per copy is advised), or try another ploidy or '
             'expected coverage')
    name = os.path.basename(source) if c.get('histogram') else ', '.join(os.path.basename(f) for f in c['reads'])
    report.write(r, name, os.getcwd(), c.get('lang', 'en'))
    progress('fit', 1, 1)
    say('result: ' + os.path.abspath('genomescope.html'))


if __name__ == '__main__':
    sys.exit(main(steps, 'genomescope_out'))
