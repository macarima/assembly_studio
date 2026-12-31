"""What the tools run by a script of ours with a JSON setting file have in common (fastp, FastQC, GenomeScope, Racon, purge_dups)."""
import json
import os
import re
import shlex

from ..lang import T, language
from .base import Assembler, InputError, python_exe

DONE_FILE = 'result.json'


class ScriptTool(Assembler):
    out = ''  # folder of the results

    @property
    def work(self):
        return self.out,

    def write_run(self, cfg, outdir, restart):
        """-> argv"""
        script = os.path.join(self.engine_dir(), f'run_{self.id}.py')
        if not os.path.exists(script):
            raise InputError(T(f'{self.name} 엔진을 찾을 수 없습니다. 압축을 모두 풀었는지 확인해 주세요.\n',
                               f'The {self.name} engine was not found. Make sure that the ZIP file was unpacked completely.\n') + script)
        with open(os.path.join(outdir, 'run.json'), 'w', encoding='utf-8') as f:
            json.dump({**cfg, 'lang': language(), 'restart': restart}, f, ensure_ascii=False, indent=1)
        return [python_exe(), '-X', 'utf8', '-u', script, 'run.json']

    def parse(self, line):
        m = re.search(r'\] progress (\w+) (\d+)/(\d+)$', line)
        if m:
            return 'stage', m[1], int(m[2]), int(m[3])
        m = re.search(r'\] error log: (.+)$', line)
        if m:
            return 'error_log', m[1]
        return None

    def read_result(self, outdir):
        """what the script wrote about its results, or None"""
        try:
            with open(os.path.join(outdir, self.out, DONE_FILE), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return None


def check_numbers(tool, v, optional=(), **limits):
    """InputError unless the text fields hold whole numbers within (lowest, highest)"""
    labels = {f.key: f.label for f in tool.fields()}
    for key, (low, high) in limits.items():
        if key in optional and not v[key]:
            continue
        if not (v[key].isascii() and v[key].isdigit() and low <= int(v[key]) <= (high or int(v[key]))):
            name = labels[key]
            raise InputError(T(f'{name}: {low}~{high} 사이의 정수를 입력해 주세요.', f'{name}: enter a whole number from {low} to {high}.') if high else
                             T(f'{name}: {low} 이상의 정수를 입력해 주세요.', f'{name}: enter a whole number of {low} or more.'))


def split_options(text, label):
    try:
        return shlex.split(text)
    except ValueError:
        raise InputError(T(f'{label}의 따옴표를 확인해 주세요.', f'Check the quotation marks in: {label}')) from None


def stripped(values):
    return {k: (x.strip() if isinstance(x, str) else x) for k, x in values.items()}


def example_reads(*names):
    """files of the NextPolish example, a small genome with short and long reads; None if they are not there"""
    from .base import ROOT
    files = [os.path.join(ROOT, 'examples', 'nextpolish', n) for n in names]
    return files if all(map(os.path.exists, files)) else None


SHORT = 'sreads.R1.fastq.gz', 'sreads.R2.fastq.gz'
