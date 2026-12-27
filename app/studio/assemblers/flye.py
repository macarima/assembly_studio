import json
import os
import re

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
    summary = ('반복 서열을 반복 그래프로 풀어 조립하고, 마지막에 결과를 다듬습니다. ONT, PacBio CLR/RS, HiFi와 메타게놈을 지원합니다. '
               '교정하지 않은 CLR/RS와 구형 ONT 리드는 작은 게놈도 메모리가 3~5 GB 필요합니다.')
    available = True
    stages = (
        ('configure', '리드 확인'), ('assembly', '초기 조립'), ('consensus', '초기 서열 교정'), ('repeat', '반복 그래프 분석'),
        ('contigger', '컨티그 생성'), ('polishing', '컨티그 다듬기'), ('finalize', '결과 정리'))

    def __init__(self):
        self.log_path = ''

    def fields(self):
        return [
            Field('read_type', '리드 종류', 'choice', 'ont', (
                ('ont', 'Oxford Nanopore, 최신 (R10 / Q20, 오류 5% 미만)'), ('ont-old', 'Oxford Nanopore, 구형 (R9, 오류 5% 이상)'),
                ('clr', 'PacBio CLR (Sequel)'), ('clr-rs', 'PacBio RS / RS II (CLR)'), ('hifi', 'PacBio HiFi / CCS'),
                ('ont-corr', '교정한 ONT 리드'), ('clr-corr', '교정한 PacBio CLR/RS 리드'))),
            Field('genome_size', '예상 게놈 크기', tip='선택 사항입니다. 예: 4.6m, 500m, 1.2g'),
            Field('meta', '메타게놈 (여러 생물이 섞인 시료)', 'bool', False),
            Field('threads', '스레드 수', default='4', resource=True, tip='메모리가 부족하면 줄이세요.'),
            Field('asm_coverage', '초기 조립에 쓸 커버리지', advanced=True,
                  tip='큰 게놈에서 메모리를 줄입니다. 가장 긴 리드부터 이만큼만 씁니다. 보통 40이면 충분하고, 예상 게놈 크기가 필요합니다.'),
            Field('iterations', '다듬기 반복 횟수', default='1', advanced=True, tip='0~10. 0이면 다듬지 않습니다.'),
            Field('min_overlap', '최소 겹침 길이', advanced=True, tip='1000~10000. 비워 두면 리드 길이에 맞춰 정합니다.'),
            Field('read_error', '리드 오류율', advanced=True,
                  tip='예: 0.03. 최신 ONT, HiFi, 교정한 리드에서만 쓸 수 있습니다. 컨티그가 나오지 않으면 조금 높여 보세요.'),
            Field('keep_haplotypes', '일배체형을 합치지 않기', 'bool', False, advanced=True),
            Field('scaffold', '그래프로 스캐폴드 만들기', 'bool', False, advanced=True),
            Field('deterministic', '실행할 때마다 같은 결과 내기 (초기 조립이 느려짐)', 'bool', False, advanced=True),
            Field('extra_params', '추가 설정값', advanced=True, tip='Flye --extra-params 형식: 이름=값,이름=값'),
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
            raise InputError('예상 게놈 크기를 확인해 주세요. 예: 4.6m, 500m, 1.2g')
        for key, label, low, high, optional in (
                ('threads', '스레드 수', 1, 128, False), ('iterations', '다듬기 반복 횟수', 0, 10, False),
                ('min_overlap', '최소 겹침 길이', 1000, 10000, True), ('asm_coverage', '초기 조립에 쓸 커버리지', 1, 100000, True)):
            if optional and not v[key]:
                continue
            if not re.fullmatch(r'[0-9]{1,6}', v[key]) or not low <= int(v[key]) <= high:
                raise InputError(f'{label}에는 {low}~{high} 사이의 정수를 입력해 주세요.')
        if v['asm_coverage'] and not size:
            raise InputError('초기 조립에 쓸 커버리지를 정하려면 예상 게놈 크기가 필요합니다.')
        if v['asm_coverage'] and v['meta']:
            raise InputError('메타게놈에서는 초기 조립에 쓸 커버리지를 정할 수 없습니다.')
        option = READ_OPTION[v['read_type']]
        if v['read_error']:
            if option.endswith('-raw'):
                raise InputError('리드 오류율은 최신 ONT, HiFi, 교정한 리드에서만 정할 수 있습니다.')
            if not re.fullmatch(r'0?\.\d+', v['read_error']):
                raise InputError('리드 오류율은 0과 1 사이의 소수로 입력해 주세요. 예: 0.03')
        if v['extra_params'] and not re.fullmatch(r'\w+=[\w.+-]+(,\w+=[\w.+-]+)*', v['extra_params']):
            raise InputError('추가 설정값은 이름=값,이름=값 형식으로 입력해 주세요.')
        bad = [f for f in files if not EXT.search(f)]
        if bad:
            raise InputError('Flye는 이름이 소문자 .fasta .fa .fastq .fq (.gz 가능)로 끝나는 파일만 읽습니다. '
                             '파일 이름을 바꿔 주세요:\n' + '\n'.join(bad[:5]))
        script = os.path.join(self.engine_dir(), 'run_flye.py')
        if not os.path.exists(script):
            raise InputError('Flye 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n' + script)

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
            stats += [('평균 커버리지', f'{sum(int(r[1]) * int(r[2]) for r in rows) / max(1, length):.0f}x'),
                      ('원형 컨티그 수', f'{sum(r[3] == "Y" for r in rows):,}')]
        except (OSError, ValueError, IndexError):
            pass
        return path, stats
