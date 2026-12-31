"""Scaffolding along the chromosomes of a related genome: RagTag and ntJoin. The list of files holds the reference, not reads."""
import os

from ..lang import T
from .base import READ_KIND, Field, InputError, fasta_stats
from .nextpolish import head
from .steps import ScriptTool, check_numbers, split_options, stripped

FEW = .5  # below this part of the assembly on scaffolds, or of samples that align, the reference may be too distant


class Scaffolder(ScriptTool):
    available = True
    section = 'postprocess'
    group = 'scaffolding'
    assembly_field = 'genome'
    takes_reads = False
    example_values = {}
    read_ext = ('.fa', '.fasta', '.fna', '.fa.gz', '.fasta.gz', '.fna.gz')

    @property
    def job(self):
        return T('스캐폴딩', 'Scaffolding')

    @property
    def no_files(self):
        return T('레퍼런스 게놈 파일을 추가해 주세요.', 'Add the reference genome.')

    def genome_field(self):
        return Field('genome', T('스캐폴딩할 조립 결과 (FASTA)', 'Assembly to scaffold (FASTA)'), 'file',
                     tip=T('다듬기와 중복 제거까지 끝난 조립 결과를 넣으세요.', 'Best after polishing and purging.'))

    def closeness_field(self, tip):
        return Field('closeness', T('레퍼런스와 가까운 정도', 'Closeness of the reference'), 'choice', 'auto', (
            ('auto', T('자동 (서열 차이를 재서 고름)', 'Automatic (measures the difference)')),
            ('same', T('같은 종·아주 가까움 (차이 약 0.5% 이하)', 'Same species or very close (up to about 0.5% different)')),
            ('close', T('가까움 (약 0.5~3%)', 'Close (about 0.5 to 3%)')),
            ('far', T('조금 멂 (약 3% 이상)', 'More distant (above about 3%)'))), tip=tip)

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(cpus)}

    def example(self):
        from .base import ROOT
        files = [os.path.join(ROOT, 'examples', 'scaffolding', n) for n in ('reference.fasta.gz', 'draft.fasta.gz')]
        return (files[:1], {'genome': files[1], **self.example_values}) if all(map(os.path.exists, files)) else None

    def check_files(self, files, v):
        if not v['genome']:
            raise InputError(T('조립 결과를 골라 주세요.', 'Choose the assembly.'))
        if head(v['genome']) != '>':
            raise InputError(T('조립 결과가 FASTA 파일이 아닙니다:\n', 'The assembly is not a FASTA file:\n') + v['genome'])
        bad = [f for f in files if head(f) != '>']
        if bad:
            raise InputError(T('레퍼런스가 FASTA 파일이 아닙니다:\n', 'The reference is not a FASTA file:\n') + bad[0])
        if any(os.path.normcase(os.path.realpath(f)) == os.path.normcase(os.path.realpath(v['genome'])) for f in files):
            raise InputError(T('조립 결과와 레퍼런스가 같은 파일입니다.', 'The assembly and the reference are the same file.'))

    def more_stats(self, d):
        return []

    def result(self, outdir):
        path = os.path.join(outdir, self.out, 'scaffolds.fasta')
        d = self.read_result(outdir)
        if not d or not os.path.exists(path):
            return None
        part = d['placed'] / max(1, d['total'])
        different = d['different']
        level = {'same': ('아주 가까움', 'very close'), 'close': ('가까움', 'close'), 'far': ('조금 멂', 'more distant')}[d['level']]
        stats = [
            (('스캐폴드에 놓인 서열', 'Sequence on scaffolds'), f'{100 * part:.1f} % ({d["placed"]:,} bp)'),
            (('스캐폴드에 놓인 컨티그', 'Contigs on scaffolds'), f'{d["placed_contigs"]:,} / {d["contigs"]:,}'),
            (('이어 만든 스캐폴드', 'Scaffolds made'), f'{d["scaffolds"]:,}'),
            (('레퍼런스와 서열 차이', 'Difference from the reference'), '-' if different is None else f'{100 * different:.2f} %'),
            (('쓴 단계', 'Closeness used'), level), *self.more_stats(d),
            (('빈칸 (N)', 'Gaps (N)'), f'{d["gaps"][0]:,} ({d["gaps"][1]:,} bp)')]
        if part < FEW or d['aligned'] < FEW:
            stats.append((('주의', 'Caution'), ('레퍼런스가 너무 멀 수 있음', 'the reference may be too distant')))
        stats.append((('순서와 방향', 'Order and orientation'), ('레퍼런스를 따른 추정', 'inferred from the reference')))
        names = {'Contigs': ('전체 서열 수', 'Sequences in total'), 'Longest contig': ('가장 긴 서열', 'Longest sequence')}
        return path, [(names.get(k[1], k), x) for k, x in fasta_stats(path)] + stats


