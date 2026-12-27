"""summary.txt, model.txt, result.json and the HTML page of a GenomeScope analysis."""
import html
import json
import math

import numpy as np


def percent(v):
    return f'{100 * float(f"{v:.6g}"):.15g}%' if math.isfinite(v) else '-'


def bases(v):
    return f'{round(v):,} bp' if math.isfinite(v) else '-'


def rows(r):
    """the table of summary.txt: (name, low, high)"""
    p = r.p
    same = 'a' * p
    yield f'Homozygous ({same})', percent(r.homo[0]), percent(r.homo[1])
    if p == 2:
        yield 'Heterozygous (ab)', percent(r.het[0]), percent(r.het[1])
    elif p > 2:
        yield f'Heterozygous (not {same})', percent(r.het[0]), percent(r.het[1])
        if p < 5:
            for name, v in r.forms:
                yield name, percent(v[0]), percent(v[1])
    yield 'Genome Haploid Length', bases(r.total[0]), bases(r.total[1])
    yield 'Genome Repeat Length', bases(r.repeat_len[0]), bases(r.repeat_len[1])
    yield 'Genome Unique Length', bases(r.unique_len[0]), bases(r.unique_len[1])
    yield 'Model Fit ', percent(r.share['all']), percent(r.share['full'])
    yield 'Read Error Rate', percent(r.error_rate), percent(r.error_rate)


def write_text(r, source, folder):
    with open('summary.txt', 'w', encoding='utf-8') as f:
        f.write(f'GenomeScope version 2.1.0 (Python port in Assembly Studio)\ninput file = {source}\noutput directory = {folder}\n'
                f'p = {r.p}\nk = {r.k}\n\n{"property":<28}  {"min":<16}  max\n')
        for name, low, high in rows(r):
            f.write(f'{name:<28}  {low:<16}  {high}\n')
    fit = r.fit
    with open('model.txt', 'w', encoding='utf-8') as f:
        f.write(f'y ~ x * length * predict{r.p}_0(..., k, d, kmercov, bias, x)\n\n{"":8} {"Estimate":>12} {"Std. Error":>12} {"t value":>12}\n')
        for n, v, e in zip(fit.names, fit.params, fit.errors):
            f.write(f'{n:8} {v:12.5g} {e:12.4g} {v / e if e else math.inf:12.4g}\n')
        free = fit.points - len(fit.params)
        f.write(f'\nResidual standard error: {math.sqrt(fit.deviance / free):.4g} on {free} degrees of freedom\n'
                f'Iterations: {fit.iterations}\n')


def numbers(r):
    """for the window and result.json"""
    def of(v):
        return dict(zip(('min', 'max', 'avg'), (float(x) if math.isfinite(x) else None for x in v)))
    return {'version': '2.1.0', 'ploidy': r.p, 'kmer_length': r.k, 'kcov': r.fit.kcov, 'dup': r.fit.bias, 'homozygous': of(r.homo),
            'heterozygous': of(r.het), 'forms': {n: of(v) for n, v in r.forms}, 'repetitiveness': r.fit.d,
            'genome_haploid_length': of(r.total), 'genome_repeat_length': of(r.repeat_len), 'genome_unique_length': of(r.unique_len),
            'model_fit': r.share, 'read_error_rate': r.error_rate}


# ---- plots

W, H, LEFT, RIGHT, TOP, BOTTOM = 860, 400, 74, 14, 26, 46


def short(v):
    for unit, name in ((1e9, 'G'), (1e6, 'M'), (1e3, 'k')):
        if v >= unit:
            return f'{v / unit:g}{name}'
    return f'{v:g}'


def ticks(top, n=6):
    step = 10 ** math.floor(math.log10(top / n))
    step *= next(m for m in (1, 2, 5, 10) if top / (step * m) <= n)
    return [step * i for i in range(int(top / step) + 1)]


