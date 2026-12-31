"""Orders and orients the contigs of an assembly along the chromosomes of a related genome: minimap2 and RagTag.

  python run_ragtag.py run.json

run.json: genome (FASTA), reference (FASTA), closeness (auto|same|close|far), threads, and optionally correct (first break contigs
where they disagree with the reference), reads and read_type (short|ont|clr|hifi: break only where the coverage of these reads is
odd as well), gaps (estimate the length of gaps from the reference), args and map_args (lists, further options of
"ragtag.py scaffold" and minimap2).
The output goes to ragtag_out/ next to run.json: scaffolds.fasta, scaffolds.agp, confidence.txt, result.json.
Started again, it skips finished alignments; RagTag itself is quick and always runs.
"""
import json
import os
import shutil
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from scaffold import closeness, gaps, put, records, unpack  # noqa: E402
from steps import fail, main, program, progress, run, say  # noqa: E402

PRESET = {'same': 'asm5', 'close': 'asm10', 'far': 'asm20'}
READS = {'short': ('sr', 'sr'), 'ont': ('map-ont', 'ont'), 'clr': ('map-pb', 'ont'), 'hifi': ('map-hifi', 'corr')}
MAP = 'ragtag.scaffold.asm.paf'  # where RagTag looks for an alignment that is already there


def errors(line):
    if 'ERROR' in line or '[E::' in line:
        say(line)
    elif 'There are no useful alignments' in line:
        say('ERROR: no contig aligns well enough to the reference. Is it a related genome?')


def ragtag(name, argv, log):
    env = {'RAGTAG_SAMTOOLS': program(__file__, 'samtools')}
    run([sys.executable, '-X', 'utf8', '-u', os.path.join(HERE, 'ragtag', name), *argv], log, errors, env=env)


def align(c, preset, query, paf):
    if os.path.exists(paf):
        say(f'skip finished alignment: {paf}')
        return
    run([program(__file__, 'minimap2'), '-x', preset, '-t', str(c['threads']), *c.get('map_args', []), c['reference'], query],
        paf + '.log', errors, paf + '.part')
    if not os.path.getsize(paf + '.part'):
        fail('no contig aligns to the reference. Is it a related genome?', paf + '.log')
    os.replace(paf + '.part', paf)


def align_reads(c):
    """reads to the contigs, sorted and indexed, under the names that RagTag expects"""
    bam, t = 'ragtag.correct.reads.s.bam', str(c['threads'])
    if os.path.exists(bam + '.bai'):
        say('skip finished alignment of the reads')
        return
    run([program(__file__, 'minimap2'), '-ax', READS[c['read_type']][0], '-t', t, 'genome.fa', *c['reads']], 'reads.log', errors, 'reads.sam')
    run([program(__file__, 'samtools'), 'sort', '-@', str(min(4, c['threads'])), '-m', '512M', '-T', 'reads.tmp', '-o', bam, 'reads.sam'],
        'sort.log', errors)
    os.unlink('reads.sam')
    run([program(__file__, 'samtools'), 'index', bam, 'reads.bai.part'], 'index.log', errors)
    os.replace('reads.bai.part', bam + '.bai')


def correct(c, preset):
    """-> name of the FASTA file to go on with, contigs that were broken"""
    if not c.get('correct'):
        progress('correct', 1, 1)
        return 'genome.fa', 0
    progress('correct', 0, 1)
    if not os.path.exists('correct.done'):
        align(c, preset, 'genome.fa', 'ragtag.correct.asm.paf')
        args = []
        if c.get('reads'):
            align_reads(c)
            args = ['-R', c['reads'][0], '-T', READS[c['read_type']][1]]
        ragtag('ragtag_correct.py', [c['reference'], 'genome.fa', '-o', '.', '-t', str(c['threads']),
                                     '--aligner', program(__file__, 'minimap2'), *args], 'correct.log')
        open('correct.done', 'w').close()
        for f in ('ragtag.correct.reads.s.bam', 'ragtag.correct.reads.s.bam.bai'):
            if os.path.exists(f):
                os.unlink(f)
    else:
        say('skip finished step: correct')
    with open('ragtag.correct.agp', encoding='utf-8') as f:
        pieces = Counter(line.split('\t')[0] for line in f if not line.startswith('#'))
    broken = sum(n > 1 for n in pieces.values())
    say(f'contigs broken: {broken}')
    progress('correct', 1, 1)
    return 'ragtag.correct.fasta', broken


def steps(c):
    progress('measure', 0, 1)
    lengths = unpack(c['genome'], 'genome.fa')
    level, differ, part = closeness(__file__, c['closeness'], 'genome.fa', lengths, [c['reference']], c['threads'])
    progress('measure', 1, 1)
    genome, broken = correct(c, PRESET[level])

    progress('map', 0, 1)
    align(c, PRESET[level], genome, MAP)
    progress('map', 1, 1)
    progress('scaffold', 0, 1)
    ragtag('ragtag_scaffold.py', [c['reference'], genome, '-o', '.', '-t', str(c['threads']), '--aligner', program(__file__, 'minimap2'),
                                  *(['-r'] if c.get('gaps') else []), *c.get('args', [])], 'scaffold.log')
    with open('scaffolds.fasta.part', 'wb') as f:
        for name, seq in records('ragtag.scaffold.fasta'):
            put(f, name, seq)
    os.replace('scaffolds.fasta.part', 'scaffolds.fasta')
    shutil.copyfile('ragtag.scaffold.agp', 'scaffolds.agp')
    shutil.copyfile('ragtag.scaffold.confidence.txt', 'confidence.txt')
    with open('ragtag.scaffold.stats', encoding='utf-8') as f:
        s = dict(zip(*(x.split() for x in f.read().splitlines()[:2])))
    with open('confidence.txt', encoding='utf-8') as f:
        rows = [line.split('\t') for line in f.read().splitlines()[1:]]
    scores = [sum(map(float, x)) / len(rows) for x in list(zip(*rows))[1:]]
    names = {x[0] for x in rows}
    with open('scaffolds.agp', encoding='utf-8') as f:
        n = len({p[0] for p in (line.split('\t') for line in f) if len(p) == 9 and p[5] in names})
    placed, unplaced = int(s['placed_bp']), int(s['unplaced_bp'])
    result = {'level': level, 'different': differ, 'aligned': part, 'broken': broken, 'corrected': bool(c.get('correct')),
              'scaffolds': n, 'placed': placed, 'total': placed + unplaced,
              'placed_contigs': int(s['placed_sequences']), 'contigs': int(s['placed_sequences']) + int(s['unplaced_sequences']),
              'gaps': gaps('scaffolds.agp'), 'confidence': scores}
    with open('result.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1)
    os.unlink('ragtag.scaffold.fasta')
    progress('scaffold', 1, 1)
    say(f'placed {placed:,} of {placed + unplaced:,} bp on {n} scaffolds')
    say('result: ' + os.path.abspath('scaffolds.fasta'))


if __name__ == '__main__':
    sys.exit(main(steps, 'ragtag_out'))
