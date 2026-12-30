"""ODB lineage datasets: the list on the BUSCO server, downloads and the local folder."""
import csv
import hashlib
import os
import re
import shutil
import sys
import tarfile
import threading

from PySide6.QtCore import QThread, Signal

from ..assemblers.base import ROOT
from ..lang import T

sys.path.append(os.path.join(ROOT, 'engines', 'busco', 'pylib'))
import requests  # noqa: E402  part of BUSCO's own Python packages

# BUSCO's own server, and the BUSCO group's public copy on Amazon S3 (registered on AWS as 'BUSCO')
URLS = ['https://busco-data.ezlab.org/v5/data/', 'https://busco-data.s3.amazonaws.com/']
if os.environ.get('BUSCO_DATA_URL'):
    URLS = [os.environ['BUSCO_DATA_URL']]
VERSIONS = 'file_versions.tsv'
NAME = re.compile(r'^[A-Za-z0-9._-]+_odb\d+(\.\d+)?$')
ARCHIVE = re.compile(r'^[A-Za-z0-9._-]+_odb\d+.*\.(tar\.gz|tgz|tar)$', re.I)
ARCHIVE_NAME = re.compile(r'^([A-Za-z0-9_-]+?_odb\d+(?:\.\d+(?!\d*-))?)', re.I)
DOMAINS = {'eukaryota': ('진핵생물', 'Eukaryotes'), 'prokaryota': ('원핵생물', 'Prokaryotes'), 'viruses': ('바이러스', 'Viruses')}
CANCELLED = '취소함', 'Cancelled'
KOREAN = {
    'eukaryota': '진핵생물 전체', 'bacteria': '세균 전체', 'archaea': '고세균 전체', 'fungi': '균류', 'metazoa': '동물',
    'viridiplantae': '녹색식물', 'embryophyta': '육상식물', 'eudicots': '진정쌍떡잎식물', 'eudicotyledons': '진정쌍떡잎식물',
    'liliopsida': '외떡잎식물', 'poales': '벼목', 'fabales': '콩목', 'brassicales': '십자화목(배추 등)', 'solanales': '가지목',
    'chlorophyta': '녹조식물', 'vertebrata': '척추동물', 'mammalia': '포유류', 'primates': '영장류', 'glires': '설치류·토끼류',
    'aves': '조류(새)', 'passeriformes': '참새목', 'sauropsida': '파충류·조류', 'tetrapoda': '사지동물', 'actinopterygii': '조기어류',
    'cyprinodontiformes': '송사리목', 'carnivora': '식육목', 'cetartiodactyla': '우제류·고래류', 'laurasiatheria': '로라시아상목',
    'euarchontoglires': '영장상목', 'eutheria': '태반류', 'arthropoda': '절지동물', 'insecta': '곤충', 'endopterygota': '완전변태 곤충',
    'diptera': '파리목', 'lepidoptera': '나비목', 'hymenoptera': '벌목', 'hemiptera': '노린재목', 'coleoptera': '딱정벌레목',
    'arachnida': '거미강', 'nematoda': '선충', 'mollusca': '연체동물', 'ascomycota': '자낭균', 'basidiomycota': '담자균',
    'agaricales': '주름버섯목', 'agaricomycetes': '주름버섯강', 'polyporales': '구멍장이버섯목', 'boletales': '그물버섯목',
    'saccharomycetes': '효모강', 'saccharomycetaceae': '효모과', 'eurotiomycetes': '유로티움강(누룩곰팡이 등)', 'eurotiales': '유로티움목',
    'dothideomycetes': '좌낭균강', 'sordariomycetes': '동충하초강', 'hypocreales': '동충하초목', 'mucoromycota': '털곰팡이문',
    'microsporidia': '미포자충', 'alveolata': '피하낭류', 'apicomplexa': '정단복합체충', 'plasmodium': '말라리아원충', 'stramenopiles': '부등편모류',
    'oomycota': '난균', 'euglenozoa': '유글레나류', 'enterobacterales': '장내세균목', 'enterobacteriaceae': '장내세균과',
    'lactobacillales': '유산균목', 'lactobacillaceae': '유산균과', 'bacilli': '바실루스강', 'bacillales': '바실루스목',
    'pseudomonadales': '슈도모나스목', 'pseudomonadota': '슈도모나스문', 'proteobacteria': '프로테오박테리아',
    'gammaproteobacteria': '감마프로테오박테리아', 'alphaproteobacteria': '알파프로테오박테리아', 'betaproteobacteria': '베타프로테오박테리아',
    'actinobacteria': '방선균', 'actinomycetota': '방선균문', 'streptomycetales': '스트렙토미세스목', 'cyanobacteria': '남세균',
    'cyanobacteriota': '남세균문', 'firmicutes': '후벽균', 'bacillota': '바실루스문', 'bacteroidetes': '의간균', 'clostridia': '클로스트리듐강',
    'mollicutes': '몰리큐트강', 'mycoplasmatales': '마이코플라스마목'}


