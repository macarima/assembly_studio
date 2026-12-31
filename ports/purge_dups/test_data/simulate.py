"""Makes the example: a simulated diploid genome, assembled with a haplotig and an overlap that purge_dups should remove.

  python simulate.py GENOME.fa OUT [SIZE [DEPTH [ERROR [HET]]]]

One copy is the start of GENOME (E. coli MG1655, NC_000913, for the bundled files; SIZE bases, 0: all of it), the other one has
HET differences per base. OUT gets draft.fasta (contigs), reads.fasta.gz (DEPTH from each copy) and truth.tsv (what to remove).
"""
import gzip
import os
import random
import sys

R = random.Random(20261231)
BASES = 'ACGT'


def mutate(s, rate, indels):
    """-> (changed sequence, position in it for every 1000th base of s)"""
    out, where, n = [], {}, 0
    for i, b in enumerate(s):
        if i % 1000 == 0:
            where[i] = n
        if R.random() < rate:
            x = R.random()
            piece = '' if x < indels / 2 else b + R.choice(BASES) if x < indels else R.choice([c for c in BASES if c != b])
        else:
            piece = b
        out.append(piece)
        n += len(piece)
    return ''.join(out), where


def flip(s):
    return s[::-1].translate(str.maketrans('ACGT', 'TGCA'))


def main(genome, out, size=250000, depth=15, error=0.002, het=0.01):
    size, depth, error, het = int(size), float(depth), float(error), float(het)
    with (gzip.open if genome.endswith('.gz') else open)(genome, 'rt') as f:
        a = ''.join(x.strip().upper() for x in f if x[0] != '>')
    a = ''.join(c if c in BASES else 'A' for c in a)[:size or None]
    b, at = mutate(a, het, 0.1)
    os.makedirs(out, exist_ok=True)
    contigs, truth = [], []
    unit = 250000
    for k, s in enumerate(range(0, len(a) - unit + 1, unit), 1):
        contigs.append((f'ctg{k}a', a[s:s + 150000]))
        contigs.append((f'ctg{k}b', b[at[s + 130000]:at[s + 150000]] + a[s + 150000:s + unit]))  # its start is the end of the other copy
        contigs.append((f'ctg{k}h', flip(b[at[s + 40000]:at[s + 90000]])))
        truth += [(f'ctg{k}a/ctg{k}b', 20000, 'overlap'), (f'ctg{k}h', 50000, 'haplotig')]
    with open(os.path.join(out, 'draft.fasta'), 'w', newline='\n') as f:
        for name, s in contigs:
            f.write(f'>{name}\n' + ''.join(s[i:i + 80] + '\n' for i in range(0, len(s), 80)))
    with open(os.path.join(out, 'truth.tsv'), 'w', newline='\n') as f:
        f.writelines('\t'.join(map(str, t)) + '\n' for t in truth)
    n = 0
    with open(os.path.join(out, 'reads.fasta.gz'), 'wb') as raw, gzip.GzipFile('', 'wb', 9, raw, mtime=0) as f:
        for copy in (a, b):
            left = depth * len(copy)
            while left > 0:
                length = min(len(copy), max(3000, int(R.gauss(12000, 3000))))
                s = R.randrange(-length + 3000, len(copy) - 3000)  # so that the ends are covered as well
                r = copy[max(0, s):s + length]
                left -= len(r)
                if R.random() < .5:
                    r = flip(r)
                n += 1
                f.write(f'>r{n}\n{mutate(r, error, .5)[0]}\n'.encode())


if __name__ == '__main__':
    main(*sys.argv[1:])
