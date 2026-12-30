"""One BUSCO run: its settings, command line, checks and result."""
import dataclasses
import glob
import gzip
import json
import os
import platform
import re
import shutil
import sys
import zipfile

from ..assemblers.base import ROOT, InputError, python_exe
from ..lang import T

WINDOWS = os.name == 'nt'
ENGINE = os.path.join(ROOT, 'engines', 'busco')

SEQ_EXT = ('.fa', '.fasta', '.fna', '.faa', '.fas', '.ffn', '.pep', '.cds')
SEQ_EXT += tuple(e + '.gz' for e in SEQ_EXT)
MODES = {'genome': ('게놈 (genome)', 'Genome'), 'proteins': ('단백질 (proteins)', 'Proteins'),
         'transcriptome': ('전사체 (transcriptome)', 'Transcriptome')}
AUTO = {'auto': (('자동 선택: 세균 · 고세균 · 진핵생물', 'Automatic: bacteria, archaea, eukaryotes'),
                 '--auto-lineage', ('bacteria', 'archaea', 'eukaryota')),
        'auto-prok': (('자동 선택: 세균 · 고세균', 'Automatic: bacteria, archaea'), '--auto-lineage-prok', ('bacteria', 'archaea'))}
# With SEPP, BUSCO also finds the closest dataset below the root and downloads what it needs during the run.
PLACEMENT = os.path.exists(os.path.join(ENGINE, 'bin', 'run_sepp'))
if PLACEMENT:
    AUTO['auto-euk'] = (('자동 선택: 진핵생물', 'Automatic: eukaryotes'), '--auto-lineage-euk', ('eukaryota',))
WAITING, RUNNING, DONE, FAILED, STOPPED = 'waiting', 'running', 'done', 'failed', 'stopped'
STATES = {WAITING: ('대기', 'Waiting'), RUNNING: ('실행 중', 'Running'), DONE: ('완료', 'Done'), FAILED: ('실패', 'Failed'),
          STOPPED: ('중지됨', 'Stopped')}


def program(name):
    return os.path.exists(os.path.join(ENGINE, 'bin', name + ('.exe' if WINDOWS else '')))


# NCBI's BLAST programs for Macs start on macOS 14 or later
TBLASTN = program('tblastn') and (sys.platform != 'darwin' or int(platform.mac_ver()[0].split('.')[0] or 0) >= 14)
AUGUSTUS = TBLASTN and program('augustus')


def augustus_species():
    """names of the species that Augustus has parameters for"""
    try:
        with zipfile.ZipFile(os.path.join(ENGINE, 'augustus', 'species.zip')) as z:
            names = {n.split('/')[0] for n in z.namelist() if n.endswith('_parameters.cfg')}
    except (OSError, zipfile.BadZipFile):
        return []
    return sorted(names - {'generic'}, key=str.lower)


@dataclasses.dataclass
class Job:
    name: str
    input: str
    mode: str
    lineage: str  # dataset name, or a key of AUTO
    out_path: str
    predictor: str = 'default'  # default, miniprot, metaeuk, augustus
    species: str = ''  # for Augustus; empty: the one that the dataset names
    cpu: int = 4
    contig_break: int = 10
    data: str = ''  # dataset folder
    own: dict = dataclasses.field(default_factory=dict)  # datasets in the user's own folders: {name: path}
    state: str = WAITING
    summary: str = ''
    seconds: float = 0
    finished: str = ''
    created: bool = False  # the output folder was made by this job, so it may be overwritten
    resume: bool = False

    @property
    def folder(self):
        return os.path.join(self.out_path, self.name)

    def to_dict(self):
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, d):
        keys = {f.name for f in dataclasses.fields(cls)}
        job = cls(**{k: v for k, v in d.items() if k in keys})
        old = {ko: key for key, (ko, _) in STATES.items()}  # BUSCO Studio saved the Korean words
        job.state = old.get(job.state, job.state)
        if job.state == RUNNING:  # the program was closed during the run
            job.state = STOPPED
        return job

    def lineage_label(self):
        return T(*AUTO[self.lineage][0]).split(':')[0] if self.lineage in AUTO else self.lineage

    def dataset(self, name):
        return self.own.get(name) or os.path.join(self.data, 'lineages', name)

    def argv(self):
        a = [python_exe(), '-u', os.path.join(ENGINE, 'run_busco.py'), '-i', self.input, '-o', self.name,
             '--out_path', self.out_path, '-m', self.mode, '-c', str(self.cpu),
             '--download_path', self.data, '--contig_break', str(self.contig_break)]
        if self.lineage not in AUTO or not PLACEMENT:
            a.append('--offline')
        if self.lineage in AUTO:
            a.append(AUTO[self.lineage][1])
            for p in self.own.values():
                a += ['--local_dataset', p]
        else:
            a += ['-l', self.dataset(self.lineage)]
        if self.mode == 'genome' and self.predictor != 'default':
            a.append('--' + self.predictor)
            if self.predictor == 'augustus' and self.species:
                a += ['--augustus_species', self.species]
        if os.path.isdir(self.folder) and self.created:
            a.append('-r' if self.resume else '-f')
        return a

    def prepare_resume(self):
        """BUSCO refuses to continue when it was stopped during the HMMER step, so only that step starts over"""
        if self.resume and self.created and os.path.isdir(self.folder):
            for d, names, _ in os.walk(self.folder):
                if 'hmmer_output' in names:
                    shutil.rmtree(os.path.join(d, 'hmmer_output'))
                    names.remove('hmmer_output')

    def check(self):
        """raise InputError when BUSCO could not run"""
        if not os.path.isfile(self.input):
            raise InputError(T(f'입력 파일을 찾을 수 없습니다: {self.input}', f'Input file not found: {self.input}'))
        for p in (self.input, self.out_path, self.data, *([] if self.lineage in AUTO else [self.dataset(self.lineage)])):
            if '%' in p:
                raise InputError(T(f'경로에 % 문자가 있으면 BUSCO가 실행되지 않습니다: {p}', f'BUSCO does not run with a % character in a path: {p}'))
        if self.lineage in AUTO and PLACEMENT:
            pass
        elif self.lineage in AUTO:
            need = AUTO[self.lineage][2]
            missing = [n for n in (f'{x}_odb12.2' for x in need)
                       if not os.path.isfile(os.path.join(self.dataset(n), 'dataset.cfg'))]
            if missing:
                raise InputError(T('자동 선택에 필요한 데이터셋이 없습니다: ', 'The automatic choice needs datasets that are missing: ') + ', '.join(missing))
        elif not os.path.isfile(os.path.join(self.dataset(self.lineage), 'dataset.cfg')):
            raise InputError(T(f'데이터셋이 없습니다: {self.dataset(self.lineage)}', f'Dataset not found: {self.dataset(self.lineage)}'))
        if os.path.isdir(self.folder) and not self.created and os.listdir(self.folder):
            raise InputError(T(f'같은 이름의 폴더가 이미 있습니다: {self.folder}', f'A folder with this name exists already: {self.folder}'))
        if WINDOWS:
            # longest file below the result folder; Windows allows 259 characters by default
            longest = len(self.folder) + max(110, 90 + len(os.path.basename(self.input)))
            if self.predictor == 'augustus':  # .../augustus_output/retraining_parameters/BUSCO_name/BUSCO_name_exon_probs.pbl
                longest = max(longest, len(self.folder) + 120 + 2 * len(self.name))
            if longest > 255:
                raise InputError(T('저장 폴더 경로나 입력 파일 이름이 너무 깁니다. 더 짧은 폴더를 골라 주세요.',
                                   'The path of the output folder or the name of the input file is too long. Choose a shorter folder.'))


