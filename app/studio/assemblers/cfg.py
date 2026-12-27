"""run.cfg of NextDenovo and NextPolish: reading a user's file, and the lines a user adds to ours.

The engines ignore the [sections] and let the last line of a name win, so lines that the form has no field for
can be appended as they are.
"""
import os
import re
from collections import Counter

from ..lang import T
from .base import InputError

LINE = re.compile(r'([^;\s=:]+)\s*[=:]\s*([^;#\n]+)(\s*|#.*)$')  # as in config_parser.py of the engines
SIZE = re.compile(r'^\d+(\.\d+)?\s*[kKmMgG]?[bB]?$')
# decided by the window (output folder, resuming) or meant for a cluster
RESERVED = ('job_type', 'job_prefix', 'rewrite', 'workdir', 'use_drmaa', 'submit', 'kill', 'check_alive', 'job_id_regex',
            'usetempdir', 'nodelist', 'cluster_options')
QUIET = ('job_prefix', 'rewrite', 'workdir')  # not worth a message


def extra_tip(example):
    return T(f'위에 칸이 없는 항목을 한 줄에 하나씩 "이름 = 값"으로 적습니다. 예: {example}\n'
             '위의 칸과 같은 항목을 적으면 여기 적은 값을 씁니다.',
             f'Items without a field above, one "name = value" per line. Example: {example}\n'
             'If an item also has a field above, the value given here is used.')


def read_text(path):
    if os.path.getsize(path) > 5e6:
        raise InputError(T('설정 파일이 아닌 것 같습니다. 파일이 너무 큽니다.', 'This does not look like a setting file: it is too large.'))
    with open(path, 'rb') as f:
        data = f.read()
    for enc in ('utf-8-sig', 'cp949'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    raise InputError(T('설정 파일이 아니거나, 글자 인코딩을 알 수 없습니다.', 'This is not a setting file, or its text encoding is unknown.'))


def parse_cfg(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        m = None if line.startswith('#') else LINE.search(line)
        if m and m[2].strip():
            out[m[1]] = m[2].strip()
    return out


def extra_lines(text, reserved):
    """the field for additional lines -> {name: value}"""
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#') or re.fullmatch(r'\[[^\]]*\](\s*#.*)?', line):
            continue
        m = LINE.match(line)
        if not m or not m[2].strip():
            raise InputError(T(f'run.cfg 추가 항목은 "이름 = 값" 형식으로 적어 주세요:\n{line}',
                               f'Write additional run.cfg items as "name = value":\n{line}'))
        if m[1] in reserved:
            raise InputError(T(f'run.cfg 추가 항목에 쓸 수 없는 이름입니다: {m[1]}\n이 프로그램이 창에서 고른 값으로 정합니다.',
                               f'This name cannot be used in the additional run.cfg items: {m[1]}\n'
                               'The program sets it from what you choose in the window.'))
        out[m[1]] = m[2].strip()
    return out


def is_yes(value):
    return value.lower() not in ('no', '0', 'false')


def take(tokens, option):
    """remove "option value" from the list; -> value or None"""
    if option not in tokens:
        return None
    i = tokens.index(option)
    value = tokens[i + 1] if i + 1 < len(tokens) else None
    del tokens[i:i + 2]
    return value


def missing_note(paths):
    n = len(paths) - 3
    more = T(f'\n  외 {n}개', f'\n  and {n} more') if n > 0 else ''
    return T('이 컴퓨터에서 찾지 못한 파일입니다. 직접 추가해 주세요:\n',
             'Files not found on this computer. Please add them yourself:\n') + '\n'.join('  ' + p for p in paths[:3]) + more


def most_common(items):
    items = [x for x in items if x is not None]
    return Counter(items).most_common(1)[0][0] if items else None


def numbers(option, *texts):
    """every whole number given to an option in the texts"""
    return [int(x) for t in texts for x in re.findall(rf'(?<!\S){option}\s+(\d+)', t)]


class CfgImport:
    """one run.cfg on its way into the form: what fits a field goes to `values`, the rest stays as lines"""

    def __init__(self, cfg, base):
        self.cfg, self.base = cfg, base
        self.left = dict(cfg)
        self.values, self.notes, self.lost = {}, [], []  # lost: paths that are not on this computer

    def pop(self, key):
        return self.left.pop(key, None)

    def field(self, key, name, ok, convert=lambda x: x):
        """value of the form field `name`, if the form accepts it"""
        x = self.left.get(key)
        if x is not None and ok(x):
            self.values[name] = convert(self.left.pop(key))

    def path(self, p):
        """-> existing path on this computer or None"""
        full = os.path.normpath(os.path.join(self.base, p))
        if os.path.isfile(full):
            return full
        near = os.path.join(self.base, re.split(r'[\\/]', p)[-1])  # copied next to the cfg from another computer
        if os.path.isfile(near):
            return near
        self.lost.append(p)
        return None

    def fofn(self, key):
        """-> files of a list of files; None if none of them is here"""
        name = self.pop(key)
        path = name and self.path(name)
        if not path:
            return None
        here = CfgImport({}, os.path.dirname(path))
        lines = [l.strip() for l in read_text(path).splitlines()]
        found = [here.path(l) for l in lines if l and not l.startswith('#')]
        self.lost += here.lost
        return [f for f in found if f] or None

    def finish(self):
        """turn what is left into lines, and tell the user"""
        unused = []
        for k in [k for k in self.left if k in RESERVED or k == 'rerun']:
            v = self.left.pop(k)
            if not (k in QUIET or (k, v) == ('job_type', 'local') or (k == 'use_drmaa' and not is_yes(v))):
                unused.append(k)
        lines = [f'{k} = {v}' for k, v in self.left.items()]
        if lines:
            self.values['cfg_extra'] = '\n'.join(lines)
            self.notes.append(T('칸에 맞지 않는 항목은 고급 설정의 [run.cfg 추가 항목]에 그대로 넣었습니다:\n',
                                'Items that fit no field were put unchanged into [Additional run.cfg items] '
                                'in the advanced settings:\n') + '\n'.join('  ' + l for l in lines))
        if unused:
            self.notes.append(T('이 프로그램이 정하는 항목이라 쓰지 않은 것: ',
                                'Not used, because the program sets them itself: ') + ', '.join(unused))
