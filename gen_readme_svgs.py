#!/usr/bin/env python3
"""Builds the animated SVGs of the profile README into assets/readme/.

GitHub READMEs run no script, so every bit of motion lives inside the SVG files
(SMIL and CSS animations that the image proxy keeps). Each file has a dark and a
light variant and stays under 80 KB. Numbers come from MERGED.md, the project
cards from site/data/projects.json, logos are embedded as data URIs.

Merge dates for the sparkline are cached in assets/readme/merges.json; set
GITHUB_TOKEN to refresh them from the search API.

Usage: python gen_readme_svgs.py
"""
import base64
import html
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'assets' / 'readme'
OUT.mkdir(parents=True, exist_ok=True)
MERGED = (HERE / 'MERGED.md').read_text(encoding='utf-8')
README = (HERE / 'README.md').read_text(encoding='utf-8')
m = re.search(r'^(\d+) merged pull requests in (\d+) organizations', MERGED, re.M)
PRS, ORGS = int(m.group(1)), int(m.group(2))
PROJ = json.loads((HERE / 'site' / 'data' / 'projects.json').read_text(encoding='utf-8'))['projects']
MAIN = ['voodoo', 'monsoon', 'glyphfox', 'raiko', 'chaos-gremlin']

SANS = "-apple-system,BlinkMacSystemFont,'SF Pro Display','Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
T = {
    'dark': dict(bg='#000000', panel='#0A0A0C', fg='#F5F5F7', mut='#A1A1A6', dim='#86868B', hair='#FFFFFF', ho=.09, acc='#CFE3FF',
                 glow=['#FFFFFF', '#CFE3FF', '#D8CDFF', '#FFD8C6', '#C6EFE9']),
    'light': dict(bg='#F7F7F5', panel='#FFFFFF', fg='#0A0A0B', mut='#4A4A52', dim='#6A6A72', hair='#000000', ho=.09, acc='#4F6FB8',
                  glow=['#8FB0F0', '#B7A6F2', '#F2B9A0', '#8FD4C9', '#A9B4CC']),
}
e = lambda s: html.escape(str(s), quote=True)


def write(name, s):
    (OUT / name).write_text(s, encoding='utf-8')
    n = len(s.encode())
    assert n < 80 * 1024, '%s is %d bytes' % (name, n)
    print('assets/readme/%s %d bytes' % (name, n))


def head(w, h, title):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">'
            '<title>%s</title>' % (w, h, w, h, e(title), e(title)))


def frame(t, w, h, uid, r=18):
    """rounded card with a hairline and a light that flows around its border"""
    stops = ''.join('<stop offset="%.2f" stop-color="%s"/>' % (i / len(t['glow']), c) for i, c in enumerate(t['glow'] + t['glow'][:1]))
    return ('<defs><linearGradient id="fg{u}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{w}" y2="{h}">{s}'
            '<animateTransform attributeName="gradientTransform" type="rotate" values="0 {cx} {cy};360 {cx} {cy}" dur="12s" repeatCount="indefinite"/></linearGradient>'
            '<clipPath id="cl{u}"><rect width="{w}" height="{h}" rx="{r}"/></clipPath></defs>'
            '<rect width="{w}" height="{h}" rx="{r}" fill="{bg}"/>'
            '<rect x=".75" y=".75" width="{w1}" height="{h1}" rx="{r}" fill="none" stroke="{hair}" stroke-opacity="{ho}" stroke-width="1.5"/>'
            '<rect x="1" y="1" width="{w2}" height="{h2}" rx="{r}" fill="none" stroke="url(#fg{u})" stroke-width="1.6" opacity=".75">'
            '<animate attributeName="opacity" values=".45;.9;.45" dur="7s" repeatCount="indefinite"/></rect>').format(
        u=uid, w=w, h=h, s=stops, cx=w / 2, cy=h / 2, r=r, bg=t['panel'], w1=w - 1.5, h1=h - 1.5, w2=w - 2, h2=h - 2, hair=t['hair'], ho=t['ho'])


# ---------------------------------------------------------------- terminal

def highlight():
    sec = README.split('### Highlights', 1)[1]
    r = re.search(r'^\| \[([^\]]+)\]\([^)]+\) \| ([^|]+) \| \[(.+)\]\(([^)]+)\) \|$', sec, re.M)
    title = re.sub(r'\\([\[\]])', r'\1', r.group(3)).replace('`', '')
    return r.group(1), r.group(2).strip(), title, r.group(4).rsplit('/', 1)[1]


