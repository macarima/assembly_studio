"""Makes the example for RagTag and ntJoin: three chromosomes of yeast strain SK1 cut into contigs, and those of strain S288C.

  python make_example.py SK1.fa S288C.fa OUT

SK1.fa: GCA_002057885.1, S288C.fa: GCF_000146045.2, both from NCBI (chromosomes I, III and VI are used).
OUT gets draft.fasta.gz (contigs in random order and orientation), reference.fasta.gz and truth.tsv (contig, chromosome, start, strand).
"""
import gzip
import os
import random
import sys

R = random.Random(20261231)
USE = 0, 2, 5


def read(path):
    out = []
    with open(path) as f:
        for line in f:
            if line[0] == '>':
                out.append([line[1:].split()[0], []])
            else:
                out[-1][1].append(line.strip().upper())
    return [(name, ''.join(parts)) for name, parts in out]


def write(path, records):
    with open(path, 'wb') as raw, gzip.GzipFile('', 'wb', 9, raw, mtime=0) as f:
        for name, s in records:
            f.write((f'>{name}\n' + ''.join(s[i:i + 80] + '\n' for i in range(0, len(s), 80))).encode())


def main(sample, reference, out):
    os.makedirs(out, exist_ok=True)
    pieces = []
    for i, label in zip(USE, ('I', 'III', 'VI')):
        s = read(sample)[i][1]
        at = 0
        while at < len(s):
            n = R.randrange(15000, 60000)
            piece, strand = s[at:at + n], R.choice('+-')
            if len(piece) >= 5000:
                pieces.append((piece if strand == '+' else piece[::-1].translate(str.maketrans('ACGT', 'TGCA')), label, at, strand))
            at += n + R.randrange(0, 1000)
    R.shuffle(pieces)
    write(os.path.join(out, 'draft.fasta.gz'), [(f'ctg{i}', p[0]) for i, p in enumerate(pieces, 1)])
    ref = read(reference)
    write(os.path.join(out, 'reference.fasta.gz'), [(f'chr{label}', ref[i][1]) for i, label in zip(USE, ('I', 'III', 'VI'))])
    with open(os.path.join(out, 'truth.tsv'), 'w', newline='\n') as f:
        f.writelines('\t'.join(map(str, (f'ctg{i}', *p[1:]))) + '\n' for i, p in enumerate(pieces, 1))


if __name__ == '__main__':
    main(*sys.argv[1:])
