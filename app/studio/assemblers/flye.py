import json
import os
import re

from ..lang import T
from .base import ROOT, Assembler, Field, InputError, fasta_stats, python_exe
from .nextdenovo import SIZE

# value -> option of Flye. 'ont', 'clr', 'clr-rs' and 'hifi' are the names that the other tools use
READ_OPTION = {'ont': '--nano-hq', 'ont-old': '--nano-raw', 'clr': '--pacbio-raw', 'clr-rs': '--pacbio-raw',
               'hifi': '--pacbio-hifi', 'ont-corr': '--nano-corr', 'clr-corr': '--pacbio-corr'}
EXT = re.compile(r'\.(fasta|fa|fastq|fq)(\.gz)?$')
OUTPUTS = ('00-assembly', '10-consensus', '20-repeat', '30-contigger', '40-polishing', 'params.json', 'flye.log',
           'assembly.fasta', 'assembly_info.txt', 'assembly_graph.gfa', 'assembly_graph.gv')
# log message -> how far its stage is
STEPS = (('Filling index', 'assembly', 1, 5), ('Extending reads', 'assembly', 2, 5), ('Generating sequence', 'assembly', 3, 5),
         ('Filtering contained disjointigs', 'assembly', 4, 5), ('Computing consensus', 'consensus', 1, 2),
         ('Building repeat graph', 'repeat', 1, 4), ('Aligning reads to the graph', 'repeat', 2, 4),
         ('Simplifying the graph', 'repeat', 3, 4))