def terminal(theme):
    t = T[theme]
    repo, stars, title, num = highlight()
    first = MERGED.split('\n')[2].strip()
    script = [
        ('$', 'head -3 MERGED.md | tail -1'), ('', first[:78]),
        ('$', 'gh pr view %s -R %s --json state,title' % (num, repo)), ('', 'MERGED  %s' % title[:70]),
        ('$', 'ls ~/kwy404'), ('', 'Voodoo.js  monsoon  glyphfox  Raiko.js  chaos-gremlin'),
    ]
    W, H, CW, LH, X0, Y0, TOT = 900, 300, 9.0, 30, 28, 86, 16.0
    out, caret, tm = [], [], 0.6
    for i, (p, txt) in enumerate(script):
        y = Y0 + i * LH
        if p:
            n = len(txt)
            dur = n * 0.045
            t0, t1 = tm, tm + dur
            w = (n + 2) * CW
            k0, k1 = t0 / TOT, t1 / TOT
            out.append('<clipPath id="c%d%s"><rect x="%d" y="%d" height="%d" width="0"><animate attributeName="width" values="%.0f;%.0f;%.0f;%.0f" keyTimes="0;%.4f;%.4f;1" dur="%ss" repeatCount="indefinite"/></rect></clipPath>'
                       % (i, theme[0], X0, y - 20, LH, 2 * CW, 2 * CW, w, w, k0, k1, TOT))
            out.append('<text x="%d" y="%d" clip-path="url(#c%d%s)"><tspan fill="%s">$</tspan> <tspan fill="%s">%s</tspan></text>' % (X0, y, i, theme[0], t['acc'], t['fg'], e(txt)))
            caret.append((t0, X0 + 2 * CW, y)); caret.append((t1, X0 + w, y))
            tm = t1 + 0.35
        else:
            k = tm / TOT
            out.append('<text x="%d" y="%d" fill="%s" opacity="0">%s<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;%.4f;%.4f;1" dur="%ss" repeatCount="indefinite"/></text>'
                       % (X0, y, t['dim'], e(txt), k, min(k + .01, .99), TOT))
            tm += 0.6
    end_y = Y0 + len(script) * LH
    caret.append((tm, X0, end_y)); caret.append((TOT, X0, end_y))
    kt = ';'.join('%.4f' % (c[0] / TOT) for c in caret)
    kt = '0;' + kt.split(';', 1)[1] if caret[0][0] > 0 else kt
    xs = ';'.join('%.0f' % c[1] for c in caret)
    ys = ';'.join('%d' % (c[2] - 15) for c in caret)
    cur = ('<rect width="9" height="19" fill="%s"><animate attributeName="x" values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
           '<animate attributeName="y" values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite" calcMode="discrete"/>'
           '<animate attributeName="opacity" values="1;0;1" keyTimes="0;.5;1" dur="1s" repeatCount="indefinite" calcMode="discrete"/></rect>'
           % (t['acc'], xs, kt, TOT, ys, kt, TOT))
    dots = ''.join('<circle cx="%d" cy="22" r="5" fill="%s" fill-opacity=".18"/>' % (24 + i * 18, t['hair']) for i in range(3))
    return (head(W, H, 'Terminal: %d merged pull requests in %d organizations, a merged pull request in %s, and the main projects' % (PRS, ORGS, repo))
            + frame(t, W, H, 't' + theme[0]) + dots
            + '<text x="%d" y="27" fill="%s" font-family="%s" font-size="13" text-anchor="end">~/kwy404</text>' % (W - 24, t['dim'], MONO)
            + '<line x1="0" y1="44" x2="%d" y2="44" stroke="%s" stroke-opacity="%s"/>' % (W, t['hair'], t['ho'])
            + '<g font-family="%s" font-size="15">%s%s</g></svg>\n' % (MONO, ''.join(out), cur))


# ---------------------------------------------------------------- stats strip

def merges_by_month():
    cache = OUT / 'merges.json'
    tok = os.environ.get('GITHUB_TOKEN')
    if tok:
        urls = set(re.findall(r'\((https://github\.com/[^)]+/pull/\d+)\)', MERGED))
        months = Counter()
        for page in range(1, 11):
            q = 'https://api.github.com/search/issues?q=is:pr+author:kwy404+is:merged+-user:kwy404&per_page=100&page=%d' % page
            req = urllib.request.Request(q, headers={'Authorization': 'token ' + tok, 'User-Agent': 'readme-svgs'})
            items = json.load(urllib.request.urlopen(req, timeout=30)).get('items', [])
            for it in items:
                if it['html_url'] in urls and it['pull_request'].get('merged_at'):
                    months[it['pull_request']['merged_at'][:7]] += 1
            if len(items) < 100:
                break
        cache.write_text(json.dumps(dict(sorted(months.items())), indent=1) + '\n')
    return json.loads(cache.read_text())


