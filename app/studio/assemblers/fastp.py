import os
import re

from ..lang import T
from .base import Field, InputError
from .nextpolish import head, pair_up
from .steps import SHORT, ScriptTool, check_numbers, example_reads, split_options, stripped

END = re.compile(r'\.(fastq|fq|txt)(\.gz)?$', re.I)
MATE = re.compile(r'[._-]R?1(?=([._-]\d+)?$)', re.I)


class Fastp(ScriptTool):
    id = 'fastp'
    name = 'fastp'
    available = True
    section = 'preprocess'
    out = 'fastp_out'
    read_ext = ('.fq', '.fastq', '.fq.gz', '.fastq.gz')
    report = True

    @property
    def summary(self):
        return T('숏리드(Illumina 등)에서 어댑터와 품질이 낮은 부분을 잘라 내고, 전후 품질을 보고서로 보여 줍니다.',
                 'Removes adapters and low-quality parts from short reads (Illumina and similar) and reports the quality before and after.')

    @property
    def stages(self):
        return (('fastp', T('리드 정리 (샘플)', 'Clean reads (samples)')),)

    @property
    def job(self):
        return T('리드 정리', 'Read cleaning')

    @property
    def reads_label(self):
        return T('숏리드 (FASTQ, .gz 가능)', 'Short reads (FASTQ, .gz allowed)')

    def fields(self):
        return [
            Field('unpaired', T('짝 없이 처리 (싱글 엔드)', 'Treat as single-end reads'), 'bool', False,
                  tip=T('끄면 R1과 R2 파일을 이름의 _1/_2 또는 _R1/_R2로 짝지어 함께 처리합니다. 여러 샘플을 한꺼번에 넣어도 됩니다.',
                        'If off, R1 and R2 files are paired by _1/_2 or _R1/_R2 in their names. You can add several samples at once.')),
            Field('min_len', T('최소 리드 길이 (bp)', 'Minimum read length (bp)'), default='15',
                  tip=T('자른 뒤 이보다 짧아진 리드는 버립니다.', 'Reads that are shorter than this after trimming are dropped.')),
            Field('cut_tail', T('품질이 낮은 3′ 끝 잘라 내기', 'Cut low-quality 3′ ends'), 'bool', False,
                  tip=T('끝에서부터 4염기 평균 품질이 20보다 낮은 부분을 잘라 냅니다.', 'Cuts from the end while the mean quality of 4 bases is below 20.')),
            Field('dedup', T('중복 리드 제거', 'Remove duplicate reads'), 'bool', False),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('quality', T('좋은 염기로 볼 최소 품질 (Phred)', 'Minimum quality of a good base (Phred)'), default='15', advanced=True),
            Field('bad_share', T('나쁜 염기 허용 비율 (%)', 'Low-quality bases allowed (%)'), default='40', advanced=True,
                  tip=T('품질이 낮은 염기가 이보다 많은 리드는 버립니다.', 'Reads with more low-quality bases than this are dropped.')),
            Field('poly_g', T('polyG 꼬리 자르기', 'Trim polyG tails'), 'choice', 'auto', (
                ('auto', T('자동 (NextSeq/NovaSeq만)', 'Automatic (NextSeq/NovaSeq only)')), ('on', T('항상', 'Always')), ('off', T('안 함', 'Never'))),
                  advanced=True),
            Field('correct', T('겹치는 구간의 염기 교정 (짝 리드)', 'Correct bases where pairs overlap'), 'bool', False, advanced=True),
            Field('adapter1', T('R1 어댑터 서열', 'Adapter of R1'), advanced=True,
                  tip=T('비워 두면 자동으로 찾습니다.', 'Found automatically if empty.')),
            Field('adapter2', T('R2 어댑터 서열', 'Adapter of R2'), advanced=True,
                  tip=T('비워 두면 자동으로 찾습니다.', 'Found automatically if empty.')),
            Field('extra', T('fastp 추가 옵션', 'Additional fastp options'), advanced=True,
                  tip=T('예: --trim_front1 10 -p', 'Example: --trim_front1 10 -p')),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(min(8, cpus))}

    def example(self):
        files = example_reads(*SHORT)
        return files and (files, {})

    def follows(self, other):
        return other.id == 'fastqc'

    def from_run(self, other, files, values, result):
        files = [f for f in files if f.lower().endswith(self.read_ext)]
        return files, {'unpaired': not pair_up(files)}

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, min_len=(1, None), threads=(1, 64), quality=(0, 40), bad_share=(0, 100))
        for f in files:
            if head(f) != '@':
                raise InputError(T('FASTQ 파일이 아닙니다:\n', 'Not a FASTQ file:\n') + f)
        for key in ('adapter1', 'adapter2'):
            if v[key] and not re.fullmatch('[ACGTacgt]+', v[key]):
                raise InputError(T('어댑터 서열에는 A, C, G, T만 쓸 수 있습니다.', 'An adapter sequence can only have A, C, G and T.'))
        groups = [(f,) for f in files]
        if not v['unpaired']:
            pairs = pair_up(files)
            if not pairs:
                raise InputError(T(
                    'R1과 R2 짝을 찾지 못했습니다. 파일 이름이 sample_1.fq.gz, sample_2.fq.gz 또는 sample_R1.fq.gz, sample_R2.fq.gz '
                    '꼴인지 확인해 주세요.\n싱글 엔드 데이터라면 "짝 없이 처리 (싱글 엔드)"를 켜세요.',
                    'Could not pair the R1 and R2 files. The names should look like sample_1.fq.gz, sample_2.fq.gz or '
                    'sample_R1.fq.gz, sample_R2.fq.gz.\nFor single-end data, turn on "Treat as single-end reads".'))
            groups = list(zip(pairs[::2], pairs[1::2]))
        samples, used = [], set()
        for group in groups:
            stems = [END.sub('', os.path.basename(f)) for f in group]
            name = MATE.sub('', stems[0]) if len(group) == 2 else stems[0]
            name = plain = name.strip(' ._-') or 'sample'
            n = 1
            while name.lower() in used:
                n += 1
                name = f'{plain}-{n}'
            used.add(name.lower())
            sample = {'name': name}
            for i, (f, stem) in enumerate(zip(group, stems), 1):
                sample[f'in{i}'] = f
                sample[f'out{i}'] = (f'{n}.' if n > 1 else '') + stem + '.clean.fastq.gz'
            samples.append(sample)
        args = ['-l', v['min_len'], '-q', v['quality'], '-u', v['bad_share']]
        for on, option in ((v['cut_tail'], '-3'), (v['dedup'], '-D'), (v['correct'] and not v['unpaired'], '-c'),
                           (v['poly_g'] == 'on', '-g'), (v['poly_g'] == 'off', '-G')):
            if on:
                args.append(option)
        for key, option in (('adapter1', '-a'), ('adapter2', '--adapter_sequence_r2')):
            if v[key] and not (key == 'adapter2' and v['unpaired']):
                args += [option, v[key].upper()]
        args += split_options(v['extra'], T('fastp 추가 옵션', 'Additional fastp options'))
        return self.write_run({'samples': samples, 'threads': int(v['threads']), 'args': args}, outdir, restart)

    def result(self, outdir):
        d = self.read_result(outdir)
        if not d:
            return None
        a, b = d['before'], d['after']

        def q30(x):
            return f'{100 * x["q30_bases"] / max(1, x["total_bases"]):.2f} %'
        rows = [(('샘플 수', 'Samples'), f'{d["samples"]:,}'),
                (('리드 수', 'Reads'), f'{a["total_reads"]:,} → {b["total_reads"]:,}'),
                (('염기 수', 'Bases'), f'{a["total_bases"]:,} → {b["total_bases"]:,}'),
                (('Q30 이상', 'Q30 or better'), f'{q30(a)} → {q30(b)}')]
        return os.path.join(outdir, self.out, d['page']), rows

    def cleaned(self, page):
        """the clean reads that belong to a report"""
        d = os.path.dirname(page)
        info = self.read_result(os.path.dirname(d)) or {'files': []}
        return [os.path.join(d, f) for f in info['files']]
