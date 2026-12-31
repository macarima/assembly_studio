"""coverage.html: how many bases of the assembly have which read depth, and the cutoffs that purge_dups used."""
import html
import json

W, H, LEFT, RIGHT, TOP, BOTTOM = 860, 400, 74, 14, 44, 46

TEXT = {
    'ko': {
        'title': 'purge_dups 결과', 'before': '제거 전', 'after': '제거 후', 'removed': '제거한 서열', 'contigs': '컨티그 {:,}개', 'pieces': '조각 {:,}개',
        'chart': '리드 깊이 분포와 기준값', 'depth': '리드 깊이', 'bases': '염기 수', 'low': '낮음', 'mid': '중간', 'high': '높음',
        'auto': '자동으로 정한 기준값', 'hand': '직접 넣은 기준값',
        'note': '이형접합이 많은 이배체라면 봉우리가 두 개 보입니다. 왼쪽은 두 벌이 따로 조립된 부분(반수체 깊이), 오른쪽은 한 벌로 합쳐진 부분(이배체 '
                '깊이)입니다. "중간" 선이 두 봉우리 사이의 골에 오면 알맞습니다. 봉우리가 하나뿐이면 그 봉우리가 반수체 깊이인지 이배체 깊이인지에 따라 결과가 크게 '
                '달라지니 꼭 확인하세요.',
        'again': '선이 어긋나 있으면 고급 설정에 낮음, 중간, 높음을 직접 넣고 같은 저장 폴더로 [이어서 실행]하세요. 정렬은 다시 하지 않으므로 금방 끝납니다.',
        'unclear': '봉우리가 반수체 깊이인지 이배체 깊이인지 뚜렷하지 않습니다. 자동으로 정한 기준값이 틀렸을 수 있으니 그래프를 꼭 확인하세요.',
        'how': '기준값의 쓰임', 'what': '제거 대상으로 찾은 구간', 'none': '없음',
        'rule_low': '이 깊이 이하가 대부분인 컨티그는 리드가 거의 없는 것으로 보고 뺍니다 (JUNK).',
        'rule_mid': '이 깊이보다 깊은 곳이 대부분인 컨티그는 한 벌로 합쳐진 것으로 보고 남깁니다. 나머지는 다른 컨티그와 겹치는지 검사합니다.',
        'rule_high': '이 깊이를 넘는 곳이 대부분인 컨티그는 반복 서열로 보고 뺍니다 (HIGHCOV).',
        'JUNK': '리드가 거의 없는 컨티그', 'HIGHCOV': '깊이가 지나치게 높은 컨티그', 'HAPLOTIG': '다른 컨티그와 겹치는 반대쪽 한 벌 (haplotig)',
        'REPEAT': '여러 곳에 겹치는 반복 서열', 'OVLP': '컨티그 끝의 겹침', 'PRIMARY': '남긴 컨티그', 'UNKNOWN': '종류가 섞인 구간'},
    'en': {
        'title': 'purge_dups result', 'before': 'Before', 'after': 'After', 'removed': 'Removed', 'contigs': '{:,} contigs', 'pieces': '{:,} pieces',
        'chart': 'Read depth of the assembly and the cutoffs', 'depth': 'Read depth', 'bases': 'Bases', 'low': 'low', 'mid': 'mid', 'high': 'high',
        'auto': 'Cutoffs found automatically', 'hand': 'Cutoffs entered by hand',
        'note': 'A diploid genome with many differences between its copies shows two peaks: on the left the parts where both copies were assembled '
                '(haploid depth), on the right those merged into one (diploid depth). The "mid" line belongs in the valley between them. With a single '
                'peak, the result depends strongly on whether that peak is the haploid or the diploid depth, so check it.',
        'again': 'If the lines are off, enter low, mid and high in the advanced settings and [Resume] with the same output folder. The alignments are not '
                 'repeated, so this is quick.',
        'unclear': 'It is not clear whether the peak is the haploid or the diploid depth. The automatic cutoffs may be wrong: be sure to check the plot.',
        'how': 'What the cutoffs do', 'what': 'Regions found for removal', 'none': 'none',
        'rule_low': 'Contigs that are mostly at or below this depth have hardly any reads and are removed (JUNK).',
        'rule_mid': 'Contigs that are mostly deeper than this count as merged copies and stay. The others are compared with the other contigs.',
        'rule_high': 'Contigs that are mostly deeper than this count as repeats and are removed (HIGHCOV).',
        'JUNK': 'contigs with hardly any reads', 'HIGHCOV': 'contigs of very high depth', 'HAPLOTIG': 'second copy of a part of another contig (haplotig)',
        'REPEAT': 'repeats that match many places', 'OVLP': 'overlaps at the ends of contigs', 'PRIMARY': 'contigs that stay', 'UNKNOWN': 'regions of mixed kind'}}

