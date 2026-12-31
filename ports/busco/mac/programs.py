#!/usr/bin/env python3
"""programs.py ENV HMMER PPLACER SEPP OWN BLAST OUT: collects the programs of BUSCO for Apple silicon in OUT/{bin,lib,pylib,licenses}

See README.md for the first four. ENV: conda environment; HMMER, PPLACER: folders with these programs; SEPP: site-packages with sepp and dendropy;
OWN: busco/bin of macos/build.sh; BLAST: unpacked by fetch.sh
"""
import glob
import os
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
env, hmmer, pplacer, sepp, own, blast, out = map(os.path.abspath, sys.argv[1:8])


def needs(path):
    """library names that a Mach-O file loads through @rpath or @loader_path"""
    with open(path, 'rb') as f:
        d = f.read()
    o = 32
    for _ in range(struct.unpack('<I', d[16:20])[0]):
        cmd, size = struct.unpack('<II', d[o:o + 8])
        if cmd in (0xC, 0x80000018, 0x8000001F):
            name = d[o + struct.unpack('<I', d[o + 8:o + 12])[0]:o + size].split(b'\0')[0].decode()
            if name.startswith('@'):
                yield os.path.basename(name)
            elif not name.startswith(('/usr/lib/', '/System/')):
                raise SystemExit(f'{path} needs {name}')
        o += size


for d in ('bin', 'lib', 'pylib', 'licenses'):
    os.makedirs(os.path.join(out, d))
for folder, names in ((os.path.join(env, 'bin'), ('miniprot', 'prodigal', 'metaeuk')), (hmmer, ('hmmsearch', 'hmmalign', 'hmmbuild')),
                      (pplacer, ('pplacer',)), (own, ('bbstats', 'augustus', 'etraining')),
                      (os.path.join(blast, 'bin'), ('makeblastdb', 'tblastn')), (HERE, ('run_sepp',))):
    for n in names:
        shutil.copy(os.path.join(folder, n), os.path.join(out, 'bin', n))
todo = [p for p in glob.glob(os.path.join(out, 'bin', '*')) if not p.endswith('run_sepp')]
while todo:  # the programs look for libraries in ../lib
    for n in needs(todo.pop()):
        dst = os.path.join(out, 'lib', n)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(env, 'lib', n), dst)
            todo.append(dst)
for d in glob.glob(os.path.join(sepp, 'sepp*')) + glob.glob(os.path.join(sepp, 'dendropy*')):
    shutil.copytree(d, os.path.join(out, 'pylib', os.path.basename(d)), ignore=shutil.ignore_patterns('tests', '__pycache__'))
with open(os.path.join(out, 'pylib', 'home.path'), 'w') as f:
    f.write('.\n')  # SEPP reads this file when it starts; sepp_run.py gives the real settings
shutil.copy(os.path.join(blast, 'LICENSE'), os.path.join(out, 'licenses', 'BLAST.txt'))
