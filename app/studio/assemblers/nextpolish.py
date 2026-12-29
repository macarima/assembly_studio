import gzip
import os
import re

from ..lang import T
from .base import ROOT, Assembler, Field, InputError, fasta_stats, python_exe, whole
from .cfg import RESERVED, SIZE, CfgImport, extra_lines, extra_tip, is_yes, missing_note, most_common, numbers, take
from .nextdenovo import estimate_bases

FILE_NAMES = ('genome', 'sgs_fofn', 'lgs_fofn', 'hifi_fofn')
TASKS = {'all': '561234', 'default': '5612', 'best': '55661212'}
MATE = re.compile(r'(^|[._-])(R?)([12])(?=([._-]\d+)?(\.(clean|trimmed|paired|trim))?\.(fq|fastq|fa|fasta)(\.gz)?$)', re.I)


def head(path):
    """first character of a sequence file: '>' FASTA, '@' FASTQ"""
    try:
        with open(path, 'rb') as f:
            gz = f.read(2) == b'\x1f\x8b'
        with (gzip.open if gz else open)(path, 'rb') as f:
            return f.read(1).decode('latin-1')
    except (OSError, EOFError):
        return ''


def pair_up(files):
    """-> [R1, R2, R1, R2, ...], or None if some file has no mate"""
    groups = {}
    for f in files:
        d, name = os.path.split(f)
        m = list(MATE.finditer(name))
        if not m:
            return None
        m = m[-1]
        groups.setdefault((d, name[:m.start(3)], name[m.end(3):]), {})[m[3]] = f
    if any(len(g) != 2 for g in groups.values()) or 2 * len(groups) != len(files):
        return None
    return [g[k] for g in groups.values() for k in '12']


