"""What ntJoin takes from bedtools, btllib and samtools in the original, without programs that do not exist for Windows.

The results are those of the originals. Intervals are (contig, start, end), end not included.
"""
import subprocess
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict, namedtuple

Record = namedtuple('Record', ['id', 'minimizers'])
Minimizer = namedtuple('Minimizer', ['out_hash', 'pos'])


def read_fasta(path):
    "-> (name, sequence) of each record of an uncompressed FASTA file"
    name, parts = None, []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith('>'):
                if name is not None:
                    yield name, ''.join(parts)
                name, parts = line[1:].split(None, 1)[0], []
            else:
                parts.append(line.strip())
    if name is not None:
        yield name, ''.join(parts)


def minimizers(program, path, k, w, threads):
    "btllib.Indexlr: a record with the minimizers of each sequence"
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    with subprocess.Popen([program, '-k', str(k), '-w', str(w), '-t', str(threads), path],
                          stdout=subprocess.PIPE, encoding='utf-8', **flags) as p:
        for line in p.stdout:
            name, found = line.rstrip('\n').split('\t')
            pairs = (x.split(':') for x in found.split(' ')) if found else ()
            yield Record(name, [Minimizer(mx, int(pos)) for mx, pos in pairs])
    if p.returncode:
        raise subprocess.CalledProcessError(p.returncode, program)


def complement(lengths, intervals):
    "bedtools complement: the parts of the contigs (name -> length) that no interval covers, in the order of `lengths`"
    by_contig = defaultdict(list)
    for contig, start, end in intervals:
        by_contig[contig].append((start, end))
    for contig, length in lengths.items():
        at = 0
        for start, end in sorted(by_contig[contig]):
            if start > at:
                yield contig, at, start
            at = max(at, end)
        if at < length:
            yield contig, at, length


def overlapping(intervals):
    "bedtools intersect -c of the intervals with themselves: the sorted intervals that overlap another one"
    by_contig = defaultdict(list)
    for contig, start, end in intervals:
        by_contig[contig].append((start, end))
    for contig in sorted(by_contig):
        found = sorted(by_contig[contig])
        starts, ends = [s for s, _ in found], sorted(e for _, e in found)
        for start, end in found:
            if bisect_left(starts, end) - bisect_right(ends, start) > 1:
                yield contig, start, end