def plot(r, name, times_x, log, text):
    """one chart: observed k-mers as area, the model and its parts as lines"""
    x, y, cov = r.x, r.y, r.fit.kcov
    factor = x if times_x else np.ones(len(x))
    n = len(r.errors)
    series = [('full', r.curve), ('unique', r.unique), ('errors', np.concatenate([r.errors, np.zeros(len(x) - n)]))]
    if log:
        x1, x0, y0 = float(x[-1]), 1.0, 1.0
        y1 = float((y * factor).max()) * 1.5
    else:
        # past the first valley, as GenomeScope chooses it
        start = int(np.argmin((y * factor)[:15]))
        peak = start + int(np.argmax((y * factor)[start:-1]))
        x1, x0, y0 = min(float(x[-1]), max(3.0 * x[peak], r.fit.kcov_range[0] * (2 * r.p + 1.1))), 0.0, 0.0
        y1 = float((y * factor)[start:-1].max()) * 1.1

    def px(v):
        t = np.log(np.maximum(v, x0)) / math.log(x1) if log else v / x1
        return LEFT + t * (W - LEFT - RIGHT)

    def py(v):
        t = np.log(np.clip(v, y0, y1)) / math.log(y1) if log else np.clip(v, 0, y1) / y1
        return H - BOTTOM - t * (H - TOP - BOTTOM)
    show = np.flatnonzero(x <= x1)
    if len(show) > 1500:  # on a logarithmic axis most of the points share a pixel
        cols = np.round(px(x[show]) * 2)
        show = show[np.concatenate([[True], cols[1:] != cols[:-1]])]
    xs = px(x[show])
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{text[name]}" data-name="{name}">']
    if log:
        yt = [10.0 ** e for e in range(0, int(math.log10(y1)) + 1, 1 + int(math.log10(y1)) // 8)]
        xt = [10.0 ** e for e in range(0, int(math.log10(x1)) + 1)]
    else:
        yt, xt = ticks(y1), ticks(x1, 8)
    for v in yt:
        h = py(np.float64(v))
        out.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{h:.1f}" y2="{h:.1f}"/><text class="t" x="{LEFT - 8}" y="{h + 4:.1f}" text-anchor="end">{short(v)}</text>')
    for v in xt:
        h = px(np.float64(v))
        out.append(f'<text class="t" x="{h:.1f}" y="{H - BOTTOM + 18}" text-anchor="middle">{short(v)}</text>')
    base = H - BOTTOM
    line = ' '.join(f'{a:.1f},{b:.1f}' for a, b in zip(xs, py((y * factor)[show])))
    out.append(f'<polygon class="observed" points="{xs[0]:.1f},{base} {line} {xs[-1]:.1f},{base}"/><polyline class="edge" points="{line}"/>')
    for i in range(1, 2 * r.p + 1):
        if cov * i < x1:
            h = px(np.float64(cov * i))
            label = f'<text class="t" x="{h:.1f}" y="{TOP - 8}" text-anchor="middle">{i}×</text>' if not log or i in (1, r.p, 2 * r.p) else ''
            out.append(f'<line class="peak" x1="{h:.1f}" x2="{h:.1f}" y1="{TOP}" y2="{base}"/>{label}')
    for key, v in reversed(series):
        keep = show[show < n] if key == 'errors' else show
        v = v * factor
        if log:
            keep = keep[v[keep] >= 1]
        if len(keep) > 1:
            pts = ' '.join(f'{a:.1f},{b:.1f}' for a, b in zip(px(x[keep]), py(v[keep])))
            out.append(f'<polyline class="{key}" points="{pts}"/>')
    out.append(f'<line class="axis" x1="{LEFT}" x2="{W - RIGHT}" y1="{base}" y2="{base}"/>'
               f'<text class="t" x="{(LEFT + W - RIGHT) / 2}" y="{H - 8}" text-anchor="middle">{text["coverage"]}</text>'
               f'<text class="t" transform="translate(14 {(TOP + base) / 2}) rotate(-90)" text-anchor="middle">{text["product" if times_x else "kmers"]}</text>'
               '<line class="cross" y1="%d" y2="%d" visibility="hidden"/></svg>' % (TOP, base))
    data = {'x': [round(float(v), 1) for v in xs], 'rows': [
        [int(x[i])] + [round(float(v[i] * factor[i])) for v in (y, r.curve, r.unique, series[2][1])] for i in show]}
    return ''.join(out), data


TEXT = {
    'ko': {
        'title': 'GenomeScope 결과', 'size': '게놈 크기 (반수체)', 'het': '이형접합률', 'repeat': '반복 서열 비율', 'cov': 'k-mer 깊이 (반수체)',
        'fit': '모델 일치도', 'error': '리드 오류율', 'range': '범위', 'property': '항목', 'min': '최소', 'max': '최대',
        'linear': '선형 축', 'log': '로그 축', 'tlinear': '깊이 × k-mer 수, 선형 축', 'tlog': '깊이 × k-mer 수, 로그 축',
        'coverage': 'k-mer 깊이', 'kmers': 'k-mer 종류 수', 'product': '깊이 × k-mer 종류 수', 'observed': '관측값', 'full': '전체 모델',
        'unique': '반복이 아닌 서열', 'errors': '시퀀싱 오류', 'peak': '모델의 봉우리 위치', 'table': '요약 표', 'more': '다른 축으로 보기',
        'note': '숫자는 k-mer 히스토그램에 모델을 맞춰 얻은 추정치입니다. 전체 모델 선이 관측값의 봉우리를 잘 따라가는지, 1× 봉우리가 반수체 깊이에 '
                '맞는지 먼저 확인하세요. 봉우리가 어긋나면 배수성이나 예상 깊이를 바꿔 다시 실행해 보세요.'},
    'en': {
        'title': 'GenomeScope result', 'size': 'Genome size (haploid)', 'het': 'Heterozygosity', 'repeat': 'Repeats', 'cov': 'k-mer coverage (haploid)',
        'fit': 'Model fit', 'error': 'Read error rate', 'range': 'range', 'property': 'Property', 'min': 'min', 'max': 'max',
        'linear': 'Linear axes', 'log': 'Logarithmic axes', 'tlinear': 'Coverage × k-mers, linear axes', 'tlog': 'Coverage × k-mers, logarithmic axes',
        'coverage': 'k-mer coverage', 'kmers': 'Distinct k-mers', 'product': 'Coverage × distinct k-mers', 'observed': 'Observed', 'full': 'Full model',
        'unique': 'Unique sequence', 'errors': 'Sequencing errors', 'peak': 'Peak positions of the model', 'table': 'Summary table', 'more': 'Other axes',
        'note': 'These numbers are estimates from a model fitted to the k-mer histogram. First check that the full model follows the observed '
                'peaks, and that the 1× peak is at the haploid coverage. If the peaks are off, run again with another ploidy or expected coverage.'}}

PAGE = '''<!DOCTYPE html><html lang="%(lang)s"><meta charset="utf-8"><title>%(title)s</title><style>
:root{color-scheme:light dark;--bg:#fff;--ink:#191919;--dim:#666;--line:#e7e7e7;--axis:#c2c2c2;--obs:#257de0;--uni:#f2a600;--err:#ec4647}
@media (prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--dim:#9c9c9c;--line:#303030;--axis:#474747;--obs:#338ced;--uni:#d28e05;--err:#eb6263}}
body{font:14px system-ui,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;background:var(--bg);color:var(--ink);margin:32px auto;max-width:900px;padding:0 20px}
h1{font-size:24px;margin-bottom:4px}h2{font-size:16px;margin:28px 0 6px}p{color:var(--dim);line-height:1.55}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:22px 28px;margin:24px 0}.tiles span{display:block;color:var(--dim);font-size:13px}
.tiles b{display:block;font-size:24px;font-weight:600;margin:2px 0}svg{width:100%%;display:block}.t{font-size:12px;fill:var(--dim)}
.grid{stroke:var(--line)}.axis{stroke:var(--axis)}.peak{stroke:var(--dim);stroke-dasharray:3 4}.cross{stroke:var(--dim)}
.observed{fill:var(--obs);opacity:.3}polyline{fill:none;stroke-width:2;stroke-linejoin:round}.edge{stroke:var(--obs);stroke-width:1}
.full{stroke:var(--ink)}.unique{stroke:var(--uni)}.errors{stroke:var(--err)}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--dim);font-size:13px;margin:6px 0}.legend i{display:inline-block;width:18px;height:3px;margin-right:6px;vertical-align:middle}
.legend .o{height:11px;background:var(--obs);opacity:.45}.legend .p{height:0;border-top:2px dashed var(--dim)}
.chart{position:relative}.tip{position:absolute;top:30px;pointer-events:none;background:var(--bg);border:1px solid var(--axis);border-radius:6px;padding:8px 10px;font-size:12px;white-space:nowrap;display:none}
.tip td{padding:1px 0 1px 14px;text-align:right;font-variant-numeric:tabular-nums}.tip th{text-align:left;font-weight:400;color:var(--dim)}
table.sum{border-collapse:collapse}.sum td,.sum th{border-bottom:1px solid var(--line);padding:6px 24px 6px 0;text-align:left;font-weight:400}.sum th{color:var(--dim)}.sum td{font-variant-numeric:tabular-nums}
summary{cursor:pointer;margin-top:24px}</style>
<h1>%(title)s</h1><p>%(source)s · p = %(p)s · k = %(k)s</p>%(body)s
<script>const D=%(data)s,N=%(names)s;for(const s of document.querySelectorAll('svg')){const d=D[s.dataset.name],t=s.parentNode.querySelector('.tip'),c=s.querySelector('.cross');
s.addEventListener('pointermove',e=>{const b=s.getBoundingClientRect(),x=(e.clientX-b.left)*%(w)d/b.width;let i=0,j=d.x.length-1;while(i<j){const m=(i+j)>>1;d.x[m]<x?i=m+1:j=m}
if(i&&x-d.x[i-1]<d.x[i]-x)i--;const r=d.rows[i];c.setAttribute('x1',d.x[i]);c.setAttribute('x2',d.x[i]);c.setAttribute('visibility','visible');
t.innerHTML='<table>'+r.map((v,k)=>'<tr><th>'+N[k]+'</th><td>'+v.toLocaleString()+'</td></tr>').join('')+'</table>';t.style.display='block';
const l=d.x[i]*b.width/%(w)d;t.style.left=(l>b.width/2?l-t.offsetWidth-12:l+12)+'px'});
s.addEventListener('pointerleave',()=>{t.style.display='none';c.setAttribute('visibility','hidden')})}</script></html>
'''


def write_html(r, source, lang):
    text = TEXT.get(lang, TEXT['en'])
    size, repeat = r.total, r.repeat_len[2] / r.total[2] if r.total[2] else 0

    def tile(name, value, note=''):
        return f'<div><span>{name}</span><b>{value}</b><span>{note}</span></div>'

    def big(v):
        return f'{v / 1e9:.3g} Gb' if v >= 1e9 else f'{v / 1e6:.4g} Mb' if v >= 1e6 else f'{v / 1e3:.4g} kb'
    tiles = [tile(text['size'], big(size[2]), f'{size[0]:,.0f} – {size[1]:,.0f} bp')]
    if r.p > 1:
        tiles.append(tile(text['het'], f'{100 * r.het[2]:.3g} %', f'{100 * r.het[0]:.3g} – {100 * r.het[1]:.3g} %'))
    tiles += [tile(text['repeat'], f'{100 * repeat:.1f} %', big(r.repeat_len[2])), tile(text['cov'], f'{r.fit.kcov:.1f}×'),
              tile(text['fit'], f'{100 * r.share["full"]:.1f} %'), tile(text['error'], f'{100 * r.error_rate:.3f} %')]
    legend = (f'<div class="legend"><span><i class="o"></i>{text["observed"]}</span><span><i style="background:var(--ink)"></i>{text["full"]}</span>'
              f'<span><i style="background:var(--uni)"></i>{text["unique"]}</span><span><i style="background:var(--err)"></i>{text["errors"]}</span>'
              f'<span><i class="p"></i>{text["peak"]}</span></div>')
    data, charts = {}, {}
    for name, times_x, log in (('linear', False, False), ('log', False, True), ('tlinear', True, False), ('tlog', True, True)):
        svg, data[name] = plot(r, name, times_x, log, text)
        charts[name] = f'<h2>{text[name]}</h2>{legend}<div class="chart">{svg}<div class="tip"></div></div>'
    table = ''.join(f'<tr><th>{html.escape(n)}</th><td>{a}</td><td>{b}</td></tr>' for n, a, b in rows(r))
    body = (f'<div class="tiles">{"".join(tiles)}</div><p>{text["note"]}</p>{charts["linear"]}<details><summary>{text["more"]}</summary>'
            f'{charts["log"]}{charts["tlinear"]}{charts["tlog"]}</details><h2>{text["table"]}</h2><table class="sum"><tr><th>{text["property"]}</th>'
            f'<th>{text["min"]}</th><th>{text["max"]}</th></tr>{table}</table>')
    with open('genomescope.html', 'w', encoding='utf-8') as f:
        f.write(PAGE % {'lang': lang, 'title': text['title'], 'source': html.escape(source), 'p': r.p, 'k': r.k, 'body': body, 'w': W,
                        'data': json.dumps(data, separators=(',', ':')),
                        'names': json.dumps([text[k] for k in ('coverage', 'observed', 'full', 'unique', 'errors')], ensure_ascii=False)})


def write(r, source, folder, lang):
    write_text(r, source, folder)
    with open('result.json', 'w', encoding='utf-8') as f:
        json.dump(numbers(r), f, indent=1)
    write_html(r, source, lang)
