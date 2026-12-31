import os

from ..lang import T
from .base import Assembler


class Busco(Assembler):
    """Not an assembler: it has a page of its own (studio/busco/page.py) with a queue of jobs."""
    id = 'busco'
    name = 'BUSCO'
    section = 'assess'

    @property
    def available(self):  # not part of the version for Intel Macs
        return os.path.exists(os.path.join(self.engine_dir(), 'run_busco.py'))

    @property
    def job(self):
        return T('완성도 평가', 'Assessment')

    @property
    def summary(self):
        return T('게놈, 단백질, 전사체에 있어야 할 단일 복사 유전자가 얼마나 들어 있는지로 완성도를 평가합니다. 여러 작업을 차례로 실행합니다.',
                 'Measures how complete a genome, protein set or transcriptome is by the single-copy genes that it should hold. Runs jobs one after another.')

    @property
    def go_on_label(self):
        return T('BUSCO로 완성도 평가', 'Assess with BUSCO')

    def follows(self, other):
        return other.section in ('assembly', 'polish', 'postprocess')

    def from_run(self, other, files, values, result):
        return [result], {'name': other.id}
