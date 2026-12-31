"""The few parts of pysam that RagTag's scaffold and correct use. pysam itself does not exist for Windows.

FastaFile reads an uncompressed FASTA file and keeps its index in memory: no .fai file appears next to the user's file.
The functions for BAM files call the samtools program named in RAGTAG_SAMTOOLS.
"""
import os
import subprocess


class FastaFile:
    def __init__(self, path):
        self._f = open(path, 'rb')
        self._index = {}  # name -> [length, offset, bases per line, bytes per line]
        self.references = []
        entry, short = None, False
        offset = 0
        for line in self._f:
            if line.startswith(b'>'):
                words = line[1:].split(None, 1)
                name = words[0].decode('utf-8') if words else ''
                if not name or name in self._index:
                    raise ValueError('sequence without a name or name used twice in %s: %s' % (path, name))
                self.references.append(name)
                entry = self._index[name] = [0, offset + len(line), 0, 0]
                short = False
            else:
                n = len(line.rstrip())
                if entry is None and n:
                    raise ValueError('not a FASTA file: %s' % path)
                if n:
                    if short or entry[2] and n > entry[2]:
                        raise ValueError('lines of different length in sequence %s of %s' % (self.references[-1], path))
                    if not entry[2]:
                        entry[2:] = n, len(line)
                    entry[0] += n
                    short = len(line) != entry[3] or n != entry[2]
                elif entry:
                    short = True
            offset += len(line)

    def get_reference_length(self, name):
        return self._index[name][0]

    def fetch(self, name, start=0, end=None):
        length, offset, bases, width = self._index[name]
        end = length if end is None else min(end, length)
        if start >= end:
            return ''
        first = offset + start // bases * width + start % bases
        last = offset + (end - 1) // bases * width + (end - 1) % bases + 1
        self._f.seek(first)
        return self._f.read(last - first).translate(None, b'\r\n').decode('ascii')

    def close(self):
        self._f.close()


def _samtools(*args):
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    return subprocess.run([os.environ['RAGTAG_SAMTOOLS'], *args], stdout=subprocess.PIPE, check=True, encoding='utf-8', **flags).stdout


def stats(*args):
    return _samtools('stats', *args)


class samtools:
    @staticmethod
    def depth(*args):
        return _samtools('depth', *args)


class AlignmentFile:
    def __init__(self, path):
        lines = (x.split('\t') for x in _samtools('view', '-H', path).splitlines() if x.startswith('@SQ'))
        tags = (dict(x.split(':', 1) for x in line[1:]) for line in lines)
        self._lengths = {t['SN']: int(t['LN']) for t in tags}

    def get_reference_length(self, name):
        return self._lengths[name]
