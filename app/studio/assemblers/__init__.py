from .base import Assembler, InputError
from .busco import Busco
from .fastp import Fastp
from .fastqc import FastQC
from .flye import Flye
from .genomescope import GenomeScope
from .nextdenovo import NextDenovo
from .nextpolish import NextPolish
from .racon import Racon
from .wtdbg2 import Wtdbg2

# in the order of a project; each names its section
ASSEMBLERS = [Fastp(), FastQC(), GenomeScope(), NextDenovo(), Wtdbg2(), Flye(), NextPolish(), Racon()]
if Busco().available:
    ASSEMBLERS.append(Busco())
SECTIONS = (('preprocess', '전처리', 'Preprocessing'), ('assembly', '조립', 'Assembly'),
            ('polish', '다듬기 (Polishing)', 'Polishing'), ('assess', '게놈 평가', 'Genome assessment'))
