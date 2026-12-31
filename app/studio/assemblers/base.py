"""Interface between the window and one tool: an assembler, or a program for the work before or after the assembly.

To add a tool, subclass Assembler, list it in assemblers/__init__.py and put
its programs in engines/<id>/. The window builds its form from fields().
"""
import os
import subprocess
import sys

from ..lang import T

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if not os.path.isdir(os.path.join(ROOT, 'engines')):  # running from the source tree
    ROOT = os.environ.get('STUDIO_ROOT', ROOT)


class Field:
    """kind: text | lines | choice | bool | file | files. `resource` fields may change when a run is resumed.

    file gives a path ('' if empty), files a list of paths; the window checks that they exist
    and, unless `optional`, that something was chosen.
    """

    def __init__(self, key, label, kind='text', default='', choices=(), tip='', advanced=False, resource=False,
                 optional=False):
        self.optional = optional
        self.key, self.label, self.kind, self.default = key, label, kind, default
        self.choices, self.tip, self.advanced, self.resource = choices, tip, advanced, resource


# read types only some tools tell apart -> the general type
READ_KIND = {'ont-old': 'ont', 'ont-corr': 'ont', 'clr-corr': 'clr', 'clr-rs': 'clr'}


READ_EXT = ('.fa', '.fasta', '.fq', '.fastq', '.fna', '.fa.gz', '.fasta.gz', '.fq.gz', '.fastq.gz', '.fna.gz')


class InputError(Exception):
    pass


class Assembler:
    id = ''
    name = ''
    available = False
    section = 'assembly'  # preprocess | assembly | polish | postprocess | assess: its place in the list on the left
    group = ''  # a key of GROUPS: smaller heading inside the section; keep tools of a group together
    reads_optional = False
    takes_reads = True  # False: the list of files holds something else, such as a reference genome
    read_ext = READ_EXT  # endings of the files that the list of reads takes
    report = False  # there is a page to open in the browser, see report_page()
    work = ()  # what a run writes into the output folder and moves aside when it starts over
    assembly_field = ''  # key of the 'file' field that takes an assembly made by another tool

    # texts are looked up each time, because the user can change the language
    @property
    def summary(self):
        return ''

    @property
    def stages(self):
        """(id, label)"""
        return ()

    @property
    def job(self):
        """what the tool does, as shown on buttons and in messages"""
        return T('조립', 'Assembly')

    @property
    def go_on_label(self):
        """button below the result of another tool"""
        return T(f'{self.name}에서 이어서 {self.job}', f'Continue in {self.name}')

    @property
    def reads_label(self):
        return T('입력 리드 (FASTA/FASTQ, .gz 가능)', 'Input reads (FASTA/FASTQ, .gz allowed)')

    @property
    def no_files(self):
        """message when the list of files is empty"""
        return T('입력 리드 파일을 추가해 주세요.', 'Add the input read files.')

    def engine_dir(self):
        return os.path.join(ROOT, 'engines', self.id)

    def fields(self):
        return []

    def suggest(self, files, cpus, ram_gb):
        """field key -> value that suits the data and this computer"""
        return {}

    def example(self):
        """-> (files, values) of a small bundled data set, or None"""
        return None

    cfg_names = ()  # names that only the run.cfg of this tool has; empty if it has no such file

    def from_cfg(self, cfg, base, fit):
        """{name: value} of a user's run.cfg in folder `base` -> (values, files or None, notes for the user).
        fit: leave out what depends on the computer"""
        raise NotImplementedError

    def demand(self, values):
        """-> (threads, GB of RAM) that the settings ask for at the same time, as far as they say"""
        return whole(values.get('threads')), 0

    def follows(self, other):
        """can this tool go on with the result of `other`?"""
        return bool(self.assembly_field) and other.section != 'preprocess' and other is not self

    def from_run(self, other, files, values, result):
        """a finished run of `other` and the path of its result -> (files, values) that continue with this tool;
        files None: leave the list of reads as it is"""
        out = {}
        fd = next((f for f in self.fields() if f.key == 'read_type'), None)
        if fd and values.get('read_type'):
            offered = [c[0] for c in fd.choices]
            t = values['read_type']
            t = t if t in offered else READ_KIND.get(t, t)
            if t in offered:
                out['read_type'] = t
        out[self.assembly_field] = result
        return list(files) if other.takes_reads == self.takes_reads else None, out

    def prepare(self, files, values, outdir, restart):
        """write the input files of the engine; -> argv. Raises InputError with a message for the user."""
        raise NotImplementedError

    def uses_own_work(self, files, outdir):
        """is one of the input files among those that a run in `outdir` would move or overwrite?"""
        def key(*parts):
            return os.path.normcase(os.path.realpath(os.path.join(*parts)))
        own = [key(outdir, name) for name in self.work]
        return any(f == w or f.startswith(w + os.sep) for f in map(key, files) for w in own)

    def parse(self, line):
        """log line -> ('stage', id, done, total) | ('error_log', path) | None"""
        return None

    def report_page(self, result):
        """path of the page, from the path of the result"""
        return result

    def result(self, outdir):
        """-> (path of the assembly or report, [((Korean label, English label), value), ...]) or None"""
        return None


def whole(text):
    return int(text) if text and text.isascii() and text.isdigit() else 0


def python_exe():
    p = os.path.join(ROOT, 'runtime', *(('python.exe',) if os.name == 'nt' else ('bin', 'python3')))
    return p if os.path.exists(p) else sys.executable


def fasta_stats(path):
    """-> [((Korean label, English label), value), ...]"""
    lens, n, gc, unknown = [], 0, 0, 0
    with open(path, 'rb') as f:
        for line in f:
            if line.startswith(b'>'):
                if n:
                    lens.append(n)
                n = 0
            else:
                s = line.strip().upper()
                n += len(s)
                gc += s.count(b'G') + s.count(b'C')
                unknown += s.count(b'N')
    if n:
        lens.append(n)
    if not lens:
        return []
    lens.sort(reverse=True)
    total, acc, n50, l50 = sum(lens), 0, 0, 0
    for i, x in enumerate(lens, 1):
        acc += x
        if acc * 2 >= total:
            n50, l50 = x, i
            break
    return [(('컨티그 수', 'Contigs'), f'{len(lens):,}'), (('전체 길이', 'Total length'), f'{total:,} bp'),
            (('N50', 'N50'), f'{n50:,} bp'), (('L50', 'L50'), f'{l50:,}'),
            (('가장 긴 컨티그', 'Longest contig'), f'{lens[0]:,} bp'),
            (('GC 비율', 'GC content'), f'{100 * gc / max(1, total - unknown):.2f} %')]
