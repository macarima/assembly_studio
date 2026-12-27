import os

from ..lang import T
from .base import Field, InputError
from .nextpolish import head
from .steps import SHORT, ScriptTool, check_numbers, example_reads, stripped

ALIGNED = '.bam', '.sam', '.ubam'


class FastQC(ScriptTool):
    id = 'fastqc'
    name = 'FastQC'
    available = True
    section = 'preprocess'
    out = 'fastqc_out'
    read_ext = ('.fq', '.fastq', '.fq.gz', '.fastq.gz') + ALIGNED
    report = True

    @property
    def summary(self):
        return T('리드 품질을 검사해 파일마다 보고서를 만듭니다. 리드는 바꾸지 않으므로, 정리하기 전과 후에 각각 실행해 비교하면 좋습니다.',
                 'Checks the quality of reads and writes a report for each file. It does not change the reads, so run it before and after cleaning.')

    @property
    def stages(self):
        return (('fastqc', T('품질 검사', 'Quality check')),)

    @property
    def job(self):
        return T('품질 검사', 'Quality check')

    @property
    def reads_label(self):
        return T('리드 (FASTQ, .gz 가능, BAM/SAM)', 'Reads (FASTQ, .gz allowed, BAM/SAM)')

    def fields(self):
        return [
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True,
                  tip=T('4개마다 파일 하나를 더 동시에 처리합니다.', 'Every 4 threads allow one more file at the same time.')),
            Field('memory', T('메모리 (동시에 처리하는 파일당, MB)', 'Memory (for each file at the same time, MB)'), default='1024', resource=True,
                  advanced=True, tip=T('아주 긴 리드에서 메모리가 부족하다고 나오면 늘리세요.', 'Raise it if very long reads run out of memory.')),
            Field('min_length', T('그래프에 표시할 최소 길이 (bp)', 'Minimum length shown in the plots (bp)'), advanced=True,
                  tip=T('여러 보고서의 가로축을 맞출 때 씁니다. 비워 두어도 됩니다.', 'Gives several reports the same axis. Can be empty.')),
            Field('nogroup', T('리드 위치를 묶지 않고 모두 표시', 'Show every position without grouping'), 'bool', False, advanced=True,
                  tip=T('숏리드에서만 켜세요. 긴 리드에서는 그래프가 너무 커집니다.', 'Only for short reads: with long reads the plots become far too large.')),
            Field('adapters', T('찾을 어댑터 목록 파일', 'File with adapters to look for'), 'file', optional=True, advanced=True,
                  tip=T('한 줄에 이름, 탭, 서열 순서로 적은 파일입니다. 비워 두면 FastQC의 기본 목록을 씁니다.',
                        'Lines with a name, a tab and a sequence. If empty, the list of FastQC is used.')),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(min(max(4, 4 * len(files)), cpus, 32))}

    def demand(self, values):
        from .base import whole
        t = whole(values.get('threads'))
        return t, max(1, t // 4) * whole(values.get('memory')) / 1024

    def example(self):
        files = example_reads(*SHORT)
        return files and (files, {})

    def follows(self, other):
        return other.id == 'fastp'

    def from_run(self, other, files, values, result):
        return other.cleaned(result), {}

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, ('min_length',), threads=(1, 256), memory=(256, None), min_length=(1, None))
        for f in files:
            if not f.lower().endswith(ALIGNED) and head(f) != '@':
                raise InputError(T('FastQC는 품질 값이 있는 FASTQ나 BAM/SAM 파일만 검사할 수 있습니다:\n',
                                   'FastQC needs reads with quality values, as FASTQ or BAM/SAM:\n') + f)
        return self.write_run({'files': files, 'threads': int(v['threads']), 'memory': int(v['memory']), 'nogroup': v['nogroup'],
                               'min_length': int(v['min_length'] or 0), 'adapters': v['adapters']}, outdir, restart)

    def result(self, outdir):
        d = self.read_result(outdir)
        if not d:
            return None
        rows = [(('파일 수', 'Files'), f'{len(d["files"]):,}')]
        for f in d['files'][:12]:
            name = f['name']
            rows.append(((name, name), f'✓ {f["PASS"]}   ! {f["WARN"]}   ✕ {f["FAIL"]}'))
        rows.append((('✓ 통과   ! 주의   ✕ 실패', '✓ pass   ! warning   ✕ fail'), ''))
        return os.path.join(outdir, self.out, d['page']), rows
