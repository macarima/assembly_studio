import os

from ..lang import T
from .base import Field, InputError, fasta_stats
from .nextpolish import head
from .steps import ScriptTool, check_numbers, split_options, stripped


class PurgeDups(ScriptTool):
    id = 'purge_dups'
    name = 'purge_dups'
    available = True
    section = 'postprocess'
    group = 'purging'
    assembly_field = 'genome'
    out = 'purge_dups_out'
    report = True

    @property
    def summary(self):
        return T('이배체 게놈의 조립 결과에 두 번 들어간 서열(haplotig)과 컨티그 끝의 겹침을 리드 깊이로 찾아 뺍니다. 반수체나 세균에는 필요 없습니다.',
                 'Finds sequence that a diploid assembly holds twice (haplotigs) and overlapping contig ends by read depth, and removes it. '
                 'Not needed for haploids or bacteria.')

    @property
    def stages(self):
        return (
            ('map', T('리드 정렬', 'Align reads')), ('coverage', T('리드 깊이 계산', 'Count read depth')),
            ('self', T('컨티그끼리 정렬', 'Align contigs to each other')), ('purge', T('중복 찾아 빼기', 'Find and remove duplicates')))

    @property
    def job(self):
        return T('중복 제거', 'Purging')

    @property
    def reads_label(self):
        return T('조립에 쓴 롱리드 (FASTA/FASTQ, .gz 가능)', 'Long reads of the assembly (FASTA/FASTQ, .gz allowed)')

    def fields(self):
        # everything after the alignments is quick: it may change when a run is resumed, for example after a look at the plot
        return [
            Field('genome', T('조립 결과 (FASTA)', 'Assembly (FASTA)'), 'file',
                  tip=T('다듬기까지 끝난 조립 결과를 넣으세요.', 'Best after polishing.')),
            Field('read_type', T('롱리드 종류', 'Long read type'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR / RS II'), ('hifi', 'PacBio HiFi / CCS'))),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('ends', T('컨티그 끝의 중복만 빼기 (권장)', 'Only cut at the ends of contigs (recommended)'), 'bool', True, resource=True,
                  tip=T('끄면 컨티그 중간의 중복도 빼고 그 자리를 N으로 채웁니다. 중복이 아닌 서열까지 빠질 수 있습니다.',
                        'If off, duplicates in the middle of contigs are removed as well and replaced by N. This can remove sequence that is not duplicated.')),
            Field('low', T('리드 깊이 기준: 낮음', 'Depth cutoff: low'), advanced=True, resource=True,
                  tip=T('이 깊이 이하인 컨티그는 뺍니다. 비워 두면 5입니다.', 'Contigs at or below this depth are removed. 5 if empty.')),
            Field('mid', T('리드 깊이 기준: 중간', 'Depth cutoff: mid'), advanced=True, resource=True,
                  tip=T('반수체 깊이와 이배체 깊이의 경계입니다. 비워 두면 자동으로 찾습니다. 보고서의 그래프를 보고 고칠 수 있습니다.',
                        'Between the haploid and the diploid depth. Found automatically if empty. Correct it after a look at the plot in the report.')),
            Field('high', T('리드 깊이 기준: 높음', 'Depth cutoff: high'), advanced=True, resource=True,
                  tip=T('이 깊이를 넘는 컨티그는 반복 서열로 보고 뺍니다. "중간"과 함께 넣으세요.',
                        'Contigs above this depth count as repeats and are removed. Enter it together with "mid".')),
            Field('keep_high', T('깊이가 아주 높은 컨티그도 남기기', 'Keep contigs of very high depth'), 'bool', False, advanced=True, resource=True,
                  tip=T('엽록체나 미토콘드리아 컨티그를 남기고 싶을 때 켜세요.', 'Turn on to keep contigs of chloroplasts or mitochondria.')),
            Field('extra_purge', T('purge_dups 추가 옵션', 'Additional purge_dups options'), advanced=True, resource=True,
                  tip=T('예: -a 70 -l 10000', 'Example: -a 70 -l 10000')),
            Field('extra_seqs', T('get_seqs 추가 옵션', 'Additional get_seqs options'), advanced=True, resource=True,
                  tip=T('예: -l 10000 -m 0.05', 'Example: -l 10000 -m 0.05')),
            Field('extra_map', T('minimap2 추가 옵션 (리드 정렬)', 'Additional minimap2 options (reads)'), advanced=True),
            Field('deltmp', T('끝난 단계의 중간 파일 지우기', 'Delete intermediate files of finished steps'), 'bool', True, advanced=True),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(cpus)}

    def example(self):
        from .base import ROOT
        files = [os.path.join(ROOT, 'examples', 'purge_dups', n) for n in ('reads.fasta.gz', 'draft.fasta')]
        return (files[:1], {'genome': files[1], 'read_type': 'hifi'}) if all(map(os.path.exists, files)) else None

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        cuts = 'low', 'mid', 'high'
        check_numbers(self, v, cuts, threads=(1, 256), low=(0, 498), mid=(1, 499), high=(2, 100000))
        if any(v[k] for k in cuts):
            if not (v['mid'] and v['high']):
                raise InputError(T('리드 깊이 기준을 직접 정하려면 "중간"과 "높음"을 모두 넣어 주세요. 자동으로 찾으려면 셋 다 비워 두세요.',
                                   'To set the depth cutoffs by hand, enter both "mid" and "high". Leave all three empty to find them automatically.'))
            if not int(v['low'] or 5) < int(v['mid']) < int(v['high']):
                raise InputError(T('리드 깊이 기준은 낮음 < 중간 < 높음 순서여야 합니다. ("낮음"을 비우면 5)',
                                   'The depth cutoffs must be in the order low < mid < high ("low" is 5 if empty).'))
        if not v['genome']:
            raise InputError(T('조립 결과를 골라 주세요.', 'Choose the assembly.'))
        if head(v['genome']) != '>':
            raise InputError(T('조립 결과가 FASTA 파일이 아닙니다:\n', 'The assembly is not a FASTA file:\n') + v['genome'])
        bad = [f for f in files if head(f) not in ('>', '@')]
        if bad:
            raise InputError(T('FASTA나 FASTQ 파일이 아닙니다:\n', 'Not a FASTA or FASTQ file:\n') + bad[0])
        options = {name: split_options(v[key], label) for name, key, label in (
            ('map_args', 'extra_map', T('minimap2 추가 옵션', 'Additional minimap2 options')),
            ('purge_args', 'extra_purge', T('purge_dups 추가 옵션', 'Additional purge_dups options')),
            ('seq_args', 'extra_seqs', T('get_seqs 추가 옵션', 'Additional get_seqs options')))}
        return self.write_run({
            'genome': v['genome'], 'reads': files, 'read_type': v['read_type'], 'threads': int(v['threads']), 'ends': v['ends'],
            'keep_high': v['keep_high'], **{k: int(v[k] or 0) for k in cuts}, **options, 'deltmp': v['deltmp']}, outdir, restart)

    def report_page(self, result):
        return os.path.join(os.path.dirname(result), 'coverage.html')

    def result(self, outdir):
        path = os.path.join(outdir, self.out, 'purged.fasta')
        d = self.read_result(outdir)
        if not d or not os.path.exists(path):
            return None
        return path, fasta_stats(path) + [
            (('제거 전 길이', 'Length before'), f'{d["before"][1]:,} bp'), (('제거한 길이', 'Length removed'), f'{d["removed"][1]:,} bp'),
            (('깊이 기준 (낮음/중간/높음)', 'Depth cutoffs (low/mid/high)'), ' / '.join(map(str, d['cutoffs'])))]
