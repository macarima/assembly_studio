"""Self-contained HTML report for one or more finished runs."""
import datetime
import html
import os

from ..lang import T, language
from .jobs import MODES, load_result, load_table

PARTS = (('S', ('완전 · 단일', 'Complete, single copy'), 'Single copy', '#6aabf1'),
         ('D', ('완전 · 중복', 'Complete, duplicated'), 'Multi copy', '#1757ac'),
         ('F', ('조각', 'Fragmented'), 'Fragmented', '#f2a600'), ('M', ('없음', 'Missing'), 'Missing', '#ec4647'))
STATS = (('Total length', ('전체 길이 (bp)', 'Total length (bp)')), ('Number of scaffolds', ('스캐폴드 수', 'Scaffolds')),
         ('Number of contigs', ('컨티그 수', 'Contigs')), ('Scaffold N50', ('스캐폴드 N50 (bp)', 'Scaffold N50 (bp)')),
         ('Contigs N50', ('컨티그 N50 (bp)', 'Contig N50 (bp)')), ('Percent gaps', ('갭 비율', 'Gaps')))
PREDICTOR = {'miniprot': 'miniprot', 'metaeuk': 'MetaEuk', 'prodigal': 'Prodigal', 'augustus': 'Augustus'}

CSS = '''
:root{color-scheme:light;--ink:#191919;--sub:#666;--line:#e2e2e2;--s:#6aabf1;--d:#1757ac;--f:#f2a600;--m:#ec4647}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:15px/1.6 "Malgun Gothic","Apple SD Gothic Neo","Noto Sans KR",sans-serif}
main{max-width:960px;margin:0 auto;padding:40px 24px 64px}
h1{font-size:26px;line-height:1.3;margin:0 0 4px}h2{font-size:20px;margin:0 0 2px;overflow-wrap:anywhere}h3{font-size:15px;margin:24px 0 8px}
p{margin:0 0 8px}.sub{color:var(--sub)}a{color:#1b64be}
section{border-top:1px solid var(--line);margin-top:36px;padding-top:28px}
.legend{display:flex;flex-wrap:wrap;gap:4px 20px;margin:20px 0 12px;font-size:14px}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.cmp{display:grid;grid-template-columns:minmax(90px,220px) 1fr auto;gap:10px 14px;align-items:center}
.cmp .n{overflow-wrap:anywhere;line-height:1.35}.cmp .v{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
.bar{display:flex;gap:2px;height:22px;border-radius:4px;overflow:hidden}.big .bar{height:30px}
.bar span{min-width:2px;outline-offset:-2px}.bar span:hover,.bar span:focus{filter:brightness(1.1);outline:2px solid var(--ink)}
.S{background:var(--s)}.D{background:var(--d)}.F{background:var(--f)}.M{background:var(--m)}
.head{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 16px;margin:18px 0 10px}
.hero{font-size:44px;font-weight:700;line-height:1.1}.code{font-family:Consolas,Menlo,monospace;font-size:14px;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}
th{color:var(--sub);font-weight:500}td.r,th.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:0 40px}.two th{width:44%}
td i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:8px}
details{margin-top:12px}summary{cursor:pointer;font-weight:600}.scroll{max-height:420px;overflow:auto;margin-top:8px}
#tip{position:fixed;pointer-events:none;background:#191919;color:#fff;padding:6px 10px;border-radius:6px;font-size:13px;display:none;z-index:9;max-width:260px}
#tip b{display:block;font-size:15px}
@media(max-width:560px){.cmp{grid-template-columns:1fr auto}.cmp .bar{grid-column:1/-1;grid-row:auto}.cmp .n{grid-column:1}.cmp .v{grid-column:2;grid-row:auto}main{padding:24px 16px}}
@media print{body{-webkit-print-color-adjust:exact;print-color-adjust:exact;font-size:12px}main{max-width:none;padding:0}section{break-before:page;border:0;margin:0}.scroll{max-height:none;overflow:visible}#tip{display:none!important}}
'''
JS = '''
const t=document.getElementById('tip');
function show(e,x,y){const b=document.createElement('b');b.textContent=e.dataset.v;t.replaceChildren(b,document.createTextNode(e.dataset.k));
t.style.display='block';const w=t.offsetWidth,h=t.offsetHeight;t.style.left=Math.max(4,Math.min(x+12,innerWidth-w-4))+'px';t.style.top=Math.max(4,y-h-12)+'px'}
document.querySelectorAll('.bar span').forEach(e=>{e.addEventListener('pointermove',v=>show(e,v.clientX,v.clientY));
e.addEventListener('focus',()=>{const r=e.getBoundingClientRect();show(e,r.left,r.top)});
for(const n of['pointerleave','blur'])e.addEventListener(n,()=>t.style.display='none')});
'''