PAGE = '''<!DOCTYPE html><html lang="%(lang)s"><meta charset="utf-8"><title>%(title)s</title><style>
:root{color-scheme:light dark;--bg:#fff;--ink:#191919;--dim:#666;--line:#e7e7e7;--axis:#c2c2c2;--bar:#257de0}
@media (prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--dim:#9c9c9c;--line:#303030;--axis:#474747;--bar:#338ced}}
body{font:14px system-ui,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;background:var(--bg);color:var(--ink);margin:32px auto;max-width:900px;padding:0 20px}
h1{font-size:24px;margin-bottom:4px}h2{font-size:16px;margin:28px 0 6px}p{color:var(--dim);line-height:1.55}p.warn{color:var(--ink);border:1px solid var(--axis);border-radius:6px;padding:10px 14px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:22px 28px;margin:24px 0}.tiles span{display:block;color:var(--dim);font-size:13px}
.tiles b{display:block;font-size:24px;font-weight:600;margin:2px 0}svg{width:100%%;display:block}.t{font-size:12px;fill:var(--dim)}.c{font-size:12px;fill:var(--ink)}
.grid{stroke:var(--line)}.axis{stroke:var(--axis)}.cut{stroke:var(--ink);stroke-dasharray:4 4}.bars{fill:var(--bar)}.cross{fill:var(--ink);opacity:.12}
.chart{position:relative}.tip{position:absolute;top:50px;pointer-events:none;background:var(--bg);border:1px solid var(--axis);border-radius:6px;padding:8px 10px;font-size:12px;white-space:nowrap;display:none}
table{border-collapse:collapse}td,th{border-bottom:1px solid var(--line);padding:6px 24px 6px 0;text-align:left;font-weight:400;vertical-align:top}th{color:var(--dim);white-space:nowrap}
.n{font-variant-numeric:tabular-nums;text-align:right}</style>
<h1>%(title)s</h1><p>%(source)s</p>%(body)s
<script>const D=%(data)s,s=document.querySelector('svg'),t=document.querySelector('.tip'),c=s.querySelector('.cross'),w=%(step)s;
s.addEventListener('pointermove',e=>{const b=s.getBoundingClientRect(),i=Math.floor(((e.clientX-b.left)*%(w)d/b.width-%(left)d)/w);
if(i<0||i>=D.length){t.style.display='none';c.setAttribute('visibility','hidden');return}
c.setAttribute('x',%(left)d+i*w);c.setAttribute('visibility','visible');t.textContent='%(depth)s '+i+'× · '+D[i].toLocaleString()+' bp';t.style.display='block';
const l=(%(left)d+i*w)*b.width/%(w)d;t.style.left=(l>b.width/2?l-t.offsetWidth-12:l+w+12)+'px'});
s.addEventListener('pointerleave',()=>{t.style.display='none';c.setAttribute('visibility','hidden')})</script></html>
'''


def big(v):
    return f'{v / 1e9:.4g} Gb' if v >= 1e9 else f'{v / 1e6:.4g} Mb' if v >= 1e6 else f'{v / 1e3:.4g} kb' if v >= 1e3 else f'{v} bp'


def ticks(top, n):
    step = next(m * 10 ** e for e in range(12) for m in (1, 2, 5) if top / (m * 10 ** e) <= n)
    return range(0, int(top) + 1, step)


def short(v):
    return next((f'{v / unit:g}{name}' for unit, name in ((10 ** 9, 'G'), (10 ** 6, 'M'), (10 ** 3, 'k')) if v >= unit), str(v))


