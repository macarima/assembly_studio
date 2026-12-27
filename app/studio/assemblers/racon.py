import os

from ..lang import T
from .base import Field, InputError, fasta_stats
from .nextpolish import head
from .steps import ScriptTool, check_numbers, example_reads, split_options, stripped


class Racon(ScriptTool):
    id = 'racon'
    name = 'Racon'
    available = True
    section = 'polish'
    assembly_field = 'genome'
    out = 'racon_out'

    @property
    def summary(self):
        return T('롱리드를 조립 결과에 정렬해 합의 서열로 빠르게 다듬습니다. 숏리드까지 쓰려면 이어서 NextPolish를 실행하세요.',
                 'Quickly polishes an assembly with the consensus of its long reads. To use short reads as well, run NextPolish afterwards.')

    @property
    def stages(self):
        return (
            ('round', T('다듬기 회차', 'Polishing round')),
            ('map', T('리드 정렬 (현재 회차)', 'Align reads (this round)')),
            ('align', T('정렬 세부 계산 (현재 회차)', 'Refine alignments (this round)')),
            ('polish', T('합의 서열 작성 (현재 회차)', 'Build consensus (this round)')))

    @property
    def job(self):
        return T('다듬기', 'Polishing')

    @property
    def reads_label(self):
        return T('롱리드 (FASTA/FASTQ, .gz 가능)', 'Long reads (FASTA/FASTQ, .gz allowed)')

    def fields(self):
        return [
            Field('genome', T('다듬을 조립 결과 (FASTA)', 'Assembly to polish (FASTA)'), 'file'),
            Field('read_type', T('롱리드 종류', 'Long read type'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR / RS II'), ('hifi', 'PacBio HiFi / CCS'))),
            Field('rounds', T('다듬는 횟수', 'Rounds'), default='2',
                  tip=T('보통 1~4회면 충분합니다.', '1 to 4 rounds are usually enough.')),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True,
                  tip=T('리드 전체를 메모리에 올립니다. 압축을 푼 리드 크기의 2~3배 정도 메모리가 필요합니다.',
                        'All reads are kept in memory: plan about 2 to 3 times the size of the unpacked reads.')),
            Field('keep', T('다듬지 못한 컨티그도 결과에 남기기', 'Keep contigs that could not be polished'), 'bool', True, advanced=True,
                  tip=T('끄면 원래 Racon처럼 리드가 정렬되지 않은 컨티그를 뺍니다.', 'If off, contigs without aligned reads are left out, as Racon does by default.')),
            Field('extra', T('Racon 추가 옵션', 'Additional Racon options'), advanced=True,
                  tip=T('예: -m 8 -x -6 -g -8 -w 500 (이어서 Medaka를 쓸 때)', 'Example: -m 8 -x -6 -g -8 -w 500 (before Medaka)')),
            Field('extra_map', T('minimap2 추가 옵션', 'Additional minimap2 options'), advanced=True),
            Field('deltmp', T('끝나면 중간 파일 지우기', 'Delete intermediate files at the end'), 'bool', True, advanced=True),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(cpus)}

    def example(self):
        files = example_reads('lreads.fasta.gz', 'raw.genome.fasta')
        return files and (files[:1], {'genome': files[1], 'read_type': 'ont'})

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, rounds=(1, 20), threads=(1, 256))
        if not v['genome']:
            raise InputError(T('다듬을 조립 결과를 골라 주세요.', 'Choose the assembly to polish.'))
        if head(v['genome']) != '>':
            raise InputError(T('조립 결과가 FASTA 파일이 아닙니다:\n', 'The assembly is not a FASTA file:\n') + v['genome'])
        kinds = [head(f) for f in files]
        bad = [f for f, k in zip(files, kinds) if k not in ('>', '@')]
        if bad:
            raise InputError(T('FASTA나 FASTQ 파일이 아닙니다:\n', 'Not a FASTA or FASTQ file:\n') + bad[0])
        if len(set(kinds)) > 1:
            raise InputError(T('Racon에는 FASTA와 FASTQ 리드를 섞어 넣을 수 없습니다. 한 가지 형식만 넣어 주세요.',
                               'Racon cannot use FASTA and FASTQ reads together. Add reads of one format.'))
        args = (['-u'] if v['keep'] else []) + split_options(v['extra'], T('Racon 추가 옵션', 'Additional Racon options'))
        return self.write_run({
            'genome': v['genome'], 'reads': files, 'read_type': v['read_type'], 'rounds': int(v['rounds']), 'threads': int(v['threads']),
            'args': args, 'map_args': split_options(v['extra_map'], T('minimap2 추가 옵션', 'Additional minimap2 options')),
            'deltmp': v['deltmp']}, outdir, restart)

    def result(self, outdir):
        path = os.path.join(outdir, self.out, 'racon.fasta')
        return (path, fasta_stats(path)) if os.path.exists(path) else None
