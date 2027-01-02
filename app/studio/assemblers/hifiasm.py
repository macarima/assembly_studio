import os
import re

from ..lang import T
from .base import ROOT, Field, InputError, fasta_stats
from .cfg import SIZE
from .nextpolish import head
from .steps import ScriptTool, check_numbers, split_options, stripped


def bases(text):
    """'1.2g' -> 1200000000"""
    m = re.match(r'([\d.]+)\s*([kmg]?)', text.lower())
    return round(float(m[1]) * {'': 1, 'k': 1e3, 'm': 1e6, 'g': 1e9}[m[2]])


class Hifiasm(ScriptTool):
    id = 'hifiasm'
    name = 'hifiasm'
    available = True
    out = 'hifiasm_out'

    @property
    def summary(self):
        return T('PacBio HiFi나 ONT R10 리드를 일배체형까지 나누어 조립합니다. PacBio CLR/RS와 구형 ONT(R9) 리드에는 쓸 수 없습니다. '
                 '메모리를 많이 씁니다 (예: 2~3 Gb 게놈에 70~140 GB).',
                 'Assembles PacBio HiFi or ONT R10 reads and separates the haplotypes. Not for PacBio CLR/RS and older ONT (R9) reads. '
                 'Needs much memory (for example 70 to 140 GB for a genome of 2 to 3 Gb).')

    @property
    def stages(self):
        return (
            ('count', T('k-mer 세기', 'Count k-mers')), ('correct', T('리드 교정', 'Correct reads')),
            ('overlap', T('리드 간 겹침 찾기', 'Find overlaps')), ('graph', T('그래프와 컨티그 구성', 'Build graph and contigs')),
            ('finish', T('결과 정리', 'Finish results')))

    def fields(self):
        return [
            Field('read_type', T('리드 종류', 'Read type'), 'choice', 'hifi', (
                ('hifi', 'PacBio HiFi / CCS'),
                ('ont', T('Oxford Nanopore R10 simplex (FASTQ만)', 'Oxford Nanopore R10 simplex (FASTQ only)')))),
            Field('genome', T('게놈 종류', 'Genome'), 'choice', 'het', (
                ('het', T('이배체 이상, 이형접합 (일배체형을 나눔)', 'Diploid or more, heterozygous (separates haplotypes)')),
                ('hom', T('동형접합, 반수체, 세균 (중복 제거 안 함)', 'Homozygous, haploid or bacteria (no purging)')))),
            Field('threads', T('스레드 수', 'Threads'), default='4', resource=True),
            Field('hic1', T('Hi-C 리드 R1 (선택)', 'Hi-C reads R1 (optional)'), 'files', optional=True, advanced=True,
                  tip=T('같은 시료의 Hi-C 리드가 있으면 일배체형을 염색체 길이로 나눕니다. R1과 R2를 같은 순서로 넣으세요.',
                        'With Hi-C reads of the same sample, haplotypes are separated over whole chromosomes. Add R1 and R2 in the same order.')),
            Field('hic2', T('Hi-C 리드 R2 (선택)', 'Hi-C reads R2 (optional)'), 'files', optional=True, advanced=True),
            Field('ul', T('초장 ONT 리드 (선택)', 'Ultra-long ONT reads (optional)'), 'files', optional=True, advanced=True,
                  tip=T('HiFi 리드와 함께 쓰면 긴 반복 서열을 더 많이 풉니다.', 'Together with HiFi reads, they resolve more long repeats.')),
            Field('genome_size', T('예상 반수체 게놈 크기', 'Expected haploid genome size'), advanced=True,
                  tip=T('비워 두면 k-mer로 깊이를 추정합니다. 예: 500m, 1.2g', 'If empty, the depth is estimated from k-mers. Examples: 500m, 1.2g')),
            Field('haplotypes', T('일배체형 수', 'Number of haplotypes'), default='2', advanced=True,
                  tip=T('사배체는 4처럼 넣으세요. hifiasm은 이배체에 맞춰져 있어, 배수체에서는 주 조립만 쓰고 purge_dups로 더 정리하는 것이 좋습니다.',
                        'For example 4 for a tetraploid. hifiasm is designed for diploids: with polyploids, use only the primary assembly '
                        'and purge it further with purge_dups.')),
            Field('telomere', T('텔로미어 반복 서열 (5\' 끝)', 'Telomere motif (5\' end)'), advanced=True,
                  tip=T('넣으면 텔로미어를 더 잘 남깁니다. 예: 사람 CCCTAA, 식물 대부분 CCCTAAA',
                        'Keeps more telomeres. Examples: CCCTAA for human, CCCTAAA for most plants')),
            Field('primary', T('주 조립과 나머지(alternate)로 나누기', 'Write a primary and an alternate assembly'), 'bool', False, advanced=True,
                  tip=T('켜면 일배체형 1, 2 대신 주 조립과 나머지 서열을 만듭니다.', 'If on, they replace haplotypes 1 and 2.')),
            Field('dual_scaf', T('두 일배체형으로 서로 스캐폴딩', 'Scaffold the two haplotypes along each other'), 'bool', False, advanced=True),
            Field('extra', T('hifiasm 추가 옵션', 'Additional hifiasm options'), advanced=True,
                  tip=T('예: -s 0.35 (일배체형 중복이 남을 때), -z 20 (리드 양 끝 어댑터 자르기)',
                        'Examples: -s 0.35 (if haplotig duplicates remain), -z 20 (trims adapters at both read ends)')),
            Field('deltmp', T('끝나면 중간 파일 지우기', 'Delete intermediate files at the end'), 'bool', True, advanced=True,
                  tip=T('끄면 교정한 리드와 겹침이 남습니다.', 'If off, the corrected reads and overlaps are kept.')),
        ]

    def suggest(self, files, cpus, ram_gb):
        return {'threads': str(cpus)}

    def example(self):
        reads = os.path.join(ROOT, 'examples', 'flye', 'ecoli_500kb_reads_hifi.fastq.gz')
        return ([reads], {'read_type': 'hifi', 'genome': 'hom'}) if os.path.exists(reads) else None

    def prepare(self, files, values, outdir, restart):
        v = stripped(values)
        check_numbers(self, v, threads=(1, 256), haplotypes=(1, 32))
        if v['genome_size'] and not (SIZE.match(v['genome_size']) and bases(v['genome_size'])):
            raise InputError(T('예상 게놈 크기를 확인해 주세요. 예: 4.6m, 500m, 1.2g', 'Check the expected genome size. Examples: 4.6m, 500m, 1.2g'))
        telomere = v['telomere'].upper()
        if telomere and not re.fullmatch('[ACGT]{1,32}', telomere):
            raise InputError(T('텔로미어 반복 서열에는 A, C, G, T만 32자까지 넣을 수 있습니다.', 'Telomere motif: enter up to 32 letters A, C, G and T.'))
        if len(v['hic1']) != len(v['hic2']):
            raise InputError(T('Hi-C 리드는 R1과 R2 파일을 같은 수로 넣어 주세요.', 'Hi-C reads: add as many R2 files as R1 files.'))
        if set(v['hic1']) & set(v['hic2']):
            raise InputError(T('Hi-C R1과 R2에 같은 파일이 들어 있습니다.', 'The same file is in Hi-C R1 and R2.'))
        if v['primary'] and v['hic1']:
            raise InputError(T('Hi-C 리드를 쓰면 일배체형별 결과가 나옵니다. "주 조립과 나머지로 나누기"를 꺼 주세요.',
                               'With Hi-C reads the result is one assembly per haplotype. Turn off "Write a primary and an alternate assembly".'))
        comma = [f for f in v['hic1'] + v['hic2'] + v['ul'] if ',' in f]
        if comma:
            raise InputError(T('hifiasm은 Hi-C와 초장 리드의 경로에 쉼표가 있으면 읽지 못합니다. 폴더나 파일 이름을 바꿔 주세요:\n',
                               'hifiasm cannot read Hi-C and ultra-long reads with a comma in their path. Please rename the folder or file:\n') + comma[0])
        kinds = {f: head(f) for f in files}
        for f, k in kinds.items():
            if k not in ('>', '@'):
                raise InputError(T('FASTA나 FASTQ 파일이 아닙니다:\n', 'Not a FASTA or FASTQ file:\n') + f)
            if v['read_type'] == 'ont' and k != '@':
                raise InputError(T('ONT 리드는 품질값이 있는 FASTQ 파일이어야 합니다:\n', 'ONT reads must be FASTQ files, with quality values:\n') + f)
        return self.write_run({
            'reads': files, 'read_type': v['read_type'], 'threads': int(v['threads']), 'purge': v['genome'] == 'het',
            'genome_size': bases(v['genome_size']) if v['genome_size'] else 0,
            'haplotypes': int(v['haplotypes']) if v['haplotypes'] != '2' else 0, 'hic1': v['hic1'], 'hic2': v['hic2'], 'ul': v['ul'],
            'telomere': telomere, 'primary': v['primary'], 'dual_scaf': v['dual_scaf'],
            'args': split_options(v['extra'], T('hifiasm 추가 옵션', 'Additional hifiasm options')), 'deltmp': v['deltmp']}, outdir, restart)

    def result(self, outdir):
        d = os.path.join(outdir, self.out)
        path = os.path.join(d, 'primary.fasta')
        if not os.path.exists(path):
            return None
        stats = fasta_stats(path)
        for name, label in (('hap1', ('일배체형 1', 'Haplotype 1')), ('hap2', ('일배체형 2', 'Haplotype 2')), ('alternate', ('나머지 (alternate)', 'Alternate'))):
            other = os.path.join(d, name + '.fasta')
            if os.path.exists(other):
                s = {k[1]: x for k, x in fasta_stats(other)}
                stats.append((label, f'{s["Total length"]}, N50 {s["N50"]}' if s else '0 bp'))
        return path, stats