def plot(counts, cuts, text):
    """-> svg, width of a bar, the values shown"""
    last = len(counts) - 1  # holds everything deeper as well
    n = min(last, max(20, int(cuts[2] * 1.15)))
    shown = counts[:n]
    # depths near 0 can hold so many bases that nothing else would be visible
    top = 1.1 * (max(shown[min(6, n):]) or max(shown) or 1)
    base, step = H - BOTTOM, (W - LEFT - RIGHT) / n

    def y(v):
        return base - min(v, top) / top * (base - TOP)
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{text["chart"]}">']
    for v in ticks(top, 6):
        out.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                   f'<text class="t" x="{LEFT - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{short(v)}</text>')
    for v in ticks(n - 1, 10):
        out.append(f'<text class="t" x="{LEFT + (v + .5) * step:.1f}" y="{base + 18}" text-anchor="middle">{v}</text>')
    gap = 2 if step > 8 else 1 if step > 4 else 0
    out.append('<g class="bars">' + ''.join(
        f'<rect x="{LEFT + i * step + gap / 2:.2f}" y="{y(v):.1f}" width="{step - gap:.2f}" height="{base - y(v):.1f}"/>'
        for i, v in enumerate(shown) if v) + '</g>')
    row, right = 0, -1000
    for name, v in zip(('low', 'mid', 'high'), cuts):
        if v >= n:
            continue
        x = LEFT + (v + 1) * step  # the cutoff itself still belongs to the left side
        row, right = (1 - row if x - right < 90 else 0), x
        out.append(f'<line class="cut" x1="{x:.1f}" x2="{x:.1f}" y1="{TOP - 14 * row}" y2="{base}"/>'
                   f'<text class="c" x="{x:.1f}" y="{TOP - 6 - 14 * row}" text-anchor="middle">{text[name]} {v}</text>')
    out.append(f'<line class="axis" x1="{LEFT}" x2="{W - RIGHT}" y1="{base}" y2="{base}"/>'
               f'<text class="t" x="{(LEFT + W - RIGHT) / 2}" y="{H - 8}" text-anchor="middle">{text["depth"]}</text>'
               f'<text class="t" transform="translate(14 {(TOP + base) / 2}) rotate(-90)" text-anchor="middle">{text["bases"]}</text>'
               f'<rect class="cross" y="{TOP}" width="{step:.2f}" height="{base - TOP}" visibility="hidden"/></svg>')
    return ''.join(out), step, shown


def write(path, source, counts, r, lang):
    text = TEXT.get(lang, TEXT['en'])
    tiles = ''.join(f'<div><span>{text[k]}</span><b>{big(r[k][1])}</b><span>{text["pieces" if k == "removed" else "contigs"].format(r[k][0])}</span></div>'
                    for k in ('before', 'after', 'removed'))
    svg, step, shown = plot(counts, r['cutoffs'], text)
    warn = f'<p class="warn">{text["unclear"]}</p>' if 'unclear' in r['warnings'] else ''
    rules = ''.join(f'<tr><th>{text[k]}</th><td class="n">{v}</td><td>{text["rule_" + k]}</td></tr>' for k, v in zip(('low', 'mid', 'high'), r['cutoffs']))
    found = ''.join(f'<tr><th>{html.escape(k)}</th><td class="n">{n:,}</td><td>{html.escape(text.get(k, k))}</td></tr>' for k, n in sorted(r['found'].items()))
    body = (f'<div class="tiles">{tiles}</div>{warn}<h2>{text["chart"]}</h2><div class="chart">{svg}<div class="tip"></div></div>'
            f'<p>{text["note"]}</p><p>{text["again"]}</p><h2>{text["how"]} ({text["hand" if r["by_hand"] else "auto"]})</h2><table>{rules}</table>'
            f'<h2>{text["what"]}</h2>' + (f'<table>{found}</table>' if found else f'<p>{text["none"]}</p>'))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(PAGE % {'lang': lang, 'title': text['title'], 'source': html.escape(source), 'body': body, 'data': json.dumps(shown),
                        'step': f'{step:.4f}', 'w': W, 'left': LEFT, 'depth': text['depth']})
