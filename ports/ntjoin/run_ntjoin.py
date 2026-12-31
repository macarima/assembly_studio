"""Orders and orients the contigs of an assembly along one or more related genomes: ntJoin, without alignments.

  python run_ntjoin.py run.json

run.json: genome (FASTA), references (list of FASTA files), closeness (auto|same|close|far), threads, and optionally k and w
(0: by closeness), weights (one for each reference, default 2; the assembly has 1), n (lowest weight of a connection), cut (cut contigs
where they disagree with the references), min_gap, max_gap (0: no limit), args (list, further options of ntjoin_run.py).
The output goes to ntjoin_out/ next to run.json: scaffolds.fasta, scaffolds.agp, scaffolds.path, result.json.
Started again, it skips the minimizers that are done.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from scaffold import closeness, gaps, put, records, unpack  # noqa: E402
from steps import fail, main, program, progress, run, say  # noqa: E402

# k-mer and window: smaller ones find more in distant genomes, but need more memory
SIZES = {'same': (32, 1000), 'close': (32, 500), 'far': (24, 250)}


def minimizers(path, name, k, w, threads):
    out = f'{name}.k{k}.w{w}.tsv'
    if os.path.exists(out):
        say(f'skip finished file: {out}')
    else:
        run([program(__file__, 'indexlr'), '-k', str(k), '-w', str(w), '-t', str(threads), '-o', out + '.part', path], out + '.log', say)
        os.replace(out + '.part', out)
    return out


def whole(name, lengths):
    """ntJoin calls a contig that it left alone NAME:0-LENGTH -> NAME, or the name as it is for a part of a contig"""
    m = re.fullmatch(r'(.+):(\d+)-(\d+)', name)
    # NAME can be a scaffold of an earlier run, whose name is taken now
    return m[1] if m and m[2] == '0' and lengths.get(m[1]) == int(m[3]) and not re.fullmatch(r'ntJoin\d+', m[1]) else name


def steps(c):
    refs, threads = c['references'], c['threads']
    progress('measure', 0, 1)
    lengths = unpack(c['genome'], 'genome.fa', strip=True)
    level, differ, part = closeness(__file__, c['closeness'], 'genome.fa', lengths, refs, threads)
    k, w = c.get('k') or SIZES[level][0], c.get('w') or SIZES[level][1]
    say(f'k-mer {k}, window {w}')
    progress('measure', 1, 1)

    progress('minimizers', 0, len(refs) + 1)
    own = minimizers('genome.fa', 'genome.fa', k, w, threads)
    progress('minimizers', 1, len(refs) + 1)
    tables = []
    for i, r in enumerate(refs, 1):
        tables.append(minimizers(r, f'reference{i}.fa', k, w, threads))
        progress('minimizers', i + 1, len(refs) + 1)

    progress('graph', 0, 1)
    n = c.get('n') or 2

    def watch(line):
        if 'Printing output scaffolds' in line:
            progress('graph', 1, 1)
            progress('scaffold', 0, 1)
        elif 'components in graph: 0' in line:
            say('ERROR: the assembly and the references have no minimizers in common. Are they related genomes? '
                'If they are, choose a more distant closeness, or RagTag')
    args = [*tables, '-s', own, '-l', '1', '-r', ' '.join(map(str, c.get('weights') or [2] * len(refs))), '-p', 'out', '-k', str(k),
            '-n', str(n), '-g', str(c.get('min_gap') or 20), '--overlap_gap', str(c.get('min_gap') or 20), '-G', str(c.get('max_gap') or 0),
            '--agp', '--overlap', '--btllib_t', str(threads), '--indexlr', program(__file__, 'indexlr'),
            *([] if c.get('cut') else ['--no_cut']), *c.get('args', [])]
    # the order of Python's sets decides about the numbers of the scaffolds: the same in every run
    env = {'PYTHONHASHSEED': '0', 'PYTHONPATH': os.path.join(HERE, 'pylib')}
    run([sys.executable, '-X', 'utf8', '-u', os.path.join(HERE, 'ntjoin', 'ntjoin_run.py'), *args], 'ntjoin.log', watch, env=env)

    made = f'genome.fa.k{k}.w{w}.n{n}'
    scaffolds = 0
    with open('scaffolds.fasta.part', 'wb') as f:
        if os.path.getsize(made + '.assigned.scaffolds.fa'):
            for name, seq in records(made + '.assigned.scaffolds.fa'):
                put(f, name, seq)
                scaffolds += 1
        if not scaffolds:
            fail('no contigs could be joined. Choose a more distant closeness, or use RagTag', 'ntjoin.log')
        if os.path.getsize(made + '.unassigned.scaffolds.fa'):
            for name, seq in records(made + '.unassigned.scaffolds.fa'):
                put(f, whole(name, lengths), seq)
    os.replace('scaffolds.fasta.part', 'scaffolds.fasta')
    placed, contigs = 0, set()
    with open('out.agp', encoding='utf-8') as f, open('scaffolds.agp', 'w', encoding='utf-8', newline='\n') as g:
        for line in f:
            p = line.rstrip('\n').split('\t')
            joined = re.fullmatch(r'ntJoin\d+', p[0])
            if not joined:
                p[0] = whole(p[0], lengths)
            elif p[4] == 'W':
                placed += int(p[7]) - int(p[6]) + 1
                contigs.add(p[5])
            g.write('\t'.join(p) + '\n')
    os.replace('out.path', 'scaffolds.path')
    for f in (made + '.assigned.scaffolds.fa', made + '.unassigned.scaffolds.fa', 'out.agp'):
        os.unlink(f)
    result = {'level': level, 'different': differ, 'aligned': part, 'k': k, 'w': w, 'scaffolds': scaffolds, 'placed': placed,
              'total': sum(lengths.values()), 'placed_contigs': len(contigs), 'contigs': len(lengths), 'gaps': gaps('scaffolds.agp')}
    with open('result.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1)
    progress('scaffold', 1, 1)
    say(f'placed {placed:,} of {result["total"]:,} bp on {scaffolds} scaffolds')
    say('result: ' + os.path.abspath('scaffolds.fasta'))


if __name__ == '__main__':
    sys.exit(main(steps, 'ntjoin_out'))
