"""Where BUSCO's part of the window keeps its settings and list of jobs."""
import json
import os

from ..settings import write_json

HOME = os.path.expanduser('~')


def folder():
    from ..window import profile
    return os.path.dirname(profile('x'))


def path(name, old=False):
    """our file, or the one of BUSCO Studio, which this part replaces"""
    if old:
        return os.path.join(os.path.dirname(folder()), 'BuscoStudio', name + '.json')
    return os.path.join(folder(), {'settings': 'busco.json', 'jobs': 'busco-jobs.json'}[name])


def load(name, default):
    for p in (path(name), path(name, old=True)):
        try:
            with open(p, encoding='utf-8') as f:
                data = json.load(f)
            return data if isinstance(data, type(default)) else default
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            break
    return default


def save(name, data):
    os.makedirs(folder(), exist_ok=True)
    write_json(path(name), data)


def data_folder():
    old = os.path.join(HOME, 'BuscoStudio', 'datasets')
    return old if os.path.isdir(old) else os.path.join(HOME, 'AssemblyStudio', 'busco-datasets')