class Flye(Assembler):
    id = 'flye'
    name = 'Flye'
    available = True
    work = OUTPUTS

    def __init__(self):
        self.log_path = ''

    @property
    def summary(self):
        return T('반복 서열을 반복 그래프로 풀어 조립하고, 마지막에 결과를 다듬습니다. ONT, PacBio CLR/RS, HiFi와 메타게놈을 지원합니다. '
                 '교정하지 않은 CLR/RS와 구형 ONT 리드는 작은 게놈도 메모리가 3~5 GB 필요합니다.',
                 'Resolves repeats with a repeat graph and polishes the result at the end. Supports ONT, PacBio CLR/RS, HiFi and '
                 'metagenomes. Uncorrected CLR/RS and older ONT reads need 3 to 5 GB of memory even for a small genome.')

    @property
    def stages(self):
        return (
            ('configure', T('리드 확인', 'Check reads')),
            ('assembly', T('초기 조립', 'Draft assembly')),
            ('consensus', T('초기 서열 교정', 'Correct draft')),
            ('repeat', T('반복 그래프 분석', 'Analyze repeat graph')),
            ('contigger', T('컨티그 생성', 'Create contigs')),
            ('polishing', T('컨티그 다듬기', 'Polish contigs')),
            ('finalize', T('결과 정리', 'Finish results')))

    def fields(self):
        return [
            Field('read_type', T('리드 종류', 'Read type'), 'choice', 'ont', (
                ('ont', T('Oxford Nanopore, 최신 (R10 / Q20, 오류 5% 미만)', 'Nanopore, recent (R10 / Q20, error < 5%)')),
                ('ont-old', T('Oxford Nanopore, 구형 (R9, 오류 5% 이상)', 'Nanopore, older (R9, error 5% or more)')),
                ('clr', 'PacBio CLR (Sequel)'), ('clr-rs', 'PacBio RS / RS II (CLR)'), ('hifi', 'PacBio HiFi / CCS'),
                ('ont-corr', T('교정한 ONT 리드', 'Corrected ONT reads')),
                ('clr-corr', T('교정한 PacBio CLR/RS 리드', 'Corrected PacBio CLR/RS reads')))),
            Field('genome_size', T('예상 게놈 크기', 'Expected genome size'),
                  tip=T('선택 사항입니다. 예: 4.6m, 500m, 1.2g', 'Optional. Examples: 4.6m, 500m, 1.2g')),
            Field('meta', T('메타게놈 (여러 생물이 섞인 시료)', 'Metagenome (sample with several organisms)'), 'bool', False),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True,
                  tip=T('메모리가 부족하면 줄이세요.', 'Lower this if memory runs short.')),
            Field('asm_coverage', T('초기 조립에 쓸 커버리지', 'Coverage for the draft assembly'), advanced=True,
                  tip=T('큰 게놈에서 메모리를 줄입니다. 가장 긴 리드부터 이만큼만 씁니다. 보통 40이면 충분하고, 예상 게놈 크기가 필요합니다.',
                        'Saves memory with large genomes: only the longest reads up to this coverage are used. '
                        '40 is usually enough. Needs the expected genome size.')),
            Field('iterations', T('다듬기 반복 횟수', 'Polishing iterations'), default='1', advanced=True,
                  tip=T('0~10. 0이면 다듬지 않습니다.', '0 to 10. 0 means no polishing.')),
            Field('min_overlap', T('최소 겹침 길이', 'Minimum overlap'), advanced=True,
                  tip=T('1000~10000. 비워 두면 리드 길이에 맞춰 정합니다.', '1000 to 10000. If empty, it is chosen from the read lengths.')),
            Field('read_error', T('리드 오류율', 'Read error rate'), advanced=True,
                  tip=T('예: 0.03. 최신 ONT, HiFi, 교정한 리드에서만 쓸 수 있습니다. 컨티그가 나오지 않으면 조금 높여 보세요.',
                        'Example: 0.03. Only for recent ONT, HiFi and corrected reads. '
                        'If there are no contigs, try a slightly higher value.')),
            Field('keep_haplotypes', T('일배체형을 합치지 않기', 'Keep haplotypes separate'), 'bool', False, advanced=True),
            Field('scaffold', T('그래프로 스캐폴드 만들기', 'Build scaffolds from the graph'), 'bool', False, advanced=True),
            Field('deterministic', T('실행할 때마다 같은 결과 내기 (초기 조립이 느려짐)',
                                     'Same result in every run (slower draft assembly)'), 'bool', False, advanced=True),
            Field('extra_params', T('추가 설정값', 'Additional parameters'), advanced=True,
                  tip=T('Flye --extra-params 형식: 이름=값,이름=값', 'Format of Flye --extra-params: name=value,name=value')),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(max(1, min(128, cpus)))}

    def example(self):
        reads = os.path.join(ROOT, 'examples', 'flye', 'ecoli_500kb_reads_hifi.fastq.gz')
        return ([reads], {'read_type': 'clr-corr', 'genome_size': '500k', 'min_overlap': '1000'}) if os.path.exists(reads) else None

    def prepare(self, files, values, outdir, restart):
        v = {k: (x.strip() if isinstance(x, str) else x) for k, x in values.items()}
        size = re.sub(r'\s|[bB]$', '', v['genome_size'])
        if size and not SIZE.match(size):
            raise InputError(T('예상 게놈 크기를 확인해 주세요. 예: 4.6m, 500m, 1.2g',
                               'Check the expected genome size. Examples: 4.6m, 500m, 1.2g'))
        for key, label, low, high, optional in (
                ('threads', T('스레드 수', 'Threads'), 1, 128, False),
                ('iterations', T('다듬기 반복 횟수', 'Polishing iterations'), 0, 10, False),
                ('min_overlap', T('최소 겹침 길이', 'Minimum overlap'), 1000, 10000, True),
                ('asm_coverage', T('초기 조립에 쓸 커버리지', 'Coverage for the draft assembly'), 1, 100000, True)):
            if optional and not v[key]:
                continue
            if not re.fullmatch(r'[0-9]{1,6}', v[key]) or not low <= int(v[key]) <= high:
                raise InputError(T(f'{label}에는 {low}~{high} 사이의 정수를 입력해 주세요.',
                                   f'{label}: enter a whole number from {low} to {high}.'))
        if v['asm_coverage'] and not size:
            raise InputError(T('초기 조립에 쓸 커버리지를 정하려면 예상 게놈 크기가 필요합니다.',
                               'The coverage for the draft assembly needs the expected genome size.'))
        if v['asm_coverage'] and v['meta']:
            raise InputError(T('메타게놈에서는 초기 조립에 쓸 커버리지를 정할 수 없습니다.',
                               'The coverage for the draft assembly cannot be set for a metagenome.'))
        option = READ_OPTION[v['read_type']]
        if v['read_error']:
            if option.endswith('-raw'):
                raise InputError(T('리드 오류율은 최신 ONT, HiFi, 교정한 리드에서만 정할 수 있습니다.',
                                   'The read error rate can only be set for recent ONT, HiFi and corrected reads.'))
            if not re.fullmatch(r'0?\.\d+', v['read_error']):
                raise InputError(T('리드 오류율은 0과 1 사이의 소수로 입력해 주세요. 예: 0.03',
                                   'Enter the read error rate as a decimal between 0 and 1. Example: 0.03'))
        if v['extra_params'] and not re.fullmatch(r'\w+=[\w.+-]+(,\w+=[\w.+-]+)*', v['extra_params']):
            raise InputError(T('추가 설정값은 이름=값,이름=값 형식으로 입력해 주세요.', 'Enter the additional parameters as name=value,name=value.'))
        bad = [f for f in files if not EXT.search(f)]
        if bad:
            raise InputError(T('Flye는 이름이 소문자 .fasta .fa .fastq .fq (.gz 가능)로 끝나는 파일만 읽습니다. '
                               '파일 이름을 바꿔 주세요:\n',
                               'Flye only reads files whose names end in lower-case .fasta .fa .fastq .fq (.gz allowed). '
                               'Please rename:\n') + '\n'.join(bad[:5]))
        script = os.path.join(self.engine_dir(), 'run_flye.py')
        if not os.path.exists(script):
            raise InputError(T('Flye 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n',
                               'The Flye engine was not found. Make sure that the ZIP file was unpacked completely.\n') + script)

        argv = [python_exe(), '-X', 'utf8', '-u', script, option, *files, '-o', outdir, '-t', v['threads'],
                '-i', v['iterations']]
        for key, opt, value in (('genome_size', '-g', size), ('min_overlap', '-m', v['min_overlap']),
                                ('asm_coverage', '--asm-coverage', v['asm_coverage']),
                                ('read_error', '--read-error', v['read_error']),
                                ('extra_params', '--extra-params', v['extra_params'])):
            if value:
                argv += [opt, value]
        for key in ('meta', 'keep_haplotypes', 'scaffold', 'deterministic'):
            if v[key]:
                argv.append('--' + key.replace('_', '-'))

        if restart:
            self.set_aside(outdir)
        elif self.can_resume(outdir):
            argv.append('--resume')
        self.log_path = os.path.join(outdir, 'flye.log')
        return argv

    @staticmethod
    def can_resume(outdir):
        try:
            with open(os.path.join(outdir, 'params.json'), encoding='utf-8') as f:
                return json.load(f)['stage_name'] not in ('', 'configure')
        except (OSError, ValueError, KeyError, TypeError):
            return False

    @staticmethod
    def set_aside(outdir):
        """keep the files of the earlier run in previous_run_N/"""
        found = [n for n in OUTPUTS if os.path.exists(os.path.join(outdir, n))]
        if not found:
            return
        n = 1
        while os.path.exists(os.path.join(outdir, f'previous_run_{n}')):
            n += 1
        old = os.path.join(outdir, f'previous_run_{n}')
        os.mkdir(old)
        for name in found:
            os.rename(os.path.join(outdir, name), os.path.join(old, name))

    def parse(self, line):
        m = re.search(r'INFO: >>>STAGE: (\w+)$', line)
        if m:
            return 'stage', m[1], 0, 1
        m = re.search(r'INFO: <<<DONE: (\w+)$', line)
        if m:
            return 'stage', m[1], 1, 1
        m = re.search(r'INFO: Polishing genome \((\d+)/(\d+)\)$', line)
        if m:
            return 'stage', 'polishing', int(m[1]) - 1, int(m[2])
        m = re.search(r'ERROR: Error running minimap2, .* for details: (.+)$', line)
        if m:
            return 'error_log', m[1]
        if line.endswith('ERROR: Pipeline aborted'):
            return 'error_log', self.log_path
        for text, stage, done, total in STEPS:
            if line.endswith('INFO: ' + text):
                return 'stage', stage, done, total
        return None

    def result(self, outdir):
        path = os.path.join(outdir, 'assembly.fasta')
        if not os.path.exists(path):
            return None
        stats = fasta_stats(path)
        try:
            with open(os.path.join(outdir, 'assembly_info.txt'), encoding='utf-8') as f:
                rows = [l.rstrip('\n').split('\t') for l in f if not l.startswith('#')]
            length = sum(int(r[1]) for r in rows)
            stats += [(('평균 커버리지', 'Mean coverage'), f'{sum(int(r[1]) * int(r[2]) for r in rows) / max(1, length):.0f}x'),
                      (('원형 컨티그 수', 'Circular contigs'), f'{sum(r[3] == "Y" for r in rows):,}')]
        except (OSError, ValueError, IndexError):
            pass
        return path, stats