class NextPolish(Assembler):
    id = 'nextpolish'
    name = 'NextPolish'
    available = True
    work = '01_rundir',
    section = 'polish'
    reads_optional = True
    assembly_field = 'genome'

    @property
    def summary(self):
        return T('조립 결과의 염기 오류를 롱리드와 숏리드로 바로잡습니다. NextDenovo 결과에 이어서 쓰기 좋습니다.',
                 'Fixes base errors in an assembly with long and short reads. A good next step after NextDenovo.')

    @property
    def stages(self):
        return (
            ('round', T('다듬기 회차', 'Polishing round')),
            ('db_split', T('리드 분할', 'Split reads')),
            ('index.ref', T('게놈 색인 (현재 회차)', 'Index genome (this round)')),
            ('map.ref', T('리드 정렬 (현재 회차)', 'Align reads (this round)')),
            ('merge.bam', T('정렬 결과 병합 (현재 회차)', 'Merge alignments (this round)')),
            ('polish.ref', T('염기 교정 (현재 회차)', 'Correct bases (this round)')))

    @property
    def job(self):
        return T('다듬기', 'Polishing')

    @property
    def reads_label(self):
        return T('롱리드 (FASTA/FASTQ, .gz 가능, 숏리드만 쓰면 비워 두세요)',
                 'Long reads (FASTA/FASTQ, .gz allowed; empty for short reads only)')

    def fields(self):
        return [
            Field('genome', T('다듬을 조립 결과 (FASTA)', 'Assembly to polish (FASTA)'), 'file',
                  tip=T('NextDenovo라면 nd.asm.fasta 파일입니다.', 'From NextDenovo, this is nd.asm.fasta.')),
            Field('read_type', T('롱리드 종류', 'Long read type'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR (Sequel)'), ('clr-rs', 'PacBio RS / RS II (CLR)'),
                ('hifi', 'PacBio HiFi / CCS'))),
            Field('short_reads', T('숏리드 (Illumina, FASTQ)', 'Short reads (Illumina, FASTQ)'), 'files', optional=True,
                  tip=T('R1과 R2 파일을 함께 추가하세요. 짝은 파일 이름의 _1/_2 또는 _R1/_R2로 찾습니다.',
                        'Add the R1 and R2 files together. They are paired by _1/_2 or _R1/_R2 in the file names.')),
            Field('long_rounds', T('롱리드로 다듬는 횟수', 'Rounds with long reads'), default='2',
                  tip=T('보통 1~3회면 충분합니다.', '1 to 3 rounds are usually enough.')),
            Field('short_rounds', T('숏리드로 다듬는 횟수', 'Rounds with short reads'), default='2',
                  tip=T('한 번에 두 단계(점수 사슬, k-mer 교정)를 실행합니다.', 'Each round runs two steps (score chain, k-mer correction).')),
            Field('parallel_jobs', T('동시에 실행할 작업 수', 'Parallel jobs'), default='1',
                  tip=T('작업마다 정렬 메모리와 스레드를 따로 씁니다.', 'Each job uses its own sorting memory and threads.')),
            Field('threads', T('작업당 스레드 수', 'Threads per job'), default='4', resource=True),
            Field('sort_mem', T('정렬 메모리 (스레드당, MB)',
                                'Sorting memory (per thread, MB)'), default='1000', resource=True, advanced=True),
            Field('hifi_reads', T('추가 HiFi 리드', 'Additional HiFi reads'), 'files', optional=True, advanced=True,
                  tip=T('위의 롱리드가 ONT나 CLR일 때, HiFi 리드도 있으면 추가하세요.',
                        'If the long reads above are ONT or CLR and you also have HiFi reads, add them here.')),
            Field('unpaired', T('숏리드를 짝 없이 쓰기', 'Use short reads unpaired'), 'bool', False, advanced=True,
                  tip=T('싱글 엔드 데이터일 때 켜세요.', 'Turn on for single-end data.')),
            Field('min_read_len', T('최소 롱리드 길이', 'Minimum long read length'), default='1k', advanced=True),
            Field('max_depth', T('사용할 최대 깊이', 'Maximum depth to use'), default='100', advanced=True,
                  tip=T('리드가 이보다 많으면 앞쪽 리드부터 이 깊이까지만 씁니다.',
                        'If there are more reads, only the first ones up to this depth are used.')),
            Field('extra_polish', T('교정 추가 옵션', 'Additional correction options'), advanced=True,
                  tip=T('예: -u (결과를 모두 대문자로)', 'Example: -u (result in upper case only)')),
            Field('cfg_extra', T('run.cfg 추가 항목', 'Additional run.cfg items'), 'lines', advanced=True,
                  tip=extra_tip('genome_size = 5m')),
            Field('deltmp', T('끝난 단계의 중간 파일 지우기', 'Delete intermediate files of finished steps'), 'bool', True, advanced=True),
        ]

    def follows(self, other):
        return super().follows(other) or other.id == 'fastp'

    def from_run(self, other, files, values, result):
        if other.id == 'fastp':
            clean = other.cleaned(result)
            return None, {'short_reads': clean, 'unpaired': not pair_up(clean)}
        return super().from_run(other, files, values, result)

    def suggest(self, files, cpus, ram_gb):
        jobs = max(1, min(4 if estimate_bases(files) < 5e9 else 8, cpus // 6, int(ram_gb // 16)))
        # each job sorts with up to 5 threads
        sort = max(200, min(2000, int(ram_gb * 1000 * 0.3 / jobs / 5)))
        return {'parallel_jobs': str(jobs), 'threads': str(max(2, cpus // jobs)), 'sort_mem': str(sort)}

    def example(self):
        d = os.path.join(ROOT, 'examples', 'nextpolish')
        if not os.path.exists(os.path.join(d, 'raw.genome.fasta')):
            return None
        return [os.path.join(d, 'lreads.fasta.gz')], {
            'genome': os.path.join(d, 'raw.genome.fasta'), 'read_type': 'ont', 'min_read_len': '5k',
            'short_reads': [os.path.join(d, 'sreads.R1.fastq.gz'), os.path.join(d, 'sreads.R2.fastq.gz')]}

    cfg_names = FILE_NAMES + ('sort_memory', 'multithread_jobs', 'polish_options', 'sgs_options', 'lgs_options',
                              'lgs_minimap2_options', 'hifi_options', 'hifi_minimap2_options')

    def from_cfg(self, cfg, base, fit):
        c = CfgImport(cfg, base)
        kinds = [k for k in ('lgs', 'hifi', 'sgs') if f'{k}_fofn' in cfg]
        genome = 'genome' in cfg and c.path(c.pop('genome'))
        if genome:
            c.values['genome'] = genome
        reads = {k: c.fofn(f'{k}_fofn') for k in kinds}
        if c.lost:
            c.notes.append(missing_note(c.lost))
        # the form has one list of long reads; HiFi has its own list only next to ONT or CLR
        main = next((k for k in ('lgs', 'hifi') if k in kinds), None)
        files = reads[main] if main else [] if kinds else None
        if kinds:
            for k, field in (('sgs', 'short_reads'), ('hifi', 'hifi_reads')):
                found = reads.get(k) if k != main else []
                if found or k not in kinds or k == main:
                    c.values[field] = found or []

        threads = cfg.get('multithread_jobs')
        if fit:
            for key in ('parallel_jobs', 'multithread_jobs', 'sort_memory'):
                c.pop(key)
        c.field('parallel_jobs', 'parallel_jobs', str.isdigit)
        c.field('multithread_jobs', 'threads', str.isdigit)
        c.field('sort_memory', 'sort_mem', re.compile(r'\d+[mMgG]').fullmatch, lambda x: str(int(x[:-1]) * (1024 if x[-1] in 'gG' else 1)))
        c.field('deltmp', 'deltmp', lambda x: True, is_yes)
        if c.left.get('genome_size') == 'auto':
            c.pop('genome_size')

        def same_threads(t):
            return fit or t in (None, '{multithread_jobs}', threads)

        if 'polish_options' in c.left:
            rest = c.left['polish_options'].split()
            if same_threads(take(rest, '-p')):
                c.values['extra_polish'] = ' '.join(rest)
                c.pop('polish_options')

        # depth and shortest read are shared by the kinds of reads: lines that differ stay as they are
        found = {}
        for k in ('lgs', 'hifi', 'sgs'):
            if f'{k}_options' in c.left:
                rest = c.left[f'{k}_options'].split()
                depth = take(rest, '-max_depth') or '100'
                length = None if k == 'sgs' else take(rest, '-min_read_len') or '1k'
                found[k] = depth, length, rest
        used = [found[k] for k in found if k in kinds] or list(found.values())
        depth = most_common(x[0] for x in used)
        length = next((x[1] for x in used if x[1]), None)
        if depth and depth.isdigit():
            c.values['max_depth'] = depth
        if length and SIZE.match(length):
            c.values['min_read_len'] = length
        for k, (d, l, rest) in found.items():
            if k == 'sgs':
                c.values['unpaired'] = '-unpaired' in rest
                rest = [x for x in rest if x not in ('-unpaired', '-bwa')]  # bwa is what the engine uses anyway
            if not rest and d == c.values.get('max_depth') and l in (None, c.values.get('min_read_len')):
                c.pop(f'{k}_options')

        if main == 'hifi':
            c.values['read_type'] = 'hifi'
        for k, plain in (('lgs', {'map-ont': 'ont', 'map-pb': 'clr'}), ('hifi', {'map-hifi': None})):
            key = f'{k}_minimap2_options'
            if key not in c.left:
                continue
            rest = c.left[key].split()
            t, preset = take(rest, '-t'), take(rest, '-x')
            if k == main == 'lgs' and preset in plain:
                c.values['read_type'] = plain[preset]
            if preset in plain and not rest and same_threads(t):
                c.pop(key)
            elif fit and t:
                c.left[key] = ' '.join((['-x', preset] if preset else []) + rest)

        if 'task' in c.left:
            task = re.sub(r'[\s,;]+', '', c.left['task'])
            task = TASKS.get(task, task)
            allowed = {'sgs': '1234', 'lgs': '35', 'hifi': '6'}
            task = ''.join(x for x in task if all(k in kinds or x not in allowed[k] for k in allowed)) if kinds else task
            n_long, n_short = max(task.count('5'), task.count('6')), task.count('1')
            if main or not kinds:
                c.values['long_rounds'] = str(n_long)
            if 'sgs' in kinds or not kinds:
                c.values['short_rounds'] = str(n_short)
            kinds = kinds or ('lgs', 'hifi', 'sgs')
            if task == ('5' * n_long if 'lgs' in kinds else '') + ('6' * n_long if 'hifi' in kinds else '') + '12' * n_short:
                c.pop('task')
        c.finish()
        return c.values, files, c.notes

    def demand(self, values):
        extra = values.get('cfg_extra', '')
        jobs = whole(values.get('parallel_jobs')) or 1
        threads = max([whole(values.get('threads'))] + numbers('-t', extra) + numbers('-p', extra))
        # each job sorts with up to 5 threads
        return jobs * threads, jobs * min(5, threads) * whole(values.get('sort_mem')) / 1024

    def prepare(self, files, values, outdir, restart):
        v = {k: (x.strip() if isinstance(x, str) else x) for k, x in values.items()}
        for key, label, low in (('long_rounds', T('롱리드로 다듬는 횟수', 'Rounds with long reads'), 0),
                                ('short_rounds', T('숏리드로 다듬는 횟수', 'Rounds with short reads'), 0),
                                ('parallel_jobs', T('동시에 실행할 작업 수', 'Parallel jobs'), 1),
                                ('threads', T('작업당 스레드 수', 'Threads per job'), 1),
                                ('sort_mem', T('정렬 메모리', 'Sorting memory'), 100),
                                ('max_depth', T('사용할 최대 깊이', 'Maximum depth to use'), 1)):
            if not v[key].isascii() or not v[key].isdigit() or int(v[key]) < low:
                raise InputError(T(f'{label}에는 {low} 이상의 정수를 입력해 주세요.', f'{label}: enter a whole number of {low} or more.'))
        if not SIZE.match(v['min_read_len']):
            raise InputError(T('최소 롱리드 길이를 확인해 주세요. 예: 1k', 'Check the minimum long read length. Example: 1k'))
        if not v['genome']:
            raise InputError(T('다듬을 조립 결과를 골라 주세요.', 'Choose the assembly to polish.'))
        short, extra_hifi = list(v['short_reads'] or []), list(v['hifi_reads'] or [])
        for f in [*files, *short, *extra_hifi, v['genome']]:
            if '\n' in f or f != f.strip():
                raise InputError(T('파일 이름 앞뒤에 공백이 있으면 읽을 수 없습니다:\n',
                                   'Files whose names start or end with a space cannot be read:\n') + f)
        for label, path in ((T('저장 폴더', 'Output folder'), outdir), (T('조립 결과', 'Assembly'), v['genome'])):
            if any(c in path for c in ';#'):
                raise InputError(T(f'{label} 경로에는 ; 와 # 을 쓸 수 없습니다.', f'{label}: the path must not contain ; or #.'))
        if head(v['genome']) != '>':
            raise InputError(T('조립 결과가 FASTA 파일이 아닙니다:\n', 'The assembly is not a FASTA file:\n') + v['genome'])

        lgs, hifi = ([], list(files) + extra_hifi) if v['read_type'] == 'hifi' else (list(files), extra_hifi)
        n_long, n_short = int(v['long_rounds']), int(v['short_rounds'])
        if short and not v['unpaired']:
            pairs = pair_up(short)
            if not pairs:
                raise InputError(T(
                    '숏리드의 R1과 R2 짝을 찾지 못했습니다. 파일 이름이 sample_1.fq.gz, sample_2.fq.gz 또는 '
                    'sample_R1.fq.gz, sample_R2.fq.gz 꼴인지 확인해 주세요.\n싱글 엔드 데이터라면 고급 설정에서 '
                    '"숏리드를 짝 없이 쓰기"를 켜세요.',
                    'Could not pair the R1 and R2 files of the short reads. The names should look like sample_1.fq.gz, '
                    'sample_2.fq.gz or sample_R1.fq.gz, sample_R2.fq.gz.\nFor single-end data, turn on '
                    '"Use short reads unpaired" in the advanced settings.'))
            bad = [f for f in pairs if head(f) != '@']
            if bad:
                raise InputError(T('짝지은 숏리드는 FASTQ 파일이어야 합니다:\n', 'Paired short reads must be FASTQ files:\n') + bad[0])
            short = pairs
        task = ('5' * n_long if lgs else '') + ('6' * n_long if hifi else '') + ('12' * n_short if short else '')
        if not task:
            raise InputError(T('다듬는 데 쓸 롱리드나 숏리드를 추가하고, 횟수를 1 이상으로 정해 주세요.',
                               'Add long or short reads to polish with, and set the number of rounds to 1 or more.'))

        extra = extra_lines(v['cfg_extra'], RESERVED + FILE_NAMES)

        def write(name, text):
            with open(os.path.join(outdir, name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)

        t, depth = v['threads'], v['max_depth']
        genome = v['genome'].replace('\\', '/')
        length = f'-min_read_len {v["min_read_len"].replace(" ", "")} -max_depth {depth}'
        cfg = f'''[General]
job_type = local
job_prefix = nextPolish
task = {task}
rewrite = {'no' if restart else 'yes'}
deltmp = {'yes' if v['deltmp'] else 'no'}
rerun = 1
parallel_jobs = {v['parallel_jobs']}
multithread_jobs = {t}
sort_memory = {v['sort_mem']}m
genome = {genome}
genome_size = auto
workdir = 01_rundir
polish_options = -p {t} {v['extra_polish']}
'''
        for kind, paths, options in (
                ('sgs', short, f'sgs_options = -max_depth {depth}{" -unpaired" if v["unpaired"] else ""}\n'),
                ('lgs', lgs, f'lgs_options = {length}\nlgs_minimap2_options = -x {"map-ont" if v["read_type"] == "ont" else "map-pb"}\n'),
                ('hifi', hifi, f'hifi_options = {length}\nhifi_minimap2_options = -x map-hifi\n')):
            if paths:
                write(f'{kind}.fofn', ''.join(p.replace('\\', '/') + '\n' for p in paths))
                cfg += f'\n[{kind}_option]\n{kind}_fofn = {kind}.fofn\n{options}'
        if extra:
            cfg += '\n' + ''.join(f'{k} = {x}\n' for k, x in extra.items())
        write('run.cfg', cfg)
        script = os.path.join(self.engine_dir(), 'nextPolish.py')
        if not os.path.exists(script):
            raise InputError(T('NextPolish 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n',
                               'The NextPolish engine was not found. Make sure that the ZIP file was unpacked completely.\n') + script)
        return [python_exe(), '-X', 'utf8', '-u', script, 'run.cfg']

    def parse(self, line):
        m = re.search(r' progress ([\w.]+) (\d+)/(\d+)$', line)
        if m:
            return 'stage', m[1], int(m[2]), int(m[3])
        m = re.search(r' skip step: (\w+)$', line)
        if m:
            sid = {'db_split': 'db_split', 'index_genome': 'index.ref', 'align_genome': 'map.ref', 'merge_bam': 'merge.bam',
                   'polish_genome': 'polish.ref'}.get(m[1])
            return ('stage', sid, 1, 1) if sid else None
        m = re.search(r' ERROR\] \S+ \S+ (.*\.sh\.e)$', line)
        if m:
            return 'error_log', m[1]
        return None

    def result(self, outdir):
        d = os.path.join(outdir, '01_rundir')
        # the engine never overwrites: genome.nextpolish.fasta, genome.nextpolish.v1.fasta, ...
        try:
            found = [f for f in os.listdir(d) if re.fullmatch(r'genome\.nextpolish(\.v\d+)?\.fasta', f)]
        except OSError:
            return None
        if not found:
            return None
        path = os.path.join(d, max(found, key=lambda f: os.path.getmtime(os.path.join(d, f))))
        return path, fasta_stats(path)