class RagTag(Scaffolder):
    id = 'ragtag'
    name = 'RagTag'
    out = 'ragtag_out'
    example_values = {'reads': []}

    @property
    def summary(self):
        return T('근연종의 염색체 수준 게놈에 컨티그를 정렬해 순서와 방향을 정하고, 염색체 크기의 스캐폴드로 잇습니다. 결과는 레퍼런스 구조를 따른 추정입니다.',
                 'Aligns the contigs to a chromosome-level genome of a related species and joins them in that order into scaffolds. '
                 'The result is inferred from the structure of the reference.')

    @property
    def stages(self):
        return (
            ('measure', T('레퍼런스와 서열 차이 재기', 'Measure the difference')), ('correct', T('컨티그 오류 교정 (켰을 때)', 'Correct contigs (if turned on)')),
            ('map', T('컨티그 정렬', 'Align contigs')), ('scaffold', T('순서와 방향 정하고 잇기', 'Order, orient and join')))

    @property
    def reads_label(self):
        return T('레퍼런스: 근연종의 염색체 수준 게놈 1개 (FASTA, .gz 가능)', 'Reference: genome of a related species (FASTA, .gz allowed)')

    def fields(self):
        # RagTag itself is quick and runs each time: its options may change when a run is resumed
        return [
            self.genome_field(),
            self.closeness_field(T('minimap2의 asm5, asm10, asm20 설정을 씁니다. 앞의 두 단계는 결과가 거의 같습니다.',
                                   'Uses the presets asm5, asm10 and asm20 of minimap2. The first two give almost the same result.')),
            Field('gaps', T('빈칸 길이를 레퍼런스로 추정', 'Estimate gap lengths from the reference'), 'bool', False, resource=True,
                  tip=T('끄면 모든 빈칸을 N 100개로 씁니다. 켜면 100~100,000 bp 사이에서 추정합니다.',
                        'If off, every gap is written as 100 N. If on, it is estimated between 100 and 100,000 bp.')),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('correct', T('레퍼런스와 어긋나는 컨티그 끊기', 'Break contigs where the reference differs'), 'bool', False, advanced=True,
                  tip=T('잘못 이어진 컨티그를 고치지만, 실제로 종 사이에 다른 역위나 전좌도 끊습니다. 아래에 리드를 넣으면 리드 깊이도 이상한 곳만 끊습니다.',
                        'Repairs wrongly joined contigs, but also breaks true inversions and translocations between the species. '
                        'With reads below, only places with an odd read depth are broken.')),
            Field('reads', T('끊을 곳을 확인할 리드', 'Reads that check the breaks'), 'files', optional=True, advanced=True,
                  tip=T('위의 끊기를 켰을 때만 씁니다. 이 조립에 쓴 리드를 넣으세요.', 'Used only if breaking is turned on. Add the reads of this assembly.')),
            Field('check_type', T('그 리드의 종류', 'Type of these reads'), 'choice', 'ont', (
                ('ont', 'Oxford Nanopore (ONT)'), ('clr', 'PacBio CLR / RS II'), ('hifi', 'PacBio HiFi / CCS'), ('short', 'Illumina')), advanced=True),
            Field('extra', T('RagTag scaffold 추가 옵션', 'Additional options of RagTag scaffold'), advanced=True, resource=True,
                  tip=T('예: -q 20 -i 0.5 (더 확실한 것만 놓기)', 'Example: -q 20 -i 0.5 (place only what is more certain)')),
            Field('extra_map', T('minimap2 추가 옵션', 'Additional minimap2 options'), advanced=True),
        ]

    def from_run(self, other, files, values, result):
        none, out = super().from_run(other, files, values, result)
        if other.takes_reads and files:
            kind = READ_KIND.get(values.get('read_type'), values.get('read_type'))
            out['reads'] = list(files)
            if kind in ('ont', 'clr', 'hifi'):
                out['check_type'] = kind
        return none, out

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, threads=(1, 256))
        self.check_files(files, v)
        if len(files) != 1:
            raise InputError(T('RagTag에는 레퍼런스를 하나만 넣어 주세요. 여러 개를 함께 쓰려면 ntJoin을 고르세요.',
                               'RagTag takes one reference. To use several together, choose ntJoin.'))
        reads = v['reads'] if v['correct'] else []
        bad = [f for f in reads if head(f) not in ('>', '@')]
        if bad:
            raise InputError(T('FASTA나 FASTQ 파일이 아닙니다:\n', 'Not a FASTA or FASTQ file:\n') + bad[0])
        return self.write_run({
            'genome': v['genome'], 'reference': files[0], 'closeness': v['closeness'], 'threads': int(v['threads']), 'gaps': v['gaps'],
            'correct': v['correct'], 'reads': reads, 'read_type': v['check_type'],
            'args': split_options(v['extra'], T('RagTag scaffold 추가 옵션', 'Additional options of RagTag scaffold')),
            'map_args': split_options(v['extra_map'], T('minimap2 추가 옵션', 'Additional minimap2 options'))}, outdir, restart)

    def more_stats(self, d):
        out = [(('배치 신뢰도 (염색체/위치/방향)', 'Confidence (chromosome/place/strand)'), ' / '.join(f'{x:.2f}' for x in d['confidence']))]
        if d['corrected']:
            out.append((('끊은 컨티그', 'Contigs broken'), f'{d["broken"]:,}'))
        return out