def esc(x):
    return html.escape(str(x), quote=True)


def counts(res):
    r = res['results']
    return {k: int(r[f'{key} BUSCOs']) for k, _, key, _ in PARTS}, int(r['n_markers'])


def pct(n, total):
    return f'{100 * n / total:.1f}%' if total else '-'


def part_percent(res, k):
    """BUSCO's own rounded value, so that the report and short_summary.txt agree"""
    if k == 'M':
        return f'{float(res["results"]["Missing percentage"]):.1f}%'
    return f'{float(res["results"][{"S": "Single copy", "D": "Multi copy", "F": "Fragmented"}[k] + " percentage"]):.1f}%'


def complete(res):
    return f'{float(res["results"]["Complete percentage"]):.1f}%'


def number(v):
    try:
        return f'{int(v):,}'
    except ValueError:
        return str(v)


def bar(res):
    c, n = counts(res)
    return '<div class="bar">' + ''.join(
        f'<span class="{k}" style="flex:{c[k]} 1 0" tabindex="0" role="img" aria-label="{T(*label)} {part_percent(res, k)}" '
        f'data-v="{part_percent(res, k)}" data-k="{T(*label)} ({k}) · {c[k]:,} / {n:,}"></span>' for k, label, _, _ in PARTS if c[k]) + '</div>'


