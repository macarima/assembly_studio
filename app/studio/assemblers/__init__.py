from .base import Assembler, InputError
from .flye import Flye
from .nextdenovo import NextDenovo
from .nextpolish import NextPolish
from .wtdbg2 import Wtdbg2

ASSEMBLERS = [NextDenovo(), NextPolish(), Wtdbg2(), Flye()]