class NtJoin(Scaffolder):
    id = 'ntjoin'
    name = 'ntJoin'
    out = 'ntjoin_out'

    @property
    def summary(self):
        return T('정렬 대신 minimizer를 비교해 컨티그를 레퍼런스 순서로 빠르게 잇습니다. 레퍼런스를 여러 개 함께 쓸 수 있습니다. 결과는 레퍼런스 구조를 따른 추정입니다.',
                 'Compares minimizers instead of aligning and quickly joins the contigs in the order of the reference. Can use several '
                 'references together. The result is inferred from the structure of the references.')

    @property
    def stages(self):
        return (
            ('measure', T('레퍼런스와 서열 차이 재기', 'Measure the difference')), ('minimizers', T('minimizer 찾기', 'Find minimizers')),
            ('graph', T('그래프에서 순서 찾기', 'Find the order in the graph')), ('scaffold', T('컨티그 잇기', 'Join contigs')))

    @property
    def reads_label(self):
        return T('레퍼런스: 근연종의 염색체 수준 게놈 (FASTA, .gz 가능, 여러 개 가능)',
                 'References: genomes of related species (FASTA, .gz allowed)')

    def fields(self):
        return [
            self.genome_field(),
            self.closeness_field(T('minimizer 크기를 정합니다(k/w: 32/1000, 32/500, 24/250). 멀수록 촘촘하게 찾고 메모리를 더 씁니다. 레퍼런스가 여러 개면 가장 먼 것에 맞추세요.',
                                   'Sets the minimizers (k/w: 32/1000, 32/500, 24/250). More distant ones are denser and need more memory. '
                                   'With several references, choose for the most distant one.')),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('cut', T('레퍼런스와 어긋나는 컨티그 자르기', 'Cut contigs where the references differ'), 'bool', False, resource=True,
                  tip=T('원래 ntJoin은 자릅니다. 종 사이에 실제로 다른 역위나 전좌까지 잘릴 수 있어 여기서는 꺼 두었습니다.',
                        'ntJoin does this by default. Off here, because it can also cut true inversions and translocations between the species.')),
            Field('k', T('k-mer 크기', 'k-mer size'), advanced=True, resource=True, tip=T('비워 두면 가까운 정도에 맞춥니다.', 'By closeness if empty.')),
            Field('w', T('minimizer 간격 (w)', 'Window of minimizers (w)'), advanced=True, resource=True,
                  tip=T('비워 두면 가까운 정도에 맞춥니다. 작을수록 더 많이 놓이지만 메모리를 더 씁니다.',
                        'By closeness if empty. A smaller one places more, but needs more memory.')),
            Field('weights', T('레퍼런스별 가중치', 'Weight of each reference'), advanced=True, resource=True,
                  tip=T('목록 순서대로, 예: 3 2. 비워 두면 모두 2이고, 조립 결과는 1입니다.',
                        'In the order of the list, for example: 3 2. All 2 if empty; the assembly has 1.')),
            Field('n', T('연결에 필요한 최소 가중치 (n)', 'Lowest weight of a connection (n)'), default='2', advanced=True, resource=True),
            Field('min_gap', T('빈칸 최소 길이 (bp)', 'Shortest gap (bp)'), default='20', advanced=True, resource=True),
            Field('max_gap', T('빈칸 최대 길이 (bp)', 'Longest gap (bp)'), default='100000', advanced=True, resource=True,
                  tip=T('0이면 제한이 없습니다.', 'No limit if 0.')),
        ]

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, ('k', 'w'), threads=(1, 256), k=(12, 200), w=(5, 100000), n=(1, 1000), min_gap=(1, 1000000), max_gap=(0, None))
        if 0 < int(v['max_gap']) < int(v['min_gap']):
            raise InputError(T('빈칸 최대 길이가 최소 길이보다 짧습니다.', 'The longest gap is shorter than the shortest one.'))
        self.check_files(files, v)
        weights = v['weights'].replace(',', ' ').split()
        if weights and (len(weights) != len(files) or not all(w.isascii() and w.isdigit() and 0 < int(w) <= 1000 for w in weights)):
            raise InputError(T(f'레퍼런스별 가중치는 1 이상의 정수를 레퍼런스 수({len(files)}개)만큼 넣어 주세요.',
                               f'Weight of each reference: enter whole numbers of 1 or more, as many as there are references ({len(files)}).'))
        return self.write_run({
            'genome': v['genome'], 'references': files, 'closeness': v['closeness'], 'threads': int(v['threads']), 'cut': v['cut'],
            'k': int(v['k'] or 0), 'w': int(v['w'] or 0), 'weights': [int(w) for w in weights], 'n': int(v['n']),
            'min_gap': int(v['min_gap']), 'max_gap': int(v['max_gap'])}, outdir, restart)