def org_logos(n=12):
    """top organizations by count, with their avatar embedded"""
    heads = re.findall(r'^### <a href="https://github.com/([^"]+)"><img src="([^"]+)"[^>]*></a> (.+?) <sub>(\d+)</sub>', MERGED, re.M)
    heads.sort(key=lambda h: -int(h[3]))
    out = []
    cache = OUT / '.logos'
    cache.mkdir(exist_ok=True)
    for login, src, name, cnt in heads[:n]:
        p = cache / (re.sub(r'\W+', '_', login) + '.png')
        if not p.exists():
            url = src.split('?')[0] + '?size=40'
            p.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'readme-svgs'}), timeout=30).read())
        out.append((name, int(cnt), 'data:image/png;base64,' + base64.b64encode(p.read_bytes()).decode()))
    return out


def stats(theme, months, logos):
    t = T[theme]
    W, H = 900, 210
    u = 's' + theme[0]

    def counter(x, y, n, label, size):
        steps = 14
        frames = []
        for i in range(steps + 1):
            v = round(n * (1 - (1 - i / steps) ** 3))
            a, b = i / steps * 1.6, (i + 1) / steps * 1.6
            if i < steps:
                frames.append('<text x="%d" y="%d" opacity="0">%d<set attributeName="opacity" to="1" begin="%.2fs" dur="%.3fs"/></text>' % (x, y, v, a + .3, b - a))
            else:
                frames.append('<text x="%d" y="%d" opacity="0">%d<set attributeName="opacity" to="1" begin="%.2fs" fill="freeze"/></text>' % (x, y, v, a + .3))
        return ('<g font-family="%s" font-size="%d" font-weight="500" fill="%s" letter-spacing="-2">%s</g>'
                '<text x="%d" y="%d" font-family="%s" font-size="14" fill="%s">%s</text>') % (MONO, size, t['fg'], ''.join(frames), x, y + 26, SANS, t['mut'], e(label))

    # sparkline, merges per month
    keys = sorted(months)
    if keys:
        y0, m0 = int(keys[0][:4]), int(keys[0][5:])
        y1, m1 = int(keys[-1][:4]), int(keys[-1][5:])
        series = []
        y, mm = y0, m0
        while (y, mm) <= (y1, m1):
            series.append(months.get('%04d-%02d' % (y, mm), 0))
            mm += 1
            if mm > 12:
                y, mm = y + 1, 1
    else:
        series = [0, 0]
    sx, sy, sw, sh = 560, 40, 300, 80
    mx = max(series) or 1
    step = sw / max(1, len(series) - 1)
    pts = ' '.join('%.1f,%.1f' % (sx + i * step, sy + sh - v / mx * sh) for i, v in enumerate(series))
    area = 'M%.1f,%d L%s L%.1f,%d Z' % (sx, sy + sh, pts.replace(' ', ' L'), sx + sw, sy + sh)
    spark = ('<defs><linearGradient id="sa{u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}" stop-opacity=".28"/><stop offset="1" stop-color="{a}" stop-opacity="0"/></linearGradient></defs>'
             '<path d="{area}" fill="url(#sa{u})" opacity="0"><animate attributeName="opacity" from="0" to="1" begin="1.4s" dur="1s" fill="freeze"/></path>'
             '<polyline points="{pts}" fill="none" stroke="{a}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
             '<animate attributeName="stroke-dashoffset" from="1" to="0" begin=".4s" dur="1.8s" fill="freeze"/></polyline>'
             '<text x="{sx}" y="{ly}" font-family="{mono}" font-size="12" fill="{d}">merges per month, {k0} to {k1}</text>').format(
        u=u, a=t['acc'], area=area, pts=pts, sx=sx, ly=sy + sh + 24, mono=MONO, d=t['dim'], k0=keys[0] if keys else '', k1=keys[-1] if keys else '')
    # logo marquee
    gap = 64
    row = ''.join('<image href="%s" x="%d" y="0" width="24" height="24"/><text x="%d" y="17" font-family="%s" font-size="13" fill="%s">%s</text>'
                  % (src, i * 150, i * 150 + 32, SANS, t['mut'], e(name)) for i, (name, c, src) in enumerate(logos))
    span = len(logos) * 150
    marquee = ('<defs><linearGradient id="mf{u}"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".08" stop-color="#fff"/><stop offset=".92" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
               '<mask id="mm{u}"><rect x="0" y="150" width="{W}" height="40" fill="url(#mf{u})"/></mask><g id="row{u}">{row}</g></defs>'
               '<g mask="url(#mm{u})"><g transform="translate(0 158)"><g><animateTransform attributeName="transform" type="translate" values="0 0;-{span} 0" dur="60s" repeatCount="indefinite"/>'
               '<use href="#row{u}"/><use href="#row{u}" x="{span}"/></g></g></g>').format(u=u, W=W, row=row, span=span)
    return (head(W, H, '%d merged pull requests in %d organizations' % (PRS, ORGS)) + frame(t, W, H, u)
            + counter(32, 96, PRS, 'merged pull requests', 64) + counter(250, 96, ORGS, 'organizations', 64) + spark
            + '<line x1="0" y1="146" x2="%d" y2="146" stroke="%s" stroke-opacity="%s"/>' % (W, t['hair'], t['ho']) + marquee + '</svg>\n')


