"""What run_ragtag.py and run_ntjoin.py have in common: reading the assemblies, how far the reference is, and the result files."""
import gzip
import os

from steps import fail, program, run, say

WIDTH = 80
CHUNK, CHUNKS = 20000, 200  # pieces of the assembly that measure how far the reference is
# differences per base up to which a level of closeness fits, see closeness()
LEVELS = (('same', .005), ('close', .03), ('far', 1))


def records(path):
    """-> (name, sequence as bytes) of each record of a FASTA file, gzipped or not"""
    with open(path, 'rb') as f:
        gz = f.read(2) == b'\x1f\x8b'
    name, parts, seen = None, [], set()
    try:
        with (gzip.open if gz else open)(path, 'rb') as f:
            for line in f:
                if line.startswith(b'>'):
                    if name is not None:
                        yield name, b''.join(parts)
                    words = line[1:].split(None, 1)
                    name, parts = words[0].decode('utf-8', 'replace') if words else '', []
                    if not name or name in seen:
                        fail(f'a sequence without a name in {path}' if not name else f'the name {name} is used twice in {path}')
                    seen.add(name)
                elif name is None:
                    if line.strip():
                        fail(f'not a FASTA file: {path}')
                else:
                    parts.append(line.strip())
    except (EOFError, gzip.BadGzipFile):
        fail(f'damaged or incomplete file: {path}')
    if name is None:
        fail(f'no sequence in {path}')
    yield name, b''.join(parts)


def put(f, name, seq):
    f.write(b'>' + name.encode() + b'\n')
    for i in range(0, len(seq), WIDTH):
        f.write(seq[i:i + WIDTH])
        f.write(b'\n')


def unpack(path, out, strip=False):
    """writes the assembly as a plain FASTA file with lines of one length; strip: without N at the ends of contigs
    -> {name: length}"""
    lengths, trimmed = {}, 0
    with open(out + '.part', 'wb') as f:
        for name, seq in records(path):
            if strip and seq:
                n = len(seq)
                seq = seq.strip(b'Nn')
                trimmed += n != len(seq)
            if seq:
                lengths[name] = len(seq)
                put(f, name, seq)
    if not lengths:
        fail(f'no sequence in {path}')
    os.replace(out + '.part', out)
    if trimmed:
        say(f'removed N from the ends of {trimmed} contigs')
    return lengths


def sample(path, lengths, out):
    """writes pieces from all over the assembly -> number of them"""
    total = sum(lengths.values())
    step = max(CHUNK, total // CHUNKS)
    n = at = 0
    with open(out, 'wb') as f:
        for name, seq in records(path):
            for start in range(-at % step, len(seq), step):
                piece = seq[start:start + CHUNK]
                if len(piece) >= 2000:
                    n += 1
                    put(f, f'{n}', piece)
            at += len(seq)
    return n


def distance(script, genome, lengths, reference, threads):
    """aligns pieces of the assembly to the reference -> (median differences per base, part of the pieces that align)"""
    n = sample(genome, lengths, 'sample.fa')
    if not n:
        return None, 0
    # the index in parts of 1 Gb keeps the memory low; each piece then has a best alignment in every part
    run([program(script, 'minimap2'), '-cx', 'asm20', '--secondary=no', '-I', '1G', '-t', str(threads), reference, 'sample.fa'],
        'measure.log', lambda line: say(line) if 'ERROR' in line else None, 'sample.paf')
    best = {}
    with open('sample.paf', encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\n').split('\t')
            tags = {x[:2]: x[5:] for x in p[12:]}
            score = int(tags['AS'])
            if score > best.get(p[0], (0,))[0]:
                best[p[0]] = score, float(tags['de'])
    os.unlink('sample.fa')
    os.unlink('sample.paf')
    if not best:
        return None, 0
    found = sorted(d for _, d in best.values())
    return found[len(found) // 2], len(best) / n


def closeness(script, asked, genome, lengths, references, threads):
    """-> (level: same|close|far, differences per base to the farthest reference or None, part of the pieces that align there)"""
    worst, least = None, 1
    for r in references:
        d, part = distance(script, genome, lengths, r, threads)
        say(f'{os.path.basename(r)}: ' + ('no similar sequence found' if d is None else f'{100 * d:.2f}% different, {100 * part:.0f}% of the samples align'))
        if d is None:
            worst, least = None, 0
            break
        if worst is None or d > worst:
            worst = d
        least = min(least, part)
    level = asked
    if asked == 'auto':
        level = 'far' if worst is None else next(name for name, limit in LEVELS if worst <= limit)
        say(f'closeness chosen: {level}')
    return level, worst, least


def gaps(agp):
    """-> (number of gaps, bases in them) of an AGP file"""
    n = bases = 0
    with open(agp, encoding='utf-8') as f:
        for line in f:
            p = line.rstrip('\n').split('\t')
            if len(p) == 9 and p[4] in 'NU':
                n += 1
                bases += int(p[5])
    return n, bases