def clean_name(text):
    text = re.sub(r'[<>:"/\\|?*%\x00-\x1f]', '_', text).strip(' .')
    if re.fullmatch(r'(?i)(con|prn|aux|nul|com\d|lpt\d)', text) or text.startswith('-'):
        text = '_' + text
    return text[:60].rstrip(' .') or 'busco'


def stem(path):
    n = os.path.basename(path)
    for e in sorted(SEQ_EXT, key=len, reverse=True):
        if n.lower().endswith(e):
            return n[:-len(e)]
    return os.path.splitext(n)[0]


def unique_name(base, out_path, taken):
    """a name that no job in the list and no folder on disk uses"""
    taken = {t.lower() for t in taken}
    name, i = base, 2
    while name.lower() in taken or os.path.exists(os.path.join(out_path, name)):
        name, i = f'{base}_{i}', i + 1
    return name


def sniff(path):
    """'dna', 'protein' or '' (not FASTA) from the first sequence characters"""
    try:
        with open(path, 'rb') as f:
            gz = f.read(2) == b'\x1f\x8b'
        with (gzip.open if gz else open)(path, 'rb') as f:
            head = f.read(200000)
    except (OSError, EOFError):
        return ''
    if not head.lstrip().startswith(b'>'):
        return ''
    seq = b''.join(l.strip() for l in head.split(b'\n') if not l.startswith(b'>')).upper()
    if not seq:
        return ''
    return 'dna' if sum(seq.count(c) for c in (b'A', b'C', b'G', b'T', b'U', b'N')) > 0.85 * len(seq) else 'protein'


def load_result(folder):
    """the final short_summary JSON plus the per-BUSCO table"""
    found = glob.glob(os.path.join(glob.escape(folder), 'short_summary.specific.*.json'))
    if not found:
        return None
    path = max(found, key=os.path.getmtime)
    try:
        with open(path, encoding='utf-8') as f:
            res = json.load(f)
        r = res['results']
        for k in ('Single copy BUSCOs', 'Multi copy BUSCOs', 'Fragmented BUSCOs', 'Missing BUSCOs', 'n_markers'):
            int(r[k])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    res['folder'] = folder
    res['table'] = os.path.join(folder, 'run_' + res['lineage_dataset']['name'], 'full_table.tsv')
    return res


def load_table(path):
    """[(id, status, sequence, start, end, strand, score, length, url, description)]; absent values are ''"""
    rows, cols = [], []
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.rstrip('\r\n')
                if line.startswith('# Busco id'):
                    cols = [c.strip() for c in line[1:].split('\t')]
                elif line and not line.startswith('#'):
                    v = dict(zip(cols, line.split('\t')))
                    rows.append(tuple(v.get(k, '') for k in (
                        'Busco id', 'Status', 'Sequence', 'Gene Start', 'Gene End', 'Strand', 'Score', 'Length',
                        'OrthoDB url', 'Description')))
    except OSError:
        pass
    return rows
