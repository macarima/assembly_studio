from .base import Assembler, InputError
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
SECTIONS = ('preprocess', '전처리', 'Preprocessing'), ('assembly', '조립', 'Assembly'), ('polish', '다듬기 (Polishing)', 'Polishing')