def rows(pairs):
    return '<table>' + ''.join(f'<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in pairs if v not in ('', None)) + '</table>'


def link(row):
    return f'<a href="{esc(row[8])}">{esc(row[0])}</a>' if row[8].startswith('https://') else esc(row[0])


def busco_table(items, with_place):
    if not items:
        return ''
    head = f'<th>BUSCO</th><th>{T("설명", "Description")}</th>' + (
        f'<th>{T("위치", "Position")}</th><th class="r">{T("점수", "Score")}</th><th class="r">{T("길이", "Length")}</th>' if with_place else '')
    out = [f'<div class="scroll"><table><tr>{head}</tr>']
    for r in items:
        place = ''
        if with_place:
            where = r[2] + (f':{r[3]}-{r[4]} ({r[5]})' if r[3] else '')
            place = f'<td>{esc(where)}</td><td class="r">{esc(r[6])}</td><td class="r">{esc(r[7])}</td>'
        out.append(f'<tr><td>{link(r)}</td><td>{esc(r[9])}</td>{place}</tr>')
    return ''.join(out) + '</table></div>'


def section(name, res, job):
    c, n = counts(res)
    p, r, d = res['parameters'], res['results'], res['lineage_dataset']
    kind = 'genome' if 'genome' in p['mode'] else 'transcriptome' if 'tran' in p['mode'] else 'proteins'
    table = load_table(res['table'])
    desc = {x[0]: x for x in table}
    names = [(T('입력 파일', 'Input file'), os.path.basename(p['in'].replace('\\', '/'))), (T('종류', 'Type'), T(*MODES[kind])),
             (T('데이터셋', 'Dataset'), f'{d["name"]} ({d["creation_date"]})'), (T('데이터셋의 게놈 수', 'Genomes in the dataset'), number(d['number_of_species'])),
             (T('유전자 예측', 'Gene prediction'), PREDICTOR.get(p.get('gene_predictor'), p.get('gene_predictor', '')))]
    if job:
        names.append((T('끝난 시각', 'Finished'), job.finished))
        names.append((T('걸린 시간', 'Time'), T(f'{int(job.seconds // 60)}분 {int(job.seconds % 60)}초', f'{int(job.seconds // 60)} min {int(job.seconds % 60)} s')
                      if job.seconds else ''))
    out = [f'<section class="big"><h2>{esc(name)}</h2><p class="sub">{esc(d["name"])} · {esc(T(*MODES[kind]))}</p>',
           f'<div class="head"><span class="hero">{complete(res)}</span><span>'
           + T(f'완전한 BUSCO {c["S"] + c["D"]:,}개 / 전체 {n:,}개', f'{c["S"] + c["D"]:,} of {n:,} BUSCOs complete') + '</span></div>',
           bar(res), f'<p class="code" style="margin-top:12px">{esc(r["one_line_summary"].strip())}</p>',
           f'<table><tr><th>{T("구분", "Group")}</th><th class="r">{T("개수", "Count")}</th><th class="r">{T("비율", "Share")}</th></tr>']
    for k, label, _, _ in PARTS:
        out.append(f'<tr><td><i class="{k}"></i>{T(*label)} ({k})</td><td class="r">{c[k]:,}</td><td class="r">{part_percent(res, k)}</td></tr>')
    out.append('</table><div class="two"><div><h3>' + T('실행 정보', 'Run') + '</h3>' + rows(names) + '</div>')
    stats = [(T(*label), number(r[k])) for k, label in STATS if k in r]
    if int(r.get('internal_stop_codon_count') or 0):
        stats.append((T('내부 종결 코돈이 있는 BUSCO', 'BUSCOs with internal stop codons'), number(r['internal_stop_codon_count'])))
    if stats:
        out.append('<div><h3>' + T('조립 통계', 'Assembly statistics') + '</h3>' + rows(stats) + '</div>')
    out.append('</div>')
    groups = (('Fragmented', T('조각난 BUSCO', 'Fragmented BUSCOs'), True), ('Duplicated', T('중복된 BUSCO', 'Duplicated BUSCOs'), True),
              ('Missing', T('찾지 못한 BUSCO', 'Missing BUSCOs'), False))
    for status, title, place in groups:
        items = [x for x in table if x[1] == status]
        if items:
            unique = len({x[0] for x in items})
            out.append(f'<details><summary>{title}: {unique:,}</summary>{busco_table(items, place)}</details>')
    v = [('BUSCO', res['versions'].get('busco'))] + [
        (k, x) for k, x in res['versions'].items() if k not in ('busco', 'python') and x not in (None, 'None')]
    out.append('<details><summary>' + T('프로그램 버전', 'Program versions') + '</summary>' + rows(v) + '</details></section>')
    return ''.join(out)


def build(items):
    """items: [(name, folder, Job or None)] -> HTML text; runs without a readable result are left out"""
    found = [(n, r, j) for n, r, j in ((n, load_result(f), j) for n, f, j in items) if r]
    if not found:
        raise ValueError(T('읽을 수 있는 BUSCO 결과가 없습니다.', 'There is no BUSCO result that can be read.'))
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
    title = T('BUSCO 결과 리포트', 'BUSCO report')
    out = [f'<!DOCTYPE html><html lang="{language()}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           f'<title>{title}</title><style>{CSS}</style></head><body><main><h1>{title}</h1>',
           f'<p class="sub">{now} · {T(f"작업 {len(found)}개", f"{len(found)} job" + "s" * (len(found) > 1))}</p><div class="legend">',
           ''.join(f'<span><i class="{k}"></i>{T(*label)} ({k})</span>' for k, label, _, _ in PARTS), '</div>']
    if len(found) > 1:
        out.append('<div class="cmp">')
        for n, r, _ in found:
            out.append(f'<div class="n">{esc(n)}<br><span class="sub">{esc(r["lineage_dataset"]["name"])}</span></div>{bar(r)}<div class="v">C {complete(r)}</div>')
        out.append('</div>')
        if len({r['lineage_dataset']['name'] for _, r, _ in found}) > 1:
            out.append('<p class="sub" style="margin-top:12px">' + T(
                '데이터셋이 서로 다른 작업은 비율을 그대로 비교하기 어렵습니다.',
                'Percentages of jobs with different datasets cannot be compared directly.') + '</p>')
    out += [section(n, r, j) for n, r, j in found]
    cite = 'https://gitlab.com/ezlab/busco#how-to-cite-busco'
    out.append('<section><p class="sub">' + T(
        '완전(C)은 단일(S)과 중복(D)을 합한 값입니다. Assembly Studio에서 BUSCO로 분석했습니다. '
        f'논문에 쓸 때는 <a href="{cite}">BUSCO 인용 방법</a>을 확인해 주세요.',
        'Complete (C) is the sum of single copy (S) and duplicated (D). Made with BUSCO in Assembly Studio. '
        f'For a publication, see <a href="{cite}">how to cite BUSCO</a>.') + '</p></section>')
    out.append(f'</main><div id="tip"></div><script>{JS}</script></body></html>')
    return ''.join(out)


def write(items, path):
    text = build(items)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
