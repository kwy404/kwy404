#!/usr/bin/env python3
"""Builds dark.svg and light.svg, the profile banner of kwy404.

A black canvas (off white in the light version) with one living light on the
right: a few blurred shapes that slowly drift, like a voice assistant orb. The
name, one line of role text and the merged pull request totals sit on the left.
Totals are read from MERGED.md. Text uses a system font stack, no web fonts.

Usage: python gen_banner.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
m = re.search(r'^(\d+) merged pull requests in (\d+) organizations', (HERE / 'MERGED.md').read_text(encoding='utf-8'), re.M)
PRS, ORGS = int(m.group(1)), int(m.group(2))

W, H = 1280, 480
SANS = "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

THEMES = {
    'dark': dict(bg='#000000', border='#FFFFFF', border_op=.09, text='#F5F5F7', role='#A8A8B0', muted='#83838C', line_op=.12,
                 ice='#BCD6FF', vio='#B3A8FF', teal='#9FE2D6', core='#FFFFFF', halo='#96B4FF', halo_op=.16, blend='screen', o=1),
    'light': dict(bg='#FAFAF9', border='#000000', border_op=.08, text='#0A0A0B', role='#4A4A52', muted='#6A6A72', line_op=.12,
                  ice='#7FA8F5', vio='#9A8CF2', teal='#6CCBBB', core='#FFFFFF', halo='#8FA8F0', halo_op=.22, blend='multiply', o=.85),
}

TITLE = 'kwy404, Alexandre Kohler, Senior Full Stack Software Engineer'
DESC = (f'Alexandre Kohler (kwy404), Senior Full Stack Software Engineer in Brusque, Brazil. '
        f'{PRS} merged pull requests in {ORGS} organizations, including Google, Microsoft, Meta, Apple, '
        'Amazon Web Services, Mozilla, NVIDIA, Netflix and Cloudflare.')


def build(theme):
    t = THEMES[theme]
    cx, cy = 1010, 240
    css = (
        '.o{transform-box:fill-box;transform-origin:center}'
        '.a{animation:a 18s ease-in-out infinite}.b{animation:b 23s ease-in-out infinite}'
        '.c{animation:c 27s ease-in-out infinite}.d{animation:d 12s ease-in-out infinite}'
        '.r{transform-box:fill-box;transform-origin:center;animation:r 30s linear infinite}'
        '.h{animation:h 9s ease-in-out infinite}'
        '@keyframes a{0%,100%{transform:translate(0,0) scale(1)}33%{transform:translate(22px,-16px) scale(1.08,.94)}66%{transform:translate(-16px,14px) scale(.94,1.06)}}'
        '@keyframes b{0%,100%{transform:translate(0,0) scale(1)}40%{transform:translate(-24px,16px) scale(.92,1.1)}75%{transform:translate(16px,-18px) scale(1.07,.95)}}'
        '@keyframes c{0%,100%{transform:translate(0,0) scale(1)}30%{transform:translate(18px,10px) scale(1.1)}70%{transform:translate(-20px,-14px) scale(.9,1.05)}}'
        '@keyframes d{0%,100%{transform:scale(1);opacity:.9}50%{transform:scale(1.12,.92);opacity:1}}'
        '@keyframes r{to{transform:rotate(360deg)}}'
        '@keyframes h{0%,100%{opacity:.75}50%{opacity:1}}'
        '@media (prefers-reduced-motion:reduce){.a,.b,.c,.d,.r,.h{animation:none}}'
    )

    def rg(i, color, op):
        return (f'<radialGradient id="{i}"><stop offset="0" stop-color="{color}" stop-opacity="{op}"/>'
                f'<stop offset=".55" stop-color="{color}" stop-opacity="{op * .35:.2f}"/>'
                f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')

    defs = ''.join([
        rg('gi', t['ice'], .95 * t['o']), rg('gv', t['vio'], .85 * t['o']), rg('gt', t['teal'], .6 * t['o']),
        rg('gc', t['core'] if theme == 'dark' else t['ice'], .95 if theme == 'dark' else .55),
        f'<radialGradient id="gh"><stop offset="0" stop-color="{t["halo"]}" stop-opacity="{t["halo_op"]}"/>'
        f'<stop offset="1" stop-color="{t["halo"]}" stop-opacity="0"/></radialGradient>',
        f'<linearGradient id="gr" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["ice"]}" stop-opacity="0"/>'
        f'<stop offset=".35" stop-color="{t["ice"]}" stop-opacity=".9"/><stop offset=".6" stop-color="{t["vio"]}" stop-opacity=".8"/>'
        f'<stop offset=".85" stop-color="{t["teal"]}" stop-opacity=".6"/><stop offset="1" stop-color="{t["teal"]}" stop-opacity="0"/></linearGradient>',
        '<filter id="bl" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="26"/></filter>',
        '<filter id="bs" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="7"/></filter>',
        f'<clipPath id="cp"><rect width="{W}" height="{H}" rx="18"/></clipPath>',
        f'<linearGradient id="fade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["bg"]}" stop-opacity="1"/>'
        f'<stop offset="1" stop-color="{t["bg"]}" stop-opacity="0"/></linearGradient>',
    ])

    orb = (
        f'<ellipse class="h" cx="{cx}" cy="{cy}" rx="420" ry="330" fill="url(#gh)"/>'
        f'<g filter="url(#bl)" style="mix-blend-mode:{t["blend"]}">'
        f'<circle class="o a" cx="{cx - 30}" cy="{cy - 20}" r="135" fill="url(#gi)"/>'
        f'<circle class="o b" cx="{cx + 40}" cy="{cy}" r="128" fill="url(#gv)"/>'
        f'<circle class="o c" cx="{cx}" cy="{cy + 40}" r="118" fill="url(#gt)"/>'
        f'<circle class="o d" cx="{cx}" cy="{cy}" r="78" fill="url(#gc)"/>'
        '</g>'
        f'<g filter="url(#bs)" opacity=".75"><circle class="r" cx="{cx}" cy="{cy}" r="150" fill="none" stroke="url(#gr)" stroke-width="5"/></g>'
        f'<circle cx="{cx}" cy="{cy}" r="196" fill="none" stroke="{t["border"]}" stroke-opacity="{t["line_op"] * .6:.3f}"/>'
    )

    x = 72
    text = (
        f'<text x="{x}" y="112" font-family="{MONO}" font-size="14" letter-spacing="2.2" fill="{t["muted"]}">ALEXANDRE KOHLER  /  BRUSQUE, BRAZIL</text>'
        f'<text x="{x - 6}" y="236" font-family="{SANS}" font-size="128" font-weight="600" letter-spacing="-6" fill="{t["text"]}">kwy404</text>'
        f'<text x="{x}" y="286" font-family="{SANS}" font-size="24" letter-spacing="-.3" fill="{t["role"]}">Senior full stack engineer. Open source tools and fixes upstream.</text>'
        f'<line x1="{x}" y1="334" x2="{x + 520}" y2="334" stroke="{t["border"]}" stroke-opacity="{t["line_op"]}"/>'
        f'<line x1="{x + 236}" y1="334" x2="{x + 236}" y2="414" stroke="{t["border"]}" stroke-opacity="{t["line_op"]}"/>'
        f'<text x="{x}" y="386" font-family="{MONO}" font-size="44" letter-spacing="-2" fill="{t["text"]}">{PRS}</text>'
        f'<text x="{x}" y="412" font-family="{SANS}" font-size="15" fill="{t["muted"]}">merged pull requests</text>'
        f'<text x="{x + 262}" y="386" font-family="{MONO}" font-size="44" letter-spacing="-2" fill="{t["text"]}">{ORGS}</text>'
        f'<text x="{x + 262}" y="412" font-family="{SANS}" font-size="15" fill="{t["muted"]}">organizations</text>'
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">'
        f'<title id="t">{TITLE}</title><desc id="d">{DESC}</desc><style>{css}</style><defs>{defs}</defs>'
        f'<g clip-path="url(#cp)"><rect width="{W}" height="{H}" fill="{t["bg"]}"/>{orb}'
        '</g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="17.5" fill="none" stroke="{t["border"]}" stroke-opacity="{t["border_op"]}"/>'
        f'{text}</svg>\n'
    )


if __name__ == '__main__':
    for theme in THEMES:
        svg = build(theme)
        (HERE / f'{theme}.svg').write_text(svg, encoding='utf-8', newline='\n')
        print(f'{theme}.svg {len(svg.encode("utf-8"))} bytes, {PRS} merged pull requests in {ORGS} organizations')
