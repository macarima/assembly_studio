"""Removes haplotigs and overlaps from an assembly by the read depth: minimap2 and purge_dups, in the order of its manual.

  python run_purge_dups.py run.json

run.json: genome (FASTA), reads (list), read_type (ont|clr|hifi), threads, and optionally low, mid, high (depth cutoffs, 0: found
by calcuts), ends (only cut at the ends of contigs), keep_high (keep contigs of very high depth), map_args, purge_args, seq_args
(lists, further options of minimap2, purge_dups and get_seqs), deltmp, lang (ko|en, for the report).
The output goes to purge_dups_out/ next to run.json: purged.fasta, haplotigs.fasta, dups.bed, coverage.html.
Started again, it skips the alignments that are done; the steps after them are quick and always run, so other cutoffs can be tried.
"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
import report  # noqa: E402
from steps import fail, main, program, progress, run, say  # noqa: E402

PRESET = {'ont': 'map-ont', 'clr': 'map-pb', 'hifi': 'map-hifi'}
TOP = 500  # highest depth that purge_dups counts
LOWEST = 5  # calcuts ignores depths up to this
BATCHES = 10


def size(path):
    """-> (sequences, bases) of a FASTA file"""
    with open(path, 'rb') as f:
        gz = f.read(2) == b'\x1f\x8b'
    n = bases = 0
    with (gzip.open if gz else open)(path, 'rb') as f:
        for line in f:
            if line.startswith(b'>'):
                n += 1
            elif not n and line.strip():
                fail(f'not a FASTA file: {path}')
            else:
                bases += len(line.strip())
    return n, bases


def batches(files):
    """neighbouring files together, about the same amount in each: minimap2 indexes the genome once for each batch"""
    sizes = [os.path.getsize(f) or 1 for f in files]
    out, before, total = {}, 0, sum(sizes)
    for f, s in zip(files, sizes):
        out.setdefault((before + s / 2) * min(BATCHES, len(files)) // total, []).append(f)
        before += s
    return list(out.values())


def finished(name):
    return os.path.exists(name + '.done')


def finish(name):
    open(name + '.done', 'w').close()


def errors(line):
    if 'ERROR' in line or '[E::' in line:
        say(line)


def depth(c, index):
    """aligns the reads and counts the depth: PB.stat, PB.base.cov"""
    if finished('coverage'):
        say('skip finished step: coverage')
        progress('map', 1, 1)
        progress('coverage', 1, 1)
        return
    groups = batches(c['reads'])
    pafs = [f'reads.{i}.paf' for i in range(1, len(groups) + 1)]
    progress('map', 0, len(groups))
    for i, (files, paf) in enumerate(zip(groups, pafs), 1):
        if os.path.exists(paf):
            say(f'skip finished alignment: {i}')
        else:
            run([program(__file__, 'minimap2'), '-x', PRESET[c['read_type']], *index, '-t', str(c['threads']), *c.get('map_args', []),
                 c['genome'], *files], f'minimap2.{i}.log', errors, paf + '.part')
            os.replace(paf + '.part', paf)
        progress('map', i, len(groups))
    if not any(map(os.path.getsize, pafs)):
        fail('no read aligns to the assembly. Are these the reads of this genome?', 'minimap2.1.log')
    progress('coverage', 0, 1)
    run([program(__file__, 'pbcstat'), *pafs], 'pbcstat.log', errors)
    finish('coverage')
    if c.get('deltmp', True):
        for f in pafs:
            os.unlink(f)
    progress('coverage', 1, 1)


def self_alignment(c, index):
    if finished('self'):
        say('skip finished step: self')
    else:
        progress('self', 0, 1)
        run([program(__file__, 'split_fa'), c['genome']], 'split_fa.log', errors, 'split.fasta')
        run([program(__file__, 'minimap2'), '-x', 'asm5', '-DP', *index, '-t', str(c['threads']), 'split.fasta', 'split.fasta'],
            'minimap2.self.log', errors, 'self.paf')
        finish('self')
        if c.get('deltmp', True):
            os.unlink('split.fasta')
    progress('self', 1, 1)


def cutoffs(c, counts):
    """-> (low, mid, high), warnings"""
    by_hand = c.get('mid') and c.get('high')
    if not by_hand and not sum(counts[LOWEST + 1:TOP]):
        fail(f'the read depth is not above {LOWEST}, too low to find the cutoffs. Use more reads, or enter the cutoffs by hand')
    args = ['-l', str(c.get('low') or LOWEST), '-m', str(c['mid']), '-u', str(c['high'])] if by_hand else ['PB.stat']
    warnings = []

    def watch(line):
        say(line)
        if 'not significantly different' in line:
            warnings.append('unclear')
    run([program(__file__, 'calcuts'), *args], 'calcuts.log', watch, 'cutoffs')
    with open('cutoffs') as f:
        v = [int(x) for x in f.read().split()]
    if not 0 <= v[0] < v[3] < v[5]:
        fail(f'the cutoffs {v[0]}, {v[3]}, {v[5]} make no sense. Enter them by hand', 'calcuts.log')
    return (v[0], v[3], v[5]), warnings


def steps(c):
    before = size(c['genome'])
    if not before[1]:
        fail(f'no sequence in {c["genome"]}')
    # in one piece: with an index in several parts, each part gets alignments of its own and the depth is wrong
    index = ['-I', f'{max(8, before[1] // 10 ** 9 + 1)}G']
    depth(c, index)
    self_alignment(c, index)

    progress('purge', 0, 1)
    counts = [0] * (TOP + 1)
    with open('PB.stat') as f:
        for line in f:
            i, n = map(int, line.split())
            counts[i] = n
    cuts, warnings = cutoffs(c, counts)
    say('cutoffs: low {}, mid {}, high {}'.format(*cuts))
    run([program(__file__, 'purge_dups'), '-2', '-T', 'cutoffs', '-c', 'PB.base.cov', *c.get('purge_args', []), 'self.paf'],
        'purge_dups.log', errors, 'dups.bed')
    run([program(__file__, 'get_seqs'), *(['-e'] if c.get('ends', True) else []), *(['-c'] if c.get('keep_high') else []),
         *c.get('seq_args', []), '-p', 'new', 'dups.bed', c['genome']], 'get_seqs.log', errors)
    after, removed = size('new.purged.fa'), size('new.hap.fa')
    if not after[1]:
        fail('nothing would be left of the assembly. Check the cutoffs', 'calcuts.log')
    kinds = {}
    with open('dups.bed', encoding='utf-8') as f:
        for line in f:
            kind = line.rstrip('\n').split('\t')[3]
            kinds[kind] = kinds.get(kind, 0) + 1
    os.replace('new.purged.fa', 'purged.fasta')
    os.replace('new.hap.fa', 'haplotigs.fasta')
    result = {'before': before, 'after': after, 'removed': removed, 'cutoffs': cuts, 'by_hand': bool(c.get('mid') and c.get('high')),
              'warnings': warnings, 'found': kinds}
    report.write('coverage.html', os.path.basename(c['genome']), counts, result, c.get('lang', 'en'))
    with open('result.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1)
    progress('purge', 1, 1)
    say('result: ' + os.path.abspath('purged.fasta'))


if __name__ == '__main__':
    sys.exit(main(steps, 'purge_dups_out'))
