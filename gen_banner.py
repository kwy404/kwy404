#!/usr/bin/env python3
"""Builds dark.svg and light.svg, the profile banner of kwy404.

A black canvas (off white in the light version). A luminous edge light flows
around the rounded border after sweeping in once; on the right sits a small
orb of translucent ribbons that rotate and morph. The name kwy404 is drawn
from monoline paths that write themselves in once, then breathe. Totals are
read from MERGED.md. Text uses a system font stack, no web fonts.

Usage: python gen_banner.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
m = re.search(r'^(\d+) merged pull requests in (\d+) organizations', (HERE / 'MERGED.md').read_text(encoding='utf-8'), re.M)
PRS, ORGS = int(m.group(1)), int(m.group(2))

W, H = 1200, 420
SANS = "-apple-system,BlinkMacSystemFont,'SF Pro Display','Segoe UI','Helvetica Neue',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
GLOW = ['#FFFFFF', '#CFE3FF', '#D8CDFF', '#FFD8C6', '#C6EFE9']

THEMES = {
    'dark': dict(bg='#000000', fg='#F5F5F7', mut='#A1A1A6', dim='#86868B', hair='rgba(255,255,255,.09)', edge=1, name='#FFFFFF'),
    'light': dict(bg='#F7F7F5', fg='#0A0A0B', mut='#4A4A52', dim='#6A6A72', hair='rgba(0,0,0,.08)', edge=1, name='#0A0A0B', glow=['#8FB0F0', '#B7A6F2', '#F2B9A0', '#8FD4C9', '#A9B4CC']),
}

# kwy404 as monoline strokes, baseline y=100, x height 40, cap 12
GLYPHS = [
    (46, ['M4 8V100', 'M44 42L6 76', 'M20 64L46 100']),
    (62, ['M2 42L16 100L31 54L46 100L60 42']),
    (50, ['M2 42L25 98', 'M48 42L22 110Q16 124 2 122']),
    (54, ['M40 100V12L2 72H54']),
    (50, ['M25 12C7 12 2 38 2 56C2 74 7 100 25 100C43 100 48 74 48 56C48 38 43 12 25 12Z']),
    (54, ['M40 100V12L2 72H54']),
]


def name_paths(x0, y0, s, color, gid):
    out, x, k = [], x0, 0
    for w, ps in GLYPHS:
        for d in ps:
            out.append('<path d="%s" transform="translate(%.1f %.1f) scale(%.3f)" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">'
                       '<animate attributeName="stroke-dashoffset" from="1" to="0" begin="%.2fs" dur=".7s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/></path>'
                       % (d, x, y0, s, .5 + k * .16))
            k += 1
        x += (w + 20) * s
    return ('<g id="%s" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round" stroke-linejoin="round">%s</g>'
            % (gid, color, ''.join(out)))


def orb(cx, cy, r, uid):
    rings = []
    cols = ['#FFFFFF', '#CFE3FF', '#D8CDFF', '#FFD8C6']
    for i, c in enumerate(cols):
        dur = 9 + i * 3
        rx = r * (.62 - i * .06)
        sw = r * (.22 - i * .02)
        rings.append(
            '<g><animateTransform attributeName="transform" type="rotate" values="{a} {cx} {cy};{b} {cx} {cy}" dur="{d}s" repeatCount="indefinite"/>'
            '<ellipse cx="{cx}" cy="{cy}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" stroke="url(#rg{i}{u})" stroke-width="{sw:.1f}">'
            '<animate attributeName="ry" values="{ry:.1f};{ry2:.1f};{ry:.1f}" dur="{d2}s" repeatCount="indefinite" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/></ellipse></g>'
            .format(a=i * 50 * (1 if i % 2 else -1), b=i * 50 * (1 if i % 2 else -1) + (360 if i % 2 else -360), cx=cx, cy=cy, d=dur,
                    rx=rx, ry=rx * (.25 + i * .1), ry2=rx * (.85 - i * .08), sw=sw, i=i, u=uid, d2=6 + i * 1.7))
    grads = ''.join('<linearGradient id="rg%d%s"><stop offset="0" stop-color="%s" stop-opacity="0"/><stop offset=".5" stop-color="%s" stop-opacity=".9"/>'
                    '<stop offset="1" stop-color="%s" stop-opacity=".1"/></linearGradient>' % (i, uid, c, c, c) for i, c in enumerate(cols))
    return grads, '''<circle cx="{cx}" cy="{cy}" r="{h:.0f}" fill="url(#halo{u})"><animate attributeName="opacity" values=".7;1;.7" dur="6s" repeatCount="indefinite"/></circle>
<g clip-path="url(#oc{u})"><circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#ob{u})"/><g filter="url(#ob2{u})" style="mix-blend-mode:screen">{rings}</g></g>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#og{u})"/><circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#ogl{u})"/><circle cx="{cx}" cy="{cy}" r="{r1}" fill="none" stroke="#FFFFFF" stroke-opacity=".14"/>'''.format(
        cx=cx, cy=cy, r=r, r1=r - .5, h=r * 1.75, u=uid, rings=''.join(rings))


def svg(theme):
    t = THEMES[theme]
    u = theme[0]
    R = 26
    stops = ''.join('<stop offset="%.2f" stop-color="%s"/>' % (i / (len(t.get('glow', GLOW))), c) for i, c in enumerate(t.get('glow', GLOW) + [t.get('glow', GLOW)[0]]))
    og, orb_svg = orb(985, 200, 118, u)
    edge_rect = '<rect x="4" y="4" width="%d" height="%d" rx="%d" fill="none" stroke="url(#eg%s)"' % (W - 8, H - 8, R, u)
    title = 'kwy404, Alexandre Kohler, Senior Full Stack Software Engineer'
    desc = ('Alexandre Kohler (kwy404), Senior Full Stack Software Engineer in Brusque, Brazil, maker of Voodoo.js, Monsoon and glyphfox, '
            'with %d merged pull requests in %d organizations.' % (PRS, ORGS))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">{title}</title><desc id="d">{desc}</desc>
<defs>
<linearGradient id="eg{u}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="{H}">{stops}<animateTransform attributeName="gradientTransform" type="rotate" values="0 600 210;360 600 210" dur="14s" repeatCount="indefinite"/></linearGradient>
<radialGradient id="halo{u}"><stop offset="0" stop-color="#CFE3FF" stop-opacity=".32"/><stop offset=".5" stop-color="#D8CDFF" stop-opacity=".1"/><stop offset="1" stop-color="#CFE3FF" stop-opacity="0"/></radialGradient>
<radialGradient id="ob{u}" cx=".5" cy=".58" r=".6"><stop offset="0" stop-color="#151722"/><stop offset="1" stop-color="#000"/></radialGradient>
<radialGradient id="og{u}" cx=".34" cy=".26" r=".5"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".45" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<radialGradient id="ogl{u}"><stop offset=".6" stop-color="#CFE3FF" stop-opacity="0"/><stop offset=".85" stop-color="#CFE3FF" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity=".42"/></radialGradient>
{og}
<clipPath id="oc{u}"><circle cx="985" cy="200" r="118"/></clipPath>
<clipPath id="card{u}"><rect width="{W}" height="{H}" rx="{R + 4}"/></clipPath>
<filter id="ob2{u}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5"/></filter>
<filter id="bl{u}" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="14"/></filter>
<filter id="ng{u}" x="-10%" y="-30%" width="120%" height="160%"><feGaussianBlur stdDeviation="8"/></filter>
</defs>
<rect width="{W}" height="{H}" rx="{R + 4}" fill="{t['bg']}"/>
<g clip-path="url(#card{u})" opacity="{t['edge']}">
 {edge_rect} stroke-width="26" filter="url(#bl{u})" opacity=".55"><animate attributeName="opacity" values=".4;.7;.4" dur="7s" repeatCount="indefinite"/></rect>
 {edge_rect} stroke-width="2.5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"><animate attributeName="stroke-dashoffset" from="1" to="0" dur="1.8s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/></rect>
</g>
{orb_svg}
<text x="72" y="74" fill="{t['mut']}" font-family="{MONO}" font-size="16" letter-spacing=".5">ALEXANDRE KOHLER</text>
<use href="#nm{u}" filter="url(#ng{u})" opacity=".0"><animate attributeName="opacity" values="0;.55;.25;.55" keyTimes="0;.3;.65;1" dur="8s" begin="2.4s" repeatCount="indefinite"/></use>
{name_paths(72, 96, 1.42, t['name'], 'nm' + u)}
<text x="72" y="318" fill="{t['fg']}" font-family="{SANS}" font-size="27" font-weight="600" letter-spacing="-.5">Senior full stack engineer in Brazil.</text>
<text x="72" y="350" fill="{t['mut']}" font-family="{SANS}" font-size="19">Maker of Voodoo.js, Monsoon and glyphfox.</text>
<text x="72" y="388" fill="{t['dim']}" font-family="{MONO}" font-size="17"><tspan fill="{t['fg']}">{PRS}</tspan> merged pull requests   <tspan fill="{t['fg']}">{ORGS}</tspan> organizations</text>
</svg>
'''


if __name__ == '__main__':
    for th in THEMES:
        s = svg(th)
        (HERE / (th + '.svg')).write_text(s, encoding='utf-8')
        print(th + '.svg', len(s.encode()), 'bytes', PRS, ORGS)
