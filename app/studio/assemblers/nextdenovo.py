import os
import re

from ..lang import T
from .base import ROOT, Assembler, Field, InputError, fasta_stats, python_exe, whole
from .cfg import RESERVED, SIZE, CfgImport, extra_lines, extra_tip, is_yes, missing_note, most_common, numbers, take


def estimate_bases(files):
    """rough number of bases from the file sizes; only used to suggest resources"""
    total = 0
    for f in files:
        try:
            size = os.path.getsize(f)
        except OSError:
            continue
        name = f.lower()
        gz = name.endswith('.gz')
        fq = re.search(r'\.(fq|fastq)(\.gz)?$', name)
        total += size / ((1.0 if gz else 2.0) if fq else (0.3 if gz else 1.0))
    return total


class NextDenovo(Assembler):
    id = 'nextdenovo'
    name = 'NextDenovo'
    available = True
    work = '01_rundir',

    @property
    def summary(self):
        return T('리드 오류를 먼저 교정한 뒤 조립합니다. ONT, PacBio CLR/RS, HiFi 데이터를 지원합니다.',
                 'Corrects read errors first, then assembles. Supports ONT, PacBio CLR/RS and HiFi data.')

    @property
    def stages(self):
        return (
            ('db_stat', T('리드 통계', 'Read statistics')),
            ('db_split', T('리드 분할', 'Split reads')),
            ('raw_align', T('리드 간 정렬', 'Align raw reads')),
            ('sort_align', T('정렬 결과 정리', 'Sort alignments')),
            ('seed_cns', T('리드 교정', 'Correct reads')),
            ('cns_align', T('교정 리드 간 정렬', 'Align corrected reads')),
            ('ctg_graph', T('컨티그 구성', 'Build contigs')),
            ('ctg_align', T('컨티그에 리드 정렬', 'Align reads to contigs')),
            ('ctg_cns', T('컨티그 교정', 'Correct contigs')))

    def fields(self):
        return [
            Field('read_type', T('리드 종류', 'Read type'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR (Sequel)'), ('clr-rs', 'PacBio RS / RS II (CLR)'),
                ('hifi', 'PacBio HiFi / CCS'))),
            Field('genome_size', T('예상 게놈 크기', 'Expected genome size'),
                  tip=T('예: 4.6m, 500m, 1.2g', 'Examples: 4.6m, 500m, 1.2g')),
            Field('read_cutoff', T('최소 리드 길이', 'Minimum read length'), default='1k',
                  tip=T('이보다 짧은 리드는 쓰지 않습니다.', 'Shorter reads are not used.')),
            Field('parallel_jobs', T('동시에 실행할 작업 수', 'Parallel jobs'), default='1', resource=True,
                  tip=T('큰 게놈에서는 작업 하나가 메모리를 32~64 GB까지 씁니다. 메모리가 부족하면 줄이세요.',
                        'With a large genome, one job can use 32 to 64 GB of memory. Lower this if memory runs short.')),
            Field('threads', T('작업당 스레드 수', 'Threads per job'), default='4', resource=True),
            Field('sort_mem', T('정렬 단계 메모리 (GB)', 'Memory for sorting (GB)'), default='4', resource=True, advanced=True),
            Field('seed_depth', T('시드 깊이', 'Seed depth'), default='45', advanced=True,
                  tip=T('30~45를 권장합니다. HiFi에서 45로 두면 40을 씁니다.', '30 to 45 is recommended. For HiFi, 45 is taken as 40.')),
            Field('pa_correction', T('동시에 교정할 묶음 수', 'Parallel correction batches'), default='1', advanced=True,
                  tip=T('묶음마다 (전체 염기 수 ÷ 4) 바이트의 메모리가 필요합니다. 동시에 실행할 작업 수를 넘을 수 없습니다.',
                        'Each batch needs (total bases ÷ 4) bytes of memory. Cannot be more than the parallel jobs.')),
            Field('nextgraph_options', T('nextgraph 옵션', 'nextgraph options'), default='-a 1', advanced=True,
                  tip=T('조립 크기가 예상보다 작으면 -a 1 -q 10, 이형접합성이 높으면 -a 1 -A 를 시도해 보세요.',
                        'If the assembly is smaller than expected, try -a 1 -q 10; for high heterozygosity, try -a 1 -A.')),
            Field('extra_raw', T('minimap2 추가 옵션 (원본 리드)', 'Additional minimap2 options (raw reads)'), advanced=True),
            Field('extra_cns', T('minimap2 추가 옵션 (교정 리드)', 'Additional minimap2 options (corrected reads)'), advanced=True),
            Field('extra_correction', T('교정 추가 옵션', 'Additional correction options'), advanced=True,
                  tip=T('예: -fast (빠르지만 정확도가 조금 낮음), -dbuf (메모리 절약)',
                        'Examples: -fast (faster, slightly less accurate), -dbuf (saves memory)')),
            Field('cfg_extra', T('run.cfg 추가 항목', 'Additional run.cfg items'), 'lines', advanced=True,
                  tip=extra_tip('seed_cutoff = 10k')),
            Field('deltmp', T('끝난 단계의 중간 파일 지우기', 'Delete intermediate files of finished steps'), 'bool', True, advanced=True),
        ]

    def suggest(self, files, cpus, ram_gb):
        bases = estimate_bases(files)
        if bases < 5e9:
            jobs = max(1, min(4, cpus // 4, int(ram_gb // 8)))
        else:
            jobs = max(1, min(cpus // 4, int(ram_gb // 32)))  # a job can need 32 to 64 GB
        cache = bases * 1.2 / 4 / 1e9  # GB per correction batch
        pa = max(1, min(jobs, int(ram_gb * 0.6 / max(cache, 0.1))))
        sort = max(2, min(ram_gb * 0.6 / jobs, max(4, cache)))
        return {'parallel_jobs': str(jobs), 'threads': str(max(2, cpus // jobs)), 'pa_correction': str(pa),
                'sort_mem': str(int(sort))}

    def example(self):
        reads = os.path.join(ROOT, 'examples', 'nextdenovo', 'reads_test.fa.gz')
        return ([reads], {'read_type': 'clr', 'genome_size': '308161'}) if os.path.exists(reads) else None

    cfg_names = ('input_fofn', 'read_type', 'read_cutoff', 'seed_depth', 'seed_cutoff', 'pa_correction', 'sort_options',
                 'minimap2_options_raw', 'minimap2_options_cns', 'correction_options', 'nextgraph_options', 'ctg_cns_options')

    def from_cfg(self, cfg, base, fit):
        c = CfgImport(cfg, base)
        files = c.fofn('input_fofn')
        if c.lost:
            c.notes.append(missing_note(c.lost))
        c.field('read_type', 'read_type', lambda x: x in ('ont', 'clr', 'clr-rs', 'hifi', 'ccs'), lambda x: 'hifi' if x == 'ccs' else x)
        for key in ('genome_size', 'read_cutoff'):
            c.field(key, key, SIZE.match)
        c.field('seed_depth', 'seed_depth', str.isdigit)
        c.field('nextgraph_options', 'nextgraph_options', lambda x: True)
        c.field('deltmp', 'deltmp', lambda x: True, is_yes)
        for key in ('parallel_jobs', 'pa_correction'):
            if fit:
                c.pop(key)
            c.field(key, key, str.isdigit)

        # the form has one number of threads for all steps: lines with another number stay as they are
        fields = {'minimap2_options_raw': ('-t', 'extra_raw'), 'minimap2_options_cns': ('-t', 'extra_cns'),
                  'correction_options': ('-p', 'extra_correction'), 'sort_options': ('-t', None)}
        tokens = {k: c.cfg[k].split() for k in fields if k in c.cfg}
        threads = {k: take(tokens[k], fields[k][0]) for k in tokens}
        common = most_common(threads.values())
        if common and common.isdigit() and not fit:
            c.values['threads'] = common
        for k, rest in tokens.items():
            if not fit and threads[k] not in (None, common):
                continue
            if k != 'sort_options':
                c.values[fields[k][1]] = ' '.join(rest)
                c.pop(k)
                continue
            mem = take(rest, '-m')
            if fit:  # -k is chosen by the engine
                c.pop(k)
            elif mem and re.fullmatch(r'\d+[gG]', mem) and not rest:
                c.values['sort_mem'] = mem[:-1]
                c.pop(k)
        for key, usual in (('task', 'all'), ('input_type', 'raw')):
            if c.left.get(key) == usual:
                c.pop(key)
        if c.left.get('task') == 'correct':
            c.notes.append(T('task = correct 이므로 리드 교정까지만 실행하고 조립은 하지 않습니다.',
                             'Because of task = correct, the run stops after read correction and does not assemble.'))
        c.finish()
        return c.values, files, c.notes

    def demand(self, values):
        extra = values.get('cfg_extra', '')
        texts = [values.get(k, '') for k in ('extra_raw', 'extra_cns', 'extra_correction')] + [extra]
        jobs = whole(values.get('parallel_jobs')) or 1
        threads = max([whole(values.get('threads'))] + numbers('-t', *texts) + numbers('-p', *texts))
        mem = max([whole(values.get('sort_mem'))] + [int(x) for x in re.findall(r'sort_options.*\s-m\s+(\d+)[gG]', extra)])
        return jobs * threads, jobs * mem

    def prepare(self, files, values, outdir, restart):
        v = {k: (x.strip() if isinstance(x, str) else x) for k, x in values.items()}
        if not SIZE.match(v['genome_size']):
            raise InputError(T('예상 게놈 크기를 입력해 주세요. 예: 4.6m, 500m, 1.2g',
                               'Enter the expected genome size. Examples: 4.6m, 500m, 1.2g'))
        if not SIZE.match(v['read_cutoff']):
            raise InputError(T('최소 리드 길이를 확인해 주세요. 예: 1k', 'Check the minimum read length. Example: 1k'))
        for key, label, low in (('parallel_jobs', T('동시에 실행할 작업 수', 'Parallel jobs'), 1),
                                ('threads', T('작업당 스레드 수', 'Threads per job'), 2),
                                ('sort_mem', T('정렬 단계 메모리', 'Memory for sorting'), 1),
                                ('seed_depth', T('시드 깊이', 'Seed depth'), 1),
                                ('pa_correction', T('동시에 교정할 묶음 수', 'Parallel correction batches'), 1)):
            if not v[key].isdigit() or int(v[key]) < low:
                raise InputError(T(f'{label}에는 {low} 이상의 정수를 입력해 주세요.', f'{label}: enter a whole number of {low} or more.'))
        for f in files:
            if '\n' in f or f != f.strip():
                raise InputError(T('파일 이름 앞뒤에 공백이 있으면 읽을 수 없습니다:\n',
                                   'Files whose names start or end with a space cannot be read:\n') + f)
        bad = [c for c in ';#' if c in outdir]
        if bad:
            raise InputError(T('저장 폴더 경로에는 ; 와 # 을 쓸 수 없습니다.', 'The path of the output folder must not contain ; or #.'))

        extra = extra_lines(v['cfg_extra'], RESERVED + ('input_fofn',))
        if 'correction_options' in extra and '-p' not in extra['correction_options'].split():
            extra['correction_options'] += f' -p {v["threads"]}'  # the engine cannot do without it

        with open(os.path.join(outdir, 'input.fofn'), 'w', encoding='utf-8', newline='\n') as f:
            f.writelines(p.replace('\\', '/') + '\n' for p in files)
        t = v['threads']
        cfg = f'''[General]
job_type = local
job_prefix = nextDenovo
task = all
rewrite = {'no' if restart else 'yes'}
deltmp = {'yes' if v['deltmp'] else 'no'}
rerun = 1
parallel_jobs = {v['parallel_jobs']}
input_type = raw
read_type = {v['read_type']}
input_fofn = input.fofn
workdir = 01_rundir

[correct_option]
read_cutoff = {v['read_cutoff'].replace(' ', '')}
genome_size = {v['genome_size'].replace(' ', '')}
seed_depth = {v['seed_depth']}
pa_correction = {v['pa_correction']}
sort_options = -m {v['sort_mem']}g -t {t}
minimap2_options_raw = -t {t} {v['extra_raw']}
correction_options = -p {t} {v['extra_correction']}

[assemble_option]
minimap2_options_cns = -t {t} {v['extra_cns']}
nextgraph_options = {v['nextgraph_options'] or '-a 1'}
''' + ''.join(f'{k} = {x}\n' for k, x in extra.items())
        with open(os.path.join(outdir, 'run.cfg'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(cfg)
        script = os.path.join(self.engine_dir(), 'nextDenovo.py')
        if not os.path.exists(script):
            raise InputError(T('NextDenovo 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n',
                               'The NextDenovo engine was not found. Make sure that the ZIP file was unpacked completely.\n') + script)
        return [python_exe(), '-X', 'utf8', '-u', script, 'run.cfg']

    def parse(self, line):
        m = re.search(r' progress (\w+) (\d+)/(\d+)$', line)
        if m:
            return 'stage', m[1], int(m[2]), int(m[3])
        m = re.search(r' skip step: (\w+)$', line)
        if m:
            return 'stage', m[1], 1, 1
        m = re.search(r' ERROR\] \S+ \S+ (.*\.sh\.e)$', line)
        if m:
            return 'error_log', m[1]
        return None

    def result(self, outdir):
        d = os.path.join(outdir, '01_rundir', '03.ctg_graph')
        # the engine never overwrites: nd.asm.fasta, nd.asm.v1.fasta, ...
        try:
            found = [f for f in os.listdir(d) if re.fullmatch(r'nd\.asm(\.v\d+)?\.fasta', f)]
        except OSError:
            return None
        if not found:
            return None
        path = os.path.join(d, max(found, key=lambda f: os.path.getmtime(os.path.join(d, f))))
        return path, fasta_stats(path)
