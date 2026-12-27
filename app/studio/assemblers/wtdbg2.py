import json
import os
import re
import shlex

from ..lang import T
from .base import ROOT, Assembler, Field, InputError, fasta_stats, python_exe, whole
from .nextdenovo import SIZE, estimate_bases

PRESET = {'ont': 'ont', 'clr': 'sq', 'clr-rs': 'rs', 'hifi': 'ccs'}


def split_options(text, label):
    try:
        return shlex.split(text)
    except ValueError:
        raise InputError(T(f'{label}의 따옴표를 확인해 주세요.', f'Check the quotation marks in: {label}')) from None


class Wtdbg2(Assembler):
    id = 'wtdbg2'
    name = 'wtdbg2'
    available = True

    @property
    def summary(self):
        return T('리드를 교정하지 않고 바로 조립해 빠릅니다. ONT, PacBio CLR/RS, HiFi 데이터를 지원합니다.',
                 'Fast: assembles the reads without correcting them first. Supports ONT, PacBio CLR/RS and HiFi data.')

    @property
    def stages(self):
        return (
            ('index', T('리드 읽기와 색인', 'Read and index reads')),
            ('align', T('리드 간 정렬', 'Align reads')),
            ('graph', T('그래프와 컨티그 구성', 'Build graph and contigs')),
            ('cns', T('합의 서열 작성', 'Build consensus')),
            ('map', T('컨티그에 리드 정렬', 'Align reads to contigs')),
            ('polish', T('합의 서열 다듬기', 'Polish consensus')))

    def fields(self):
        return [
            Field('read_type', T('리드 종류', 'Read type'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR (Sequel)'), ('clr-rs', 'PacBio RS / RS II (CLR)'),
                ('hifi', 'PacBio HiFi / CCS'))),
            Field('genome_size', T('예상 게놈 크기', 'Expected genome size'),
                  tip=T('예: 4.6m, 500m, 1.2g', 'Examples: 4.6m, 500m, 1.2g')),
            Field('polish', T('리드를 다시 정렬해 한 번 다듬기 (권장)', 'Realign the reads and polish once (recommended)'), 'bool', True),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('min_len', T('최소 리드 길이 (bp)', 'Minimum read length (bp)'), advanced=True,
                  tip=T('비워 두면 리드 종류에 맞는 기본값을 씁니다. (ONT와 CLR은 5000, HiFi는 제한 없음)',
                        'If empty, the default for the read type is used (5000 for ONT and CLR, no limit for HiFi).')),
            Field('depth', T('사용할 깊이', 'Depth to use'), default='50', advanced=True,
                  tip=T('긴 리드부터 이 깊이만큼만 골라 씁니다.', 'Only the longest reads up to this depth are used.')),
            Field('edge_min', T('연결에 필요한 최소 리드 수', 'Minimum reads per connection'), advanced=True,
                  tip=T('비워 두면 자동으로 정합니다. 깊이가 낮으면 2, 매우 높으면 4를 시도해 보세요.',
                        'Chosen automatically if empty. Try 2 for low depth, 4 for very high depth.')),
            Field('sort_mem', T('정렬 결과를 정리할 메모리 (GB)',
                                'Memory for sorting alignments (GB)'), default='4', resource=True, advanced=True),
            Field('extra_asm', T('wtdbg2 추가 옵션', 'Additional wtdbg2 options'), advanced=True,
                  tip=T('예: --kbm-parts 4 (색인을 나눠 만들어 메모리를 아낌), -S 4',
                        'Examples: --kbm-parts 4 (builds the index in parts to save memory), -S 4')),
            Field('extra_cns', T('wtpoa-cns 추가 옵션', 'Additional wtpoa-cns options'), advanced=True),
            Field('deltmp', T('끝나면 중간 파일 지우기', 'Delete intermediate files at the end'), 'bool', True, advanced=True),
        ]

    def suggest(self, files, cpus, ram_gb):
        big = estimate_bases(files) > 5e9
        return {'threads': str(cpus), 'sort_mem': str(max(1, int(min(16 if big else 4, ram_gb / 4))))}

    def demand(self, values):
        return whole(values.get('threads')), whole(values.get('sort_mem'))

    def example(self):
        for d in ('wtdbg2', 'nextdenovo'):  # the same reads serve both
            reads = os.path.join(ROOT, 'examples', d, 'reads_test.fa.gz')
            if os.path.exists(reads):
                return [reads], {'read_type': 'clr-rs', 'genome_size': '308161'}
        return None

    def prepare(self, files, values, outdir, restart):
        v = {k: (x.strip() if isinstance(x, str) else x) for k, x in values.items()}
        if not SIZE.match(v['genome_size']):
            raise InputError(T('예상 게놈 크기를 입력해 주세요. 예: 4.6m, 500m, 1.2g',
                               'Enter the expected genome size. Examples: 4.6m, 500m, 1.2g'))
        for key, label, empty in (('threads', T('스레드 수', 'Threads'), False),
                                  ('min_len', T('최소 리드 길이', 'Minimum read length'), True),
                                  ('depth', T('사용할 깊이', 'Depth to use'), False),
                                  ('edge_min', T('연결에 필요한 최소 리드 수', 'Minimum reads per connection'), True),
                                  ('sort_mem', T('정렬 결과를 정리할 메모리', 'Memory for sorting alignments'), False)):
            if not (empty and not v[key]) and not (v[key].isdigit() and int(v[key]) > 0):
                raise InputError(T(f'{label}에는 1 이상의 정수를 입력해 주세요.', f'{label}: enter a whole number of 1 or more.'))
        opts = ['-X', v['depth']]
        if v['min_len']:
            opts += ['-L', v['min_len']]
        if v['edge_min']:
            opts += ['-e', v['edge_min']]
        cfg = {
            'reads': files, 'preset': PRESET[v['read_type']],
            'genome_size': re.sub(r'[\sbB]', '', v['genome_size']), 'threads': int(v['threads']), 'polish': v['polish'],
            'sort_mem_gb': int(v['sort_mem']),
            'wtdbg2_args': opts + split_options(v['extra_asm'], T('wtdbg2 추가 옵션', 'Additional wtdbg2 options')),
            'consensus_args': split_options(v['extra_cns'], T('wtpoa-cns 추가 옵션', 'Additional wtpoa-cns options')),
            'deltmp': v['deltmp'], 'restart': restart}
        script = os.path.join(self.engine_dir(), 'wtdbg2_run.py')
        if not os.path.exists(script):
            raise InputError(T('wtdbg2 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n',
                               'The wtdbg2 engine was not found. Make sure that the ZIP file was unpacked completely.\n') + script)
        with open(os.path.join(outdir, 'run.json'), 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        return [python_exe(), '-X', 'utf8', '-u', script, 'run.json']

    def parse(self, line):
        m = re.search(r'\] progress (\w+) (\d+)/(\d+)$', line)
        if m:
            return 'stage', m[1], int(m[2]), int(m[3])
        m = re.search(r'\] error log: (.+)$', line)
        if m:
            return 'error_log', m[1]
        return None

    def result(self, outdir):
        d = os.path.join(outdir, 'wtdbg2_out')
        for name in ('asm.cns.fa', 'asm.raw.fa'):  # polished, not polished
            path = os.path.join(d, name)
            if os.path.exists(path):
                return path, fasta_stats(path)
        return None
