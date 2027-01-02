from .base import Assembler, InputError
from .busco import Busco
from .fastp import Fastp
from .fastqc import FastQC
from .flye import Flye
from .genomescope import GenomeScope
from .hifiasm import Hifiasm
from .nextdenovo import NextDenovo
from .nextpolish import NextPolish
from .purge_dups import PurgeDups
from .racon import Racon
from .scaffold import NtJoin, RagTag
from .wtdbg2 import Wtdbg2

# in the order of a project; each names its section
ASSEMBLERS = [Fastp(), FastQC(), GenomeScope(), NextDenovo(), Wtdbg2(), Flye(), Hifiasm(), NextPolish(), Racon(), PurgeDups(),
              RagTag(), NtJoin()]
if Busco().available:
    ASSEMBLERS.append(Busco())
SECTIONS = (('preprocess', '전처리', 'Preprocessing'), ('assembly', '조립', 'Assembly'),
            ('polish', '다듬기 (Polishing)', 'Polishing'), ('postprocess', '후처리/스캐폴딩', 'Post-processing / Scaffolding'),
            ('assess', '게놈 평가', 'Genome assessment'))
# smaller headings inside a section, for tools that name one in `group`
GROUPS = {'purging': ('중복 제거 (Purging)', 'Purging'), 'scaffolding': ('스캐폴딩 (Scaffolding)', 'Scaffolding')}
