"""Setting files and named presets.

A setting file is the run.cfg of NextDenovo or NextPolish, or JSON written by this program
(studio.json of a run folder, or an exported preset).
"""
import json
import os
import re
import time
from collections import Counter

from .assemblers import ASSEMBLERS, InputError
from .assemblers.cfg import missing_note, parse_cfg, read_text
from .lang import T

FILE_KINDS = ('file', 'files')


class Loaded:
    """files is None if the setting file says nothing about reads (or they are not on this computer)"""

    def __init__(self, values, files=None, notes=()):
        self.values, self.files, self.notes = values, files, list(notes)


def clean(assembler, values):
    """only fields that exist, with values of the right type"""
    out = {}
    for f in assembler.fields():
        if f.key not in values:
            continue
        v = values[f.key]
        if f.kind == 'bool':
            ok = isinstance(v, bool)
        elif f.kind == 'choice':
            ok = v in [c[0] for c in f.choices]
        elif f.kind == 'files':
            ok = isinstance(v, list) and all(isinstance(x, str) for x in v)
        else:
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                v = str(v)
            ok = isinstance(v, str)
        if ok:
            out[f.key] = v
    return out


def without_files(assembler, values):
    kinds = {f.key: f.kind for f in assembler.fields()}
    return {k: v for k, v in values.items() if kinds.get(k) not in FILE_KINDS}


def other_tool(tool_id, assembler):
    """InputError if a setting file belongs to another tool"""
    if tool_id != assembler.id:
        name = next((a.name for a in ASSEMBLERS if a.id == tool_id), None)
        if not name:
            raise InputError(T('이 프로그램에서 쓸 수 있는 설정 파일이 아닙니다.', 'This setting file is not for this program.'))
        raise InputError(T(f'{name} 설정 파일입니다. 왼쪽에서 {name} 항목을 고른 뒤 불러와 주세요.',
                           f'This is a setting file of {name}. Select {name} on the left, then load it.'))


def load_file(path, assembler, fit=False):
    """fit: leave out what depends on the computer (jobs, threads, memory), so that suggestions fill it in"""
    try:
        text = read_text(path)
    except OSError as e:
        raise InputError(T(f'설정 파일을 읽지 못했습니다.\n{e}', f'Could not read the setting file.\n{e}')) from None
    if text.lstrip().startswith('{'):
        return load_json(text, assembler, fit)
    cfg = parse_cfg(text)
    tool = Counter({a.id: len(set(a.cfg_names) & set(cfg)) for a in ASSEMBLERS if a.cfg_names}).most_common(1)[0]
    if not tool[1]:
        raise InputError(T('설정 파일에서 읽을 수 있는 항목을 찾지 못했습니다.\n'
                           'NextDenovo와 NextPolish의 run.cfg, 또는 이 프로그램에서 저장한 .json 파일을 골라 주세요.',
                           'No usable items were found in the setting file.\n'
                           'Choose a run.cfg of NextDenovo or NextPolish, or a .json file saved by this program.'))
    other_tool(tool[0], assembler)
    values, files, notes = assembler.from_cfg(cfg, os.path.dirname(os.path.abspath(path)), fit)
    return Loaded(clean(assembler, values), files, notes)


def load_json(text, assembler, fit):
    try:
        d = json.loads(text)
        tool, values, files = d['assembler'], d['values'], d.get('files')
        if not isinstance(values, dict) or not (files is None or isinstance(files, list)):
            raise ValueError
    except (ValueError, KeyError, RecursionError):
        raise InputError(T('이 프로그램에서 저장한 설정 파일이 아니거나 내용이 손상되었습니다.',
                           'This file was not saved by this program, or it is damaged.')) from None
    other_tool(tool, assembler)
    values, notes = clean(assembler, values), []
    if fit:
        for k in assembler.suggest([], 4, 16):
            values.pop(k, None)
    if files is not None:
        files = [f for f in files if isinstance(f, str)]
    lost = []
    for key, paths in [(None, files)] + [(f.key, values.get(f.key)) for f in assembler.fields() if f.kind in FILE_KINDS]:
        many = isinstance(paths, list)
        for p in list(paths if many else [paths] if paths else []):
            if not os.path.isfile(p):
                lost.append(p)
                if many:
                    paths.remove(p)
                else:
                    del values[key]
        if many and not paths and lost:  # keep what is in the form
            if key is None:
                files = None
            else:
                del values[key]
    if lost:
        notes.append(missing_note(lost))
    return Loaded(values, files, notes)


def save_file(path, assembler, values):
    write_json(path, {'assembler': assembler.id, 'values': values})


def write_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


class Presets:
    """named settings of all tools in one file of the user's profile, so that they outlive an update of the program"""

    def __init__(self, path):
        self.path = path

    def _read(self):
        try:
            with open(self.path, encoding='utf-8') as f:
                d = json.load(f)
            if isinstance(d, dict) and all(isinstance(t, dict) and all(isinstance(v, dict) for v in t.values()) for t in d.values()):
                return d
        except FileNotFoundError:
            return {}
        except ValueError:
            pass
        os.replace(self.path, f'{self.path}.damaged-{int(time.time())}')  # never write over what cannot be read
        return {}

    def all(self, assembler):
        """name -> values"""
        try:
            return dict(sorted(self._read().get(assembler.id, {}).items(), key=lambda x: x[0].casefold()))
        except OSError:
            return {}

    def save(self, assembler, name, values):
        d = self._read()
        d.setdefault(assembler.id, {})[name] = values
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        write_json(self.path, d)

    def delete(self, assembler, name):
        d = self._read()
        d.get(assembler.id, {}).pop(name, None)
        write_json(self.path, d)