def domain(name):
    """key of DOMAINS; the server's list writes them in another way than the datasets"""
    name = name.lower()
    return 'viruses' if name == 'virus' else name


def domain_label(key):
    return T(*DOMAINS[key]) if key in DOMAINS else key


def korean(name):
    return KOREAN.get(name.rsplit('_odb', 1)[0], '')


def odb(name):
    return 'odb' + name.rsplit('_odb', 1)[1] if '_odb' in name else ''


def read_cfg(folder):
    out = {}
    try:
        with open(os.path.join(folder, 'dataset.cfg'), encoding='utf-8', errors='replace') as f:
            for line in f:
                k, sep, v = line.strip().partition('=')
                if sep:
                    out[k] = v
    except OSError:
        pass
    return out


def installed(root, folders=()):
    """{name: dataset.cfg + '_path'} of the usable datasets in the download folder and in the user's own folders"""
    base = os.path.join(root, 'lineages')
    out = {}
    try:
        names = sorted(os.listdir(base))
    except OSError:
        names = []
    for n in names:
        cfg = read_cfg(os.path.join(base, n)) if NAME.match(n) else {}
        if cfg.get('domain'):
            out[n] = dict(cfg, _path=os.path.join(base, n))
    for f in folders:
        for path, cfg in scan(f)[0]:
            n = os.path.basename(path)
            if NAME.match(n) and (n not in out or cfg.get('creation_date', '') > out[n].get('creation_date', '')):
                out[n] = dict(cfg, _path=path, _own=True)
    return out


def scan(folder, depth=3):
    """(unpacked datasets as [(path, dataset.cfg)], dataset archives) in a folder chosen by the user"""
    cfg = read_cfg(folder)
    if cfg.get('domain') and os.path.isdir(os.path.join(folder, 'hmms')):
        return [(folder, cfg)], []
    found, archives = [], []
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name)
    except OSError:
        return found, archives
    for e in entries:
        try:
            if e.is_dir():
                if depth and not e.name.startswith(('.', 'run_')):
                    a, b = scan(e.path, depth - 1)
                    found += a
                    archives += b
            elif ARCHIVE.match(e.name):
                archives.append(e.path)
        except OSError:
            pass
    return found, archives


def parse_versions(path):
    """rows of the server's list that are lineage datasets: [{name, date, md5, domain}]"""
    out = []
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.reader(f, delimiter='\t'):
            if len(row) >= 5 and row[4].strip() == 'lineages' and NAME.match(row[0]):
                out.append({'name': row[0], 'date': row[1], 'md5': row[2], 'domain': row[3]})
    return out


class Cancelled(Exception):
    pass


class DataError(Exception):
    """args: the text in Korean and in English"""


def fetch(rel, dest, progress=None, cancel=None):
    """download from the first server that answers"""
    error = None
    for base in list(URLS):
        try:
            with requests.get(base + rel, stream=True, timeout=(8, 60)) as r:
                r.raise_for_status()
                total, done = int(r.headers.get('content-length') or 0), 0
                with open(dest, 'wb') as f:
                    for chunk in r.iter_content(1 << 18):
                        if cancel and cancel.is_set():
                            raise Cancelled()
                        f.write(chunk)
                        done += len(chunk)
                        if progress:
                            progress(done, total)
                if total and done != total and not r.headers.get('content-encoding'):
                    raise requests.ConnectionError('the download broke off')
                if URLS[0] != base:  # do not wait for a silent server again
                    URLS.remove(base)
                    URLS.insert(0, base)
                return
        except requests.RequestException as e:
            error = e
    raise error


