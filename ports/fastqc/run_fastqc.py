"""Runs FastQC on any number of files and writes an overview of all reports.

  python run_fastqc.py run.json

run.json: files (list), threads, and optionally memory (MB per file read at the same time), nogroup, min_length,
adapters (file), lang (ko|en, for the overview). The output goes to fastqc_out/ next to run.json. Files that already
have a complete report are skipped when it is started again.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
import zipfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from steps import WIN, Throttle, fail, main, progress, run, say  # noqa: E402

ENDINGS = r'\.gz$', r'\.bz2$', r'\.txt$', r'\.fastq$', r'\.fq$', r'\.csfastq$', r'\.sam$', r'\.bam$', r'\.ubam$'


def report_name(path):
    """as OfflineRunner.java makes it, without _fastqc.html"""
    name = os.path.basename(path)
    for e in ENDINGS:
        name = re.sub(e, '', name)
    return name


def batches(files):
    """-> [(folder, files)]: files whose reports would have the same name go to different folders"""
    out = []
    for f in files:
        name = report_name(f).lower()
        for folder, group, names in out:
            if name not in names:
                break
        else:
            folder, group, names = '.' if not out else str(len(out) + 1), [], set()
            out.append((folder, group, names))
        group.append(f)
        names.add(name)
    return [(folder, group) for folder, group, _ in out]


def read_report(folder, path):
    """-> ({test: PASS|WARN|FAIL}, {name: value} of the basic statistics) or None if there is no complete report"""
    base = os.path.join(folder, report_name(path) + '_fastqc')
    try:
        with zipfile.ZipFile(base + '.zip') as z:
            inner = next(n for n in z.namelist() if n.endswith('/summary.txt'))
            tests = [line.split('\t') for line in z.read(inner).decode('utf-8', 'replace').splitlines()]
            data = z.read(inner.replace('summary.txt', 'fastqc_data.txt')).decode('utf-8', 'replace')
        if not os.path.getsize(base + '.html'):
            return None
    except (OSError, zipfile.BadZipFile, StopIteration, KeyError):
        return None
    basic = dict(line.split('\t')[:2] for line in data.split('>>END_MODULE')[0].splitlines()[2:] if '\t' in line)
    return {t[1]: t[0] for t in tests if len(t) > 1}, basic


def plain_copy():
    jar = os.path.join(HERE, 'fastqc.jar')
    with open(jar, 'rb') as f:
        name = 'fastqc-' + hashlib.sha256(f.read()).hexdigest()[:12]
    for base in (os.environ.get('LOCALAPPDATA'), os.environ.get('PROGRAMDATA')):
        if not base or not base.isascii() or not os.path.isdir(base):
            continue
        copy = os.path.join(base, 'AssemblyStudio', name)
        if os.path.isdir(copy):
            return copy
        part = f'{copy}.{os.getpid()}'
        try:
            say('copying Java to ' + copy)
            for d in ('jre', 'lib'):
                shutil.copytree(os.path.join(HERE, d), os.path.join(part, d), copy_function=shutil.copyfile)
            shutil.copyfile(jar, os.path.join(part, 'fastqc.jar'))
            os.rename(part, copy)
            return copy
        except OSError as e:
            shutil.rmtree(part, ignore_errors=True)
            if os.path.isdir(copy):  # another run was faster
                return copy
            say(str(e))
    fail('Java cannot start from this folder. Move the program to a folder whose name has only English letters: ' + HERE)


def java():
    """-> (program, folder of the engine), in a form that Java can handle"""
    folder = HERE
    if WIN and not HERE.isascii():
        # java.exe finds its files through its own path in the code page of the computer, which cannot hold every name:
        # work from a copy (50 MB, made once) in a folder with a plain name
        folder = plain_copy()
    exe = os.path.join(folder, 'jre', 'bin', 'java' + ('.exe' if WIN else ''))
    return (exe if os.path.exists(exe) else 'java'), folder


def overview(done, lang):
    """index.html: one row for each file, one column for each test"""
    ko = lang == 'ko'
    tests = list(dict.fromkeys(t for _, _, (r, _) in done for t in r))
    mark = {'PASS': ('ok', '✓', '통과' if ko else 'Pass'), 'WARN': ('warn', '!', '주의' if ko else 'Warning'),
            'FAIL': ('bad', '✕', '실패' if ko else 'Fail')}
    esc = html.escape
    rows = []
    for folder, path, (result, basic) in done:
        link = '/'.join(x for x in (folder.strip('.'), report_name(path) + '_fastqc.html') if x)
        cells = ''
        for t in tests:
            cls, sign, text = mark.get(result.get(t), ('', '–', '–'))
            cells += f'<td class="{cls}" title="{esc(t)}: {text}"><b>{sign}</b> {text}</td>'
        rows.append(f'<tr><th><a href="{quote(link)}">{esc(os.path.basename(path))}</a></th>'
                    f'<td class="n">{int(basic.get("Total Sequences") or 0):,}</td><td class="n">{esc(basic.get("Sequence length", ""))}</td>'
                    f'<td class="n">{esc(basic.get("%GC", ""))} %</td>{cells}</tr>')
    title = 'FastQC 결과 모음' if ko else 'FastQC overview'
    note = ('파일 이름을 누르면 자세한 보고서가 열립니다. "주의"와 "실패"는 일반적인 전체 게놈 숏리드를 기준으로 한 것이라, '
            '롱리드나 RNA-seq에서는 정상이어도 나올 수 있습니다.' if ko else
            'Click a file name for its full report. Warnings and failures are judged by what is usual for whole-genome short '
            'reads: long reads or RNA-seq can show them although the data are fine.')
    head = ('파일', '리드 수', '리드 길이', 'GC') if ko else ('File', 'Reads', 'Read length', 'GC')
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(f'''<!DOCTYPE html><html lang="{lang}"><meta charset="utf-8"><title>{title}</title><style>
:root{{color-scheme:light dark;--bg:#fff;--ink:#191919;--dim:#666;--line:#e7e7e7;--ok:#0aac23;--warn:#fbb315;--bad:#dc3c3d}}
@media (prefers-color-scheme:dark){{:root{{--bg:#191919;--ink:#efefef;--dim:#9c9c9c;--line:#303030}}}}
body{{font:14px system-ui,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;background:var(--bg);color:var(--ink);margin:32px}}
p{{color:var(--dim);max-width:70em}} .scroll{{overflow-x:auto}} table{{border-collapse:collapse}}
th,td{{border-bottom:1px solid var(--line);padding:7px 10px;text-align:left;white-space:nowrap;font-weight:400}}
thead th{{white-space:normal;vertical-align:bottom;color:var(--dim);min-width:5em}} .n{{text-align:right;font-variant-numeric:tabular-nums}}
td b{{display:inline-block;width:1.4em;height:1.4em;line-height:1.4em;border-radius:50%;text-align:center;color:#fff}}
.ok b{{background:var(--ok)}} .warn b{{background:var(--warn);color:#0b0b0b}} .bad b{{background:var(--bad)}} a{{color:inherit}}
</style><h1>{title}</h1><p>{note}</p><div class="scroll"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}{"".join(f"<th>{esc(t)}</th>" for t in tests)}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></div></html>
''')


def steps(c):
    exe, folder = java()
    todo = batches(c['files'])
    total = len(c['files'])
    ready = {(d, f) for d, group in todo for f in group if read_report(d, f)}
    share = {}
    tick = Throttle('fastqc')

    def watch(line):
        if m := re.match(r'(?:Approx |Still going at )(\d+)% complete for (.*)', line):
            share[m[2]] = min(99, int(m[1]))
        elif m := re.match(r'Analysis complete for (.*)', line):
            share[m[1]] = 100
            say('done: ' + m[1])
        elif re.match(r'Failed to process|Skipping |Exception|java\.|uk\.ac', line):
            say(line)
            return
        else:
            return
        tick(len(ready) * 100 + sum(share.values()), total * 100)

    progress('fastqc', len(ready), total)
    for n, (out, group) in enumerate(todo, 1):
        group = [f for f in group if (out, f) not in ready]
        if not group:
            continue
        os.makedirs(out, exist_ok=True)
        args = {'output_dir': os.path.abspath(out), 'threads': c['threads'], 'nogroup': str(bool(c.get('nogroup'))).lower()}
        if c.get('min_length'):
            args['min_length'] = c['min_length']
        if c.get('adapters'):
            args['adapter_file'] = c['adapters']
        with open('fastqc.args', 'w', encoding='utf-8', newline='\n') as f:
            f.writelines(f'-Dfastqc.{k}={v}\n' for k, v in args.items())
            f.writelines(x + '\n' for x in group)
        # as in the fastqc script: memory for each file that is read at the same time
        memory = c.get('memory', 512) * min(len(group), max(1, c['threads'] // 4))
        env = {'FASTQC_ARGS': os.path.abspath('fastqc.args'), 'JAVA_TOOL_OPTIONS': None, '_JAVA_OPTIONS': None}
        if sys.platform.startswith('linux'):
            env['LC_ALL'] = 'C.UTF-8'
        share.clear()
        run([exe, f'-Xmx{memory}m', '-XX:+ExitOnOutOfMemoryError', '-XX:ParallelGCThreads=1', '-XX:-UsePerfData', '-Djava.awt.headless=true',
             '-jar', 'fastqc.jar'], f'fastqc{n}.log', watch, env=env, cwd=folder)
        ready |= {(out, f) for f in group}
    done = [(d, f, read_report(d, f)) for d, group in todo for f in group]
    missing = [f for _, f, r in done if not r]
    if missing:
        fail('no report for: ' + ', '.join(missing), 'fastqc1.log')
    overview(done, c.get('lang', 'en'))
    with open('result.json', 'w', encoding='utf-8') as f:  # what the window shows
        first = os.path.join(done[0][0], report_name(done[0][1]) + '_fastqc.html')
        json.dump({'page': 'index.html' if len(done) > 1 else os.path.normpath(first), 'files': [
            {'name': os.path.basename(p), **{k: list(tests.values()).count(k) for k in ('PASS', 'WARN', 'FAIL')}} for _, p, (tests, _) in done]},
            f, ensure_ascii=False, indent=1)
    progress('fastqc', total, total)
    say('result: ' + os.path.abspath('index.html'))


if __name__ == '__main__':
    sys.exit(main(steps, 'fastqc_out'))
