"""Assembles HiFi or ONT R10 reads with hifiasm and writes its contigs as FASTA files.

  python run_hifiasm.py run.json

run.json: reads (list), read_type (hifi|ont), threads, purge (bool, false for homozygous or haploid genomes), and optionally
genome_size (bases), haplotypes, hic1 and hic2 (lists), ul (list), telomere, primary, dual_scaf (bools), args (list, further options),
deltmp. The output goes to hifiasm_out/ next to run.json: primary.fasta, and for genomes that are purged hap1.fasta and hap2.fasta
(or alternate.fasta), with the graphs of hifiasm (asm.*.gfa). Started again, hifiasm goes on with the corrected reads that it saved.
"""
import glob
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from steps import WIN, fail, main, program, progress, run, say  # noqa: E402

BULKY = '*.bin', '*.bin.part', 'asm*.r_utg*'


def estimate_bases(files):
    total = 0
    for f in files:
        name, size = f.lower(), os.path.getsize(f)
        gz = name.endswith('.gz')
        fastq = re.search(r'\.(fq|fastq)(\.gz)?$', name)
        total += size / ((1.0 if gz else 2.0) if fastq else (0.3 if gz else 1.0))
    return total


def filter_bits(bases):
    """size of the bloom filter: hifiasm's 37 (16 GB) is meant for a human genome. It changes the memory, not the result"""
    return 0 if bases < 2e8 else max(28, min(39, math.ceil(math.log2(bases))))


def to_fasta(gfa, out):
    """the sequences of a graph -> how many"""
    n = 0
    with open(gfa, 'rb') as f, open(out + '.part', 'wb') as w:
        for line in f:
            if line.startswith(b'S\t'):
                _, name, seq = line.rstrip(b'\r\n').split(b'\t', 3)[:3]
                w.write(b'>' + name + b'\n')
                for i in range(0, len(seq), 1 << 20):
                    w.write(seq[i:i + (1 << 20)])
                w.write(b'\n')
                n += 1
    os.replace(out + '.part', out)
    return n


def command(c):
    argv = [program(__file__, 'hifiasm'), '-o', 'asm', '-t', str(c['threads']), '-f', str(filter_bits(estimate_bases(c['reads'])))]
    if c['read_type'] == 'ont':
        argv.append('--ont')
    if not c['purge']:
        argv.append('-l0')
    if c.get('genome_size'):
        argv += ['--hg-size', f'{c["genome_size"] / 1000:g}k' if c['genome_size'] < 1e8 else f'{c["genome_size"] / 1e6:g}m']  # needs a unit
    for key, opt in (('haplotypes', '--n-hap'), ('telomere', '--telo-m')):
        if c.get(key):
            argv += [opt, str(c[key])]
    for key, opt in (('hic1', '--h1'), ('hic2', '--h2'), ('ul', '--ul')):
        if c.get(key):
            argv += [opt, ','.join(c[key])]
    for key, opt in (('primary', '--primary'), ('dual_scaf', '--dual-scaf')):
        if c.get(key):
            argv.append(opt)
    return argv + c.get('args', []) + c['reads']


def steps(c):
    argv = command(c)
    if WIN and len(subprocess.list2cmdline(argv)) > 32000:
        fail('there are too many input files for one command line. Join some of them first')
    rounds = 3
    for i, a in enumerate(c.get('args', [])):
        if m := re.fullmatch(r'-r(\d*)', a):
            rounds = int(m[1] or (c['args'] + ['3'])[i + 1])
    for f in glob.glob('*.fasta') + glob.glob('asm*.gfa') + glob.glob('*.part'):
        os.unlink(f)
    progress('count', 0, 1)
    state = {'corrected': 0}

    def graph(text=None):
        for s in ('count', 'correct', 'overlap'):
            progress(s, 1, 1)
        progress('graph', 0, 1)

    def watch(line):
        if '[ERROR]' in line or line.startswith('ERROR'):
            say(line)
        elif '::ha_ft_gen]' in line and 'peak_hom' in line:
            progress('count', 1, 1)
            progress('correct', 0, rounds)
        elif m := re.search(r'corrected reads for round (\d+)', line):
            state['corrected'] = int(m[1])
            progress('correct', min(int(m[1]), rounds), rounds)
            if int(m[1]) >= rounds:
                progress('overlap', 0, 1)
        elif 'found overlaps for the final round' in line:
            graph()
        elif line.startswith('Reads has been loaded'):
            say('going on with the corrected reads and overlaps of the earlier run')
            graph()
    log = 'hifiasm.log'
    run(argv, log, watch)
    kind = 'hic' if c.get('hic1') else 'bp'
    primary = 'asm.p_ctg.gfa' if c.get('primary') else f'asm.{kind}.p_ctg.gfa'
    if not os.path.exists(primary):  # hifiasm ends with code 0 when it does not like an option
        with open(log, encoding='utf-8', errors='replace') as f:
            for line in f.read().splitlines()[-5:]:
                say('  ' + line)
        fail('hifiasm wrote no assembly', log)
    progress('graph', 1, 1)
    progress('finish', 0, 1)
    if not to_fasta(primary, 'primary.fasta'):
        fail('hifiasm found no contig. Is the read type right, and is there enough depth (about 13x per haplotype or more)?', log)
    if c['purge']:
        others = {'asm.a_ctg.gfa': 'alternate.fasta'} if c.get('primary') else {
            f'asm.{kind}.hap{i}.p_ctg.gfa': f'hap{i}.fasta' for i in range(1, 1 + max(2, c.get('haplotypes') or 2))}
        for gfa, fasta in others.items():
            if os.path.exists(gfa):
                to_fasta(gfa, fasta)
    if c.get('deltmp', True):
        for pattern in BULKY:
            for f in glob.glob(pattern):
                os.unlink(f)
    progress('finish', 1, 1)
    say('result: ' + os.path.abspath('primary.fasta'))


if __name__ == '__main__':
    sys.exit(main(steps, 'hifiasm_out'))
