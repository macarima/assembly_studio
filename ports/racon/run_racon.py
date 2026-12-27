"""Polishes an assembly with long reads: minimap2 and Racon, as many times as asked.

  python run_racon.py run.json

run.json: genome (FASTA), reads (list), read_type (ont|clr|hifi), rounds, threads, and optionally args and map_args (lists,
further options of racon and minimap2), deltmp. The output goes to racon_out/ next to run.json: racon.fasta.
Finished rounds are skipped when it is started again.
"""
import gzip
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from steps import Throttle, fail, main, program, progress, run, say  # noqa: E402

PRESET = {'ont': 'map-ont', 'clr': 'map-pb', 'hifi': 'map-hifi'}
KNOWN = re.compile(r'\.(fasta|fna|fa|fastq|fq)(\.gz)?$')


def look(path):
    """-> (first character of the sequences, gzipped?)"""
    with open(path, 'rb') as f:
        gz = f.read(2) == b'\x1f\x8b'
    with (gzip.open if gz else open)(path, 'rb') as f:
        first = f.read(1)
    if first not in (b'>', b'@'):
        fail(f'not a FASTA or FASTQ file: {path}')
    return first, gz


def one_file(files, name):
    """racon reads one file and goes by its name -> (path, was it made here?)"""
    kinds = [look(f) for f in files]
    if len({k for k, _ in kinds}) > 1:
        fail('FASTA and FASTQ reads cannot be used together')
    gz = all(g for _, g in kinds)
    ext = '.fasta' if kinds[0][0] == b'>' else '.fastq'
    m = KNOWN.search(files[0])
    if len(files) == 1 and m and bool(m[2]) == gz and (m[1] in ('fastq', 'fq')) == (ext == '.fastq'):
        return files[0], False
    out = name + ext + ('.gz' if gz else '')
    if not os.path.exists(out):
        with open(out + '.part', 'wb') as w:
            for f, (_, g) in zip(files, kinds):
                with (gzip.open if g and not gz else open)(f, 'rb') as r:
                    shutil.copyfileobj(r, w, 1 << 20)
        os.replace(out + '.part', out)
    return out, True


def names(path):
    with (gzip.open if look(path)[1] else open)(path, 'rb') as f:
        return sum(line.startswith(b'>') for line in f)


def steps(c):
    n = c['rounds']
    progress('round', 0, n)
    genome, own_genome = one_file([c['genome']], 'genome')
    reads, own_reads = one_file(c['reads'], 'reads')
    before = names(genome)
    drafts = [genome] + [f'round{i}.fasta' for i in range(1, n + 1)]
    for i in range(1, n + 1):
        if os.path.exists(f'round{i}.done'):
            say(f'skip finished round: {i}')
            progress('round', i, n)
            continue
        tick = Throttle('polish')
        align = Throttle('align')

        def watch(line):
            if m := re.search(r'(aligning overlaps|generating consensus) \[(=*)>? *\]', line):
                stage = align if m[1].startswith('align') else tick
                stage(len(m[2]), 20)
            elif 'error' in line.lower():
                say(line)
        for s in ('map', 'align', 'polish'):
            progress(s, 0, 1)
        run([program(__file__, 'minimap2'), '-x', PRESET[c['read_type']], '-t', str(c['threads']), *c.get('map_args', []), drafts[i - 1], reads],
            f'minimap2.{i}.log', lambda line: say(line) if 'ERROR' in line else None, f'round{i}.paf')
        progress('map', 1, 1)
        if not os.path.getsize(f'round{i}.paf'):
            fail('no read aligns to the assembly. Are these the reads of this genome?', f'minimap2.{i}.log')
        run([program(__file__, 'racon'), '-t', str(c['threads']), *c.get('args', []), reads, f'round{i}.paf', drafts[i - 1]],
            f'racon.{i}.log', watch, f'round{i}.fasta.part')
        progress('align', 1, 1)
        progress('polish', 1, 1)
        if not os.path.getsize(f'round{i}.fasta.part'):
            fail('polishing gave no sequence', f'racon.{i}.log')
        os.replace(f'round{i}.fasta.part', drafts[i])
        open(f'round{i}.done', 'w').close()
        progress('round', i, n)
    shutil.copyfile(drafts[n], 'racon.fasta')
    after = names('racon.fasta')
    if after < before:
        say(f'{before - after} of {before} sequences could not be polished and were left out')
    if c.get('deltmp', True):
        made = [f'round{i}.{x}' for i in range(1, n + 1) for x in ('paf', 'fasta')]
        for f in made + ([genome] if own_genome else []) + ([reads] if own_reads else []):
            if os.path.exists(f):
                os.unlink(f)
    say('result: ' + os.path.abspath('racon.fasta'))


if __name__ == '__main__':
    sys.exit(main(steps, 'racon_out'))