def copy_in(folder, root, cancel=None):
    """copy an unpacked dataset whose folder was renamed; BUSCO needs the original name"""
    name = read_cfg(folder).get('name', '')
    if not NAME.match(name):
        raise DataError(f'데이터셋 폴더 이름이 원래 이름(예: bacteria_odb12.2)과 다릅니다: {folder}',
                        f'The folder does not have the original name of its dataset (such as bacteria_odb12.2): {folder}')
    base = os.path.join(root, 'lineages')
    target, tmp = os.path.join(base, name), os.path.join(base, f'.copy-{os.getpid()}')
    if os.path.exists(target):
        return name
    os.makedirs(base, exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        shutil.copytree(folder, tmp, copy_function=shutil.copyfile)
        os.rename(tmp, target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return name


def unpack(archive, root, cancel=None):
    """unpack one dataset archive; the finished folder appears in one step, so a stop never leaves half a dataset"""
    base = os.path.join(root, 'lineages')
    os.makedirs(base, exist_ok=True)
    tmp = os.path.join(base, f'.unpack-{os.getpid()}-{threading.get_ident()}')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    try:
        with tarfile.open(archive, 'r|*') as tar:
            for m in tar:
                if cancel and cancel.is_set():
                    raise Cancelled()
                tar.extract(m, tmp, filter='data')
        found = [n for n in os.listdir(tmp) if NAME.match(n) and read_cfg(os.path.join(tmp, n)).get('domain')]
        if len(found) != 1:
            raise DataError('BUSCO 데이터셋 압축 파일이 아닙니다.', 'This is not an archive of a BUSCO dataset.')
        name = found[0]
        target, old = os.path.join(base, name), None
        if os.path.exists(target):
            old = os.path.join(tmp, 'old')
            os.rename(target, old)
        try:
            os.rename(os.path.join(tmp, name), target)
        except OSError:
            if old:
                os.rename(old, target)
            raise
        return name
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class ListLoader(QThread):
    done = Signal(object, str)  # rows or None, error

    def __init__(self, root, online=True):
        super().__init__()
        self.root, self.online = root, online

    def run(self):
        path, error = os.path.join(self.root, VERSIONS), ''
        if self.online:
            try:
                os.makedirs(self.root, exist_ok=True)
                fetch(VERSIONS, path + '.part')
                if not parse_versions(path + '.part'):
                    raise ValueError('not a list of datasets')
                os.replace(path + '.part', path)
            except (requests.RequestException, OSError, ValueError) as e:
                error = str(e)
        try:
            rows = parse_versions(path)
        except (OSError, ValueError):
            rows = None
        self.done.emit(rows, error)


COPYING, UNPACKING, LOADING = ('복사하는 중', 'copying'), ('압축 푸는 중', 'unpacking'), ('받는 중', 'downloading')


class Downloader(QThread):
    """downloads datasets one after another"""
    progress = Signal(str, object, object, object)  # name, (Korean, English) phase, done, total
    one_done = Signal(str, object)  # name, (Korean, English) error or None

    def __init__(self, root, rows, archives=()):
        super().__init__()
        self.root, self.rows, self.archives = root, rows, archives
        self.cancel = threading.Event()

    def run(self):
        for r in self.rows:
            if self.cancel.is_set():
                self.one_done.emit(r['name'], CANCELLED)
                continue
            self.one_done.emit(r['name'], self.guard(self.get, r))
        for a in self.archives:
            self.progress.emit(os.path.basename(a), COPYING if os.path.isdir(a) else UNPACKING, 0, 0)
            self.one_done.emit(os.path.basename(a), self.guard(copy_in if os.path.isdir(a) else unpack, a, self.root, self.cancel))

    def guard(self, fn, *args):
        try:
            fn(*args)
            return None
        except Cancelled:
            return CANCELLED
        except requests.RequestException as e:
            return f'서버에 연결하지 못했습니다. ({type(e).__name__})', f'Could not reach the server. ({type(e).__name__})'
        except OSError as e:
            full = e.errno == 28 or getattr(e, 'winerror', 0) == 112
            return ('디스크 공간이 부족합니다.', 'The disk is full.') if full else (str(e), str(e))
        except DataError as e:
            return e.args
        except (ValueError, tarfile.TarError) as e:
            return str(e), str(e)

    def get(self, r):
        folder = os.path.join(self.root, 'lineages')
        os.makedirs(folder, exist_ok=True)
        part = os.path.join(folder, f'{r["name"]}.tar.gz.part')
        try:
            fetch(f'lineages/{r["name"]}.{r["date"]}.tar.gz', part,
                  lambda d, t: self.progress.emit(r['name'], LOADING, d, t), self.cancel)
            md5 = hashlib.md5()
            with open(part, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    md5.update(chunk)
            if md5.hexdigest() != r['md5']:
                raise DataError('받은 파일이 손상되었습니다. 다시 받아 주세요.', 'The downloaded file is damaged. Please download it again.')
            self.progress.emit(r['name'], UNPACKING, 0, 0)
            unpack(part, self.root, self.cancel)
        finally:
            if os.path.exists(part):
                os.remove(part)