# ---------------------------------------------------------------- project cards

def card(theme, p):
    t = T[theme]
    W, H = 900, 150
    u = 'p' + theme[0]
    raw = (HERE / p['logo']).read_bytes()
    uri = 'data:image/svg+xml;base64,' + base64.b64encode(raw).decode()
    tx = p['i18n']['en']
    tags = '   '.join(p.get('tags', [])[:4])
    desc = tx['description']
    if len(desc) > 96:
        desc = desc[:96].rsplit(' ', 1)[0].rstrip(',.:;') + '...'
    sweep = ('<defs><linearGradient id="sw{u}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{a}" stop-opacity="0"/>'
             '<stop offset=".5" stop-color="{a}" stop-opacity=".12"/><stop offset="1" stop-color="{a}" stop-opacity="0"/></linearGradient></defs>'
             '<g clip-path="url(#cl{u})"><rect x="-300" y="0" width="260" height="{H}" fill="url(#sw{u})" transform="skewX(-18)">'
             '<animate attributeName="x" values="-300;-300;1100" keyTimes="0;.55;1" dur="7s" repeatCount="indefinite"/></rect></g>').format(u=u, a=t['acc'] if theme == 'light' else '#FFFFFF', H=H)
    return (head(W, H, '%s: %s' % (p['name'], tx['tagline'])) + frame(t, W, H, u)
            + '<rect x="28" y="31" width="88" height="88" rx="22" fill="%s" stroke="%s" stroke-opacity="%s"/>' % (t['bg'], t['hair'], t['ho'])
            + '<image href="%s" x="44" y="47" width="56" height="56"/>' % uri
            + '<text x="144" y="64" font-family="%s" font-size="30" font-weight="600" letter-spacing="-1" fill="%s">%s</text>' % (SANS, t['fg'], e(p['name']))
            + '<text x="144" y="92" font-family="%s" font-size="16" fill="%s">%s</text>' % (SANS, t['mut'], e(tx['tagline'] + '. ' + desc))
            + '<text x="144" y="120" font-family="%s" font-size="13" fill="%s">%s</text>' % (MONO, t['dim'], e(tags))
            + '<text x="872" y="64" font-family="%s" font-size="22" fill="%s" text-anchor="end">&#8599;</text>' % (SANS, t['dim'])
            + sweep + '</svg>\n')


def divider(theme):
    t = T[theme]
    W, H = 900, 12
    stops = ''.join('<stop offset="%.2f" stop-color="%s"/>' % (x, c) for x, c in [(0, t['glow'][1]), (.5, t['glow'][0]), (1, t['glow'][2])])
    return (head(W, H, 'divider')
            + '<defs><linearGradient id="dl{0}">{1}</linearGradient><linearGradient id="dm{0}" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
              '<stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
              '<mask id="dk{0}"><rect width="{2}" height="{3}" fill="url(#dm{0})"/></mask></defs>'.format(theme[0], stops, W, H)
            + '<line x1="0" y1="6" x2="%d" y2="6" stroke="%s" stroke-opacity="%s"/>' % (W, t['hair'], t['ho'])
            + '<g mask="url(#dk{0})"><rect x="-300" y="5" width="300" height="2" rx="1" fill="url(#dl{0})"><animate attributeName="x" values="-300;900" dur="6s" repeatCount="indefinite"/></rect>'
              '<rect x="-300" y="2" width="300" height="8" rx="4" fill="url(#dl{0})" opacity=".25"><animate attributeName="x" values="-300;900" dur="6s" repeatCount="indefinite"/></rect></g></svg>\n'.format(theme[0]))


if __name__ == '__main__':
    months = merges_by_month()
    logos = org_logos()
    by = {p['slug']: p for p in PROJ}
    for th in T:
        write('terminal-%s.svg' % th, terminal(th))
        write('stats-%s.svg' % th, stats(th, months, logos))
        write('divider-%s.svg' % th, divider(th))
        for s in MAIN:
            write('card-%s-%s.svg' % (s, th), card(th, by[s]))
