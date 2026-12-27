import os

from ..lang import T
from .base import Field, InputError, whole
from .nextpolish import head
from .steps import SHORT, ScriptTool, check_numbers, example_reads, stripped


class GenomeScope(ScriptTool):
    id = 'genomescope'
    name = 'GenomeScope'
    available = True
    section = 'preprocess'
    out = 'genomescope_out'
    reads_optional = True
    report = True

    @property
    def summary(self):
        return T('조립하기 전에 k-mer 빈도로 게놈 크기, 이형접합률, 반복 서열 비율을 추정합니다. Illumina나 HiFi처럼 정확한 리드가 필요합니다.',
                 'Estimates genome size, heterozygosity and repeats from k-mer counts before the assembly. Needs accurate reads: Illumina or HiFi.')

    @property
    def stages(self):
        return (('count', T('k-mer 세기 (KMC)', 'Count k-mers (KMC)')), ('fit', T('모델 맞추기', 'Fit the model')))

    @property
    def job(self):
        return T('게놈 분석', 'Genome survey')

    @property
    def reads_label(self):
        return T('Illumina 또는 HiFi 리드 (FASTA/FASTQ, .gz 가능)', 'Illumina or HiFi reads (FASTA/FASTQ, .gz allowed)')

    def fields(self):
        return [
            Field('ploidy', T('배수성', 'Ploidy'), 'choice', '2', (
                ('1', T('1 (반수체, 세균)', '1 (haploid, bacteria)')), ('2', T('2 (이배체)', '2 (diploid)')), ('3', '3'), ('4', '4'), ('5', '5'), ('6', '6'))),
            Field('k', T('k-mer 길이', 'k-mer length'), default='21',
                  tip=T('보통 21이 알맞습니다. 반복이 많은 큰 게놈에는 더 큰 홀수를 쓸 수 있습니다. (최대 32)',
                        '21 suits most data. A larger odd number can help with large repetitive genomes (up to 32).')),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('memory', T('k-mer를 셀 때 쓸 메모리 (GB)', 'Memory for counting k-mers (GB)'), default='4', resource=True,
                  tip=T('저장 폴더에는 리드 파일과 비슷한 크기의 빈 공간이 필요합니다.', 'The output folder needs about as much free space as the read files take.')),
            Field('histogram', T('k-mer 히스토그램 파일', 'k-mer histogram file'), 'file', optional=True, advanced=True,
                  tip=T('jellyfish나 KMC로 만든 히스토그램이 이미 있으면 고르세요. 리드는 쓰지 않습니다. k-mer 길이는 만들 때 쓴 값과 같아야 합니다.',
                        'A histogram you already made with jellyfish or KMC, used instead of the reads. The k-mer length must be the one it was made with.')),
            Field('kcov', T('예상 k-mer 깊이 (반수체)', 'Expected k-mer coverage (haploid)'), advanced=True,
                  tip=T('비워 두면 자동으로 찾습니다. 보고서에서 1× 위치가 틀렸을 때 봉우리의 깊이를 넣으세요.',
                        'Found automatically if empty. Enter the coverage of the 1× peak if the report shows it in the wrong place.')),
            Field('max_kcov', T('모델에 쓸 최대 깊이', 'Highest coverage used by the model'), advanced=True,
                  tip=T('비워 두면 제한하지 않습니다.', 'No limit if empty.')),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(cpus), 'memory': str(max(2, min(32, int(ram_gb // 4))))}

    def demand(self, values):
        return whole(values.get('threads')), whole(values.get('memory'))

    def example(self):
        files = example_reads(*SHORT)
        return files and (files, {'ploidy': '1'})

    def follows(self, other):
        return other.id in ('fastp', 'fastqc')

    def from_run(self, other, files, values, result):
        files = other.cleaned(result) if other.id == 'fastp' else [f for f in files if f.lower().endswith(self.read_ext)]
        return files, {'histogram': ''}

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, ('kcov', 'max_kcov'), k=(11, 32), threads=(1, 128), memory=(2, 1024), kcov=(1, None), max_kcov=(1, None))
        cfg = {'k': int(v['k']), 'ploidy': int(v['ploidy']), 'threads': int(v['threads']), 'memory': int(v['memory']),
               'kcov': int(v['kcov'] or 0), 'max_kcov': int(v['max_kcov'] or 0)}
        if v['histogram']:
            cfg['histogram'] = v['histogram']
        elif not files:
            raise InputError(T('리드 파일을 추가하거나, 고급 설정에서 k-mer 히스토그램 파일을 골라 주세요.',
                               'Add read files, or choose a k-mer histogram file in the advanced settings.'))
        else:
            kinds = [head(f) for f in files]
            bad = [f for f, k in zip(files, kinds) if k not in ('>', '@')]
            if bad:
                raise InputError(T('FASTA나 FASTQ 파일이 아닙니다:\n', 'Not a FASTA or FASTQ file:\n') + bad[0])
            if len(set(kinds)) > 1:
                raise InputError(T('FASTA와 FASTQ 파일은 함께 셀 수 없습니다. 한 가지 형식만 넣어 주세요.',
                                   'FASTA and FASTQ files cannot be counted together. Add files of one format.'))
            cfg['reads'] = files
        return self.write_run(cfg, outdir, restart)

    def result(self, outdir):
        d = self.read_result(outdir)
        if not d:
            return None

        def span(x, show):
            return f'{show(x["avg"])}  ({show(x["min"])} ~ {show(x["max"])})'

        def percent(x):
            return f'{100 * x:.3g} %'

        def bases(x):
            return f'{x:,.0f} bp' if x is not None else '-'
        size, repeat = d['genome_haploid_length'], d['genome_repeat_length']
        rows = [(('게놈 크기 (반수체)', 'Genome size (haploid)'), bases(size['avg'])), (('  추정 범위', '  Range'), f'{bases(size["min"])} ~ {bases(size["max"])}')]
        if d['ploidy'] > 1:
            rows.append((('이형접합률', 'Heterozygosity'), span(d['heterozygous'], percent)))
        rows += [(('반복 서열 비율', 'Repeats'), percent(repeat['avg'] / size['avg']) if size['avg'] else '-'),
                 (('k-mer 깊이 (반수체)', 'k-mer coverage (haploid)'), f'{d["kcov"]:.1f}×'),
                 (('모델 일치도', 'Model fit'), percent(d['model_fit']['full'])), (('리드 오류율', 'Read error rate'), percent(d['read_error_rate']))]
        return os.path.join(outdir, self.out, 'genomescope.html'), rows
