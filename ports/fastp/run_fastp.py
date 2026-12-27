"""Runs fastp on one or more samples, one after the other.

  python run_fastp.py run.json

run.json: samples (list of {name, in1, out1, in2, out2}; in2 and out2 only for pairs), threads, args (list, further fastp
options), lang (ko|en, for the overview). The output goes to fastp_out/ next to run.json. Finished samples are skipped
when it is started again.
"""
import html
import json
import os
import sys
import threading
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'common'))
from steps import Throttle, main, program, progress, run, say  # noqa: E402

ONLINE = "<script src='https://opengene.org/plotly-1.2.0.min.js'></script>"


def offline(path):
    """fastp's report loads its plot library from the internet; put it into the page instead"""
    with open(path, encoding='utf-8', errors='replace') as f:
        page = f.read()
    with open(os.path.join(HERE, 'report', 'plotly-1.2.0.min.js'), encoding='utf-8') as f:
        script = f.read()
    with open(path, 'w', encoding='utf-8') as f:
        f.write(page.replace(ONLINE, '<script>' + script.replace('</script', r'<\/script') + '</script>', 1))


def clean(c, s, tick, before):
    size = sum(os.path.getsize(s[k]) for k in ('in1', 'in2') if s.get(k))
    outs = [s[k] for k in ('out1', 'out2') if s.get(k)]
    argv = [program(__file__, 'fastp'), '-i', s['in1'], '-o', 'part.' + s['out1']]
    if s.get('in2'):
        argv += ['-I', s['in2'], '-O', 'part.' + s['out2']]
    argv += ['-j', s['name'] + '.json', '-h', s['name'] + '.html', '-R', 'fastp report: ' + s['name'], '-w', str(c['threads']), *c.get('args', [])]
    end = threading.Event()

    def look():  # fastp does not say how far it is: compare the size of input and output
        while not end.wait(2):
            done = sum(os.path.getsize('part.' + o) for o in outs if os.path.exists('part.' + o))
            tick(before + min(98, int(100 * done / max(1, size))), 100 * len(c['samples']))
    t = threading.Thread(target=look)
    t.start()
    try:
        run(argv, s['name'] + '.log', lambda line: say('ERROR: ' + line[7:]) if line.startswith('ERROR: ') else None)
    finally:
        end.set()
        t.join()
    offline(s['name'] + '.html')
    for o in outs:
        os.replace('part.' + o, o)


def result(c):
    """what the window shows"""
    total = {k: {} for k in ('before', 'after')}
    for s in c['samples']:
        with open(s['name'] + '.json', encoding='utf-8') as f:
            d = json.load(f)['summary']
        for k in total:
            for x in ('total_reads', 'total_bases', 'q30_bases'):
                total[k][x] = total[k].get(x, 0) + d[k + '_filtering'][x]
    with open('result.json', 'w', encoding='utf-8') as f:
        json.dump({**total, 'samples': len(c['samples']), 'files': [s[k] for s in c['samples'] for k in ('out1', 'out2') if s.get(k)],
                   'page': 'index.html' if len(c['samples']) > 1 else c['samples'][0]['name'] + '.html'}, f, ensure_ascii=False, indent=1)


def overview(c):
    ko = c.get('lang') == 'ko'
    title = 'fastp 결과 모음' if ko else 'fastp overview'
    head = (('샘플', '리드 (전)', '리드 (후)', '염기 (전)', '염기 (후)', 'Q30 (전)', 'Q30 (후)', '중복') if ko else
            ('Sample', 'Reads before', 'Reads after', 'Bases before', 'Bases after', 'Q30 before', 'Q30 after', 'Duplicates'))
    rows = ''
    for s in c['samples']:
        with open(s['name'] + '.json', encoding='utf-8') as f:
            d = json.load(f)
        a, b = d['summary']['before_filtering'], d['summary']['after_filtering']
        cells = [f'{a["total_reads"]:,}', f'{b["total_reads"]:,}', f'{a["total_bases"]:,}', f'{b["total_bases"]:,}',
                 f'{100 * a["q30_rate"]:.2f} %', f'{100 * b["q30_rate"]:.2f} %', f'{100 * d.get("duplication", {}).get("rate", 0):.2f} %']
        rows += f'<tr><th><a href="{quote(s["name"])}.html">{html.escape(s["name"])}</a></th>{"".join(f"<td>{x}</td>" for x in cells)}</tr>'
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(f'''<!DOCTYPE html><html lang="{'ko' if ko else 'en'}"><meta charset="utf-8"><title>{title}</title><style>
:root{{color-scheme:light dark;--bg:#fff;--ink:#191919;--dim:#666;--line:#e7e7e7}}
@media (prefers-color-scheme:dark){{:root{{--bg:#191919;--ink:#efefef;--dim:#9c9c9c;--line:#303030}}}}
body{{font:14px system-ui,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;background:var(--bg);color:var(--ink);margin:32px}}
table{{border-collapse:collapse}} th,td{{border-bottom:1px solid var(--line);padding:7px 12px;text-align:right;font-weight:400;font-variant-numeric:tabular-nums}}
th:first-child{{text-align:left}} thead th{{color:var(--dim)}} a{{color:inherit}}</style>
<h1>{title}</h1><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></html>
''')


def steps(c):
    n = len(c['samples'])
    tick = Throttle('fastp')
    progress('fastp', 0, n)
    for i, s in enumerate(c['samples']):
        mark = s['name'] + '.done'
        if os.path.exists(mark):
            say('skip finished sample: ' + s['name'])
        else:
            clean(c, s, tick, 100 * i)
            open(mark, 'w').close()
        progress('fastp', i + 1, n)
    overview(c)
    result(c)
    say('result: ' + os.getcwd())


if __name__ == '__main__':
    sys.exit(main(steps, 'fastp_out'))
