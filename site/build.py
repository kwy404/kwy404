#!/usr/bin/env python3
"""Builds the portfolio into ../docs (GitHub Pages, main branch, /docs folder).

Usage: python site/build.py            build, validate and print a summary
       python site/build.py --offline  never touch the network (uses the cache only)

Inputs (all data, no code changes needed for content updates):
  README.md                  merged pull request totals, counts per organization, highlights, projects table
  MERGED.md                  every merged pull request, grouped by organization
  site/data/projects.json    own projects (one entry per project, text in en, pt, es and ja)
  site/data/profile.json     links, stack, library versions
  site/i18n/<lang>.json      interface text per language
  site/assets/site.css, site/assets/app.js, site/art/*.svg
Python 3.8+ standard library only. Chrome or Edge, when found, renders the og images.
"""
import codecs
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, 'docs')
CACHE = os.path.join(HERE, '.cache')
OFFLINE = '--offline' in sys.argv
LANGS = ['en', 'pt', 'es', 'ja']
KEEP = {'resume', 'ae9dd67f5a08f07494da862134bf77d4.txt'}  # not generated here
ALLOWED_HOSTS = {'cdn.jsdelivr.net'}
FONT_FILES = ['geist-latin.woff2', 'mono-latin.woff2']  # self hosted, site/fonts
WARN = []


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(rel, text):
    path = os.path.join(DOCS, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def e(s):
    return html.escape(str(s), quote=True)


def fmt(s, **kw):
    for k, v in kw.items():
        s = s.replace('{%s}' % k, str(v))
    return s


# ---------------------------------------------------------------- data from README.md and MERGED.md

def md_inline(s):
    """Markdown title text to safe HTML: unescape \\[ \\], code spans."""
    s = re.sub(r'\\([\[\]\\_*`|])', r'\1', s)
    parts = s.split('`')
    out = []
    for i, p in enumerate(parts):
        out.append('<code>%s</code>' % e(p) if i % 2 else e(p))
    return ''.join(out)


def parse_merged():
    text = read(os.path.join(ROOT, 'MERGED.md'))
    m = re.search(r'^(\d+) merged pull requests in (\d+) organizations', text, re.M)
    head_prs, head_orgs = int(m.group(1)), int(m.group(2))
    orgs = []
    cur = repo = None
    for line in text.splitlines():
        h = re.match(r'^### <a href="https://github.com/([^"]+)"><img src="([^"]+)"[^>]*></a> (.+?) <sub>(\d+)</sub>$', line)
        if h:
            cur = {'login': h.group(1), 'avatar': h.group(2), 'name': h.group(3).strip(), 'count': int(h.group(4)), 'repos': [], 'note': ''}
            cur['slug'] = re.sub(r'[^a-z0-9]+', '-', cur['name'].lower()).strip('-')
            orgs.append(cur)
            repo = None
            continue
        if cur is None:
            continue
        r = re.match(r'^\|\s*(.*?)\s*\|\s*\[(.+?)\]\((https://github\.com/[^)]+/pull/\d+)\)(?:<br><sub>(.*?)</sub>)?\s*\|$', line)
        if r:
            cell = r.group(1).strip()
            if cell:
                rm = re.match(r'\[([^\]]+)\]\(([^)]+)\)(?:<br><sub>(.*?)</sub>)?', cell)
                repo = {'name': rm.group(1), 'url': rm.group(2), 'desc': rm.group(3) or '', 'prs': []}
                cur['repos'].append(repo)
            num = r.group(3).rsplit('/', 1)[1]
            note = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'', r.group(4) or '')
            repo['prs'].append({'title': md_inline(r.group(2)), 'url': r.group(3), 'num': num, 'note': md_inline(note) if note else ''})
            continue
        if line and not line.startswith('|') and not line.startswith('#') and not cur['repos']:
            cur['note'] = (cur['note'] + ' ' + line).strip()
    return head_prs, head_orgs, orgs


def parse_readme():
    text = read(os.path.join(ROOT, 'README.md'))
    m = re.search(r'\*\*(\d+) merged pull requests in (\d+) organizations\.\*\*', text)
    total, n_orgs = int(m.group(1)), int(m.group(2))
    line = re.search(r'\*\*Merged pull requests by organization:\*\* (.+)', text).group(1)
    counts = {}
    ones = re.search(r'(?:, )?([^()]+?) \(1 each\)\.$', line)
    for name, n in re.findall(r'(?:^|, )([^,(]+?) \((\d+)\)', line):
        counts[name.strip()] = int(n)
    if ones:
        rest = ones.group(1)
        for name in re.split(r', | and ', rest):
            counts[name.strip()] = 1
    highlights = []
    sec = text.split('### Highlights', 1)[1].split('\n## ', 1)[0]
    for r in re.finditer(r'^\| \[([^\]]+)\]\(([^)]+)\) \| ([^|]+) \| \[(.+)\]\(([^)]+)\) \|$', sec, re.M):
        highlights.append({'repo': r.group(1), 'repo_url': r.group(2), 'stars': r.group(3).strip(), 'title': md_inline(r.group(4)), 'url': r.group(5)})
    proj_sec = text.split('## Open source projects', 1)[1].split('\n## ', 1)[0]
    readme_projects = re.findall(r'<a href="https://github.com/kwy404/([^"]+)"><b>', proj_sec)
    return total, n_orgs, counts, highlights, readme_projects


# ---------------------------------------------------------------- network cache (logos, avatars, icons)

def fetch(url, name):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    if OFFLINE:
        WARN.append('offline, missing ' + url)
        return None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'portfolio-build/1.0'})
        data = urllib.request.urlopen(req, timeout=40).read()
        with open(path, 'wb') as f:
            f.write(data)
        return path
    except Exception as ex:  # keep building, report it
        WARN.append('download failed %s (%s)' % (url, ex))
        return None


def asset_logo(url, key):
    ext = '.svg' if url.split('?')[0].endswith('.svg') else '.png'
    name = 'logo-%s%s' % (key, ext)
    if not url.startswith('http'):
        src = os.path.join(ROOT, url)
        if not os.path.isfile(src) or os.path.getsize(src) == 0:
            print('Data check failed:\n  broken local logo path %s' % url)
            sys.exit(1)
    else:
        src = fetch(url, name)
    if not src:
        return None
    dst = os.path.join(DOCS, 'assets', 'logos', name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    return 'assets/logos/' + name


ICON_NAMES = ['sun', 'moon', 'search', 'x', 'check', 'copy', 'mail', 'globe', 'map-pin', 'git-merge', 'git-pull-request',
              'git-branch', 'package', 'sparkles', 'layers', 'terminal', 'rocket', 'star', 'external-link', 'code', 'server',
              'database', 'cloud', 'smartphone', 'arrow-right', 'arrow-up', 'arrow-up-right', 'menu', 'chevron-down',
              'brand-github', 'brand-linkedin', 'download', 'file-text', 'briefcase', 'users', 'wrench', 'zap', 'heart',
              'app-window', 'library', 'puzzle', 'cube', 'hammer', 'clock', 'shield', 'filter', 'building', 'send', 'bug',
              'compass', 'message-circle', 'phone', 'grid', 'award', 'trophy', 'eye']


def load_icons(profile):
    path = os.path.join(HERE, 'data', 'icons.json')
    have = load(path) if os.path.exists(path) else {}
    missing = [n for n in ICON_NAMES if n not in have]
    if missing:
        src = fetch(profile['libs'][2]['icons'], 'glyphfox-icons.json')
        if src:
            allicons = load(src)
            for n in missing:
                if n in allicons:
                    have[n] = allicons[n]['body']
                else:
                    WARN.append('glyphfox has no icon ' + n)
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                json.dump({k: have[k] for k in sorted(have)}, f, indent=0, ensure_ascii=False)
    return have


ICONS = {}


def icon(name, cls='i'):
    body = ICONS.get(name)
    if body is None:
        WARN.append('icon missing ' + name)
        body = '<circle cx="12" cy="12" r="9"/>'
    return '<svg class="%s" width="24" height="24" aria-hidden="true" focusable="false"><use href="#g-%s"/></svg>' % (cls, name if name in ICONS else 'missing')


def sprite():
    syms = ''.join('<symbol id="g-%s" viewBox="0 0 24 24">%s</symbol>' % (k, v) for k, v in sorted(ICONS.items()))
    return ('<svg class="k-sprite" width="0" height="0" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" '
            'stroke-linecap="round" stroke-linejoin="round"><symbol id="g-missing" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/></symbol>%s</svg>' % syms)


def art(name):
    return read(os.path.join(HERE, 'art', name + '.svg')).strip()


# ---------------------------------------------------------------- page pieces

def url_for(lang, rel=''):
    return ('' if lang == 'en' else lang + '/') + rel


def head(ctx, lang, title, desc, rel, alternates, extra_ld, og_img):
    P, T = ctx['profile'], ctx['t'][lang]
    base = P['base_url']
    canon = base + rel
    out = ['<!doctype html>',
           '<html lang="%s" data-base="%s"%s>' % (T['html_lang'], P['base_path'], ' data-root="1"' if rel == '' else ''),
           '<head>', '<meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">',
           '<meta name="color-scheme" content="dark">',
           '<title>%s</title>' % e(title),
           '<script>%s</script>' % ctx['boot_js'],
           '<meta name="description" content="%s">' % e(desc),
           '<meta name="author" content="%s">' % e(P['name']),
           '<meta name="robots" content="index,follow,max-image-preview:large">',
           '<link rel="canonical" href="%s">' % canon]
    alternates_ld = [] if rel == '404.html' else alternates
    for l2, r2 in alternates_ld:
        out.append('<link rel="alternate" hreflang="%s" href="%s">' % (ctx['t'][l2]['hreflang'], base + r2))
    if alternates_ld:
        out.append('<link rel="alternate" hreflang="x-default" href="%s">' % (base + alternates[0][1]))
    out += ['<meta name="theme-color" content="#000000">',
            '<meta property="og:type" content="profile">',
            '<meta property="og:site_name" content="kwy404">',
            '<meta property="og:title" content="%s">' % e(title),
            '<meta property="og:description" content="%s">' % e(desc),
            '<meta property="og:url" content="%s">' % canon,
            '<meta property="og:locale" content="%s">' % T['og_locale'],
            '<meta property="og:image" content="%s">' % (base + og_img),
            '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
            '<meta property="og:image:alt" content="%s">' % e(ctx['og_alt'][lang]),
            '<meta property="profile:username" content="kwy404">',
            '<meta name="twitter:card" content="summary_large_image">',
            '<meta name="twitter:title" content="%s">' % e(title),
            '<meta name="twitter:description" content="%s">' % e(desc),
            '<meta name="twitter:image" content="%s">' % (base + og_img),
            '<link rel="icon" href="%sassets/favicon.svg" type="image/svg+xml">' % P['base_path'],
            '<link rel="icon" href="%sassets/favicon-32.png" sizes="32x32" type="image/png">' % P['base_path'],
            '<link rel="apple-touch-icon" href="%sassets/apple-touch-icon.png">' % P['base_path'],
            '<link rel="manifest" href="%ssite.webmanifest">' % P['base_path'],
            '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>',
            '<link rel="preload" href="%sassets/fonts/geist-latin.woff2" as="font" type="font/woff2" crossorigin>' % P['base_path'],
            '<style>%s</style>' % ctx['css'],
            '<script src="%s" defer data-manual data-no-styles></script>' % P['libs'][1]['js'],
            '<script src="%s" defer></script>' % (P['base_path'] + ctx['app_js'])]
    for ld in extra_ld:
        out.append('<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False, separators=(',', ':')))
    out.append('</head>')
    return '\n'.join(out)


def header(ctx, lang, page, alternates):
    P, T = ctx['profile'], ctx['t'][lang]
    N = T['nav']
    home = P['base_path'] + url_for(lang)
    onhome = page == 'home'
    a = lambda frag: ('#' + frag) if onhome else (home + '#' + frag)
    links = [(a('projects'), N['projects']), (a('open-source'), N['oss']), (a('stack'), N['stack']), (a('contact'), N['contact'])]
    nav = ''.join('<li><a href="%s">%s</a></li>' % (h, e(x)) for h, x in links)
    langs = ''.join('<li role="none"><a role="menuitem" href="%s" lang="%s" hreflang="%s" data-lang="%s"%s>'
                    '<span class="k-lang-code">%s</span>%s</a></li>' % (
                        P['base_path'] + r2, ctx['t'][l2]['html_lang'], ctx['t'][l2]['hreflang'], l2,
                        ' aria-current="true"' if l2 == lang else '', ctx['t'][l2]['short'], e(ctx['t'][l2]['label']))
                    for l2, r2 in alternates)
    hire_href = P['base_path'] + ctx['t'][lang]['hire']['path']
    return '''<a class="k-skip" href="#main">{skip}</a>
<div class="k-edge" aria-hidden="true"><div class="k-edge-bloom"><i></i><i class="f"></i></div><div class="k-edge-core"><i></i><i class="f"></i></div></div>
<header class="k-head" data-head>
 <div class="k-wrap k-head-in">
  <a class="k-brand" href="{home}" aria-label="kwy404, {homel}">{mark}<span>kwy404</span></a>
  <nav class="k-nav" aria-label="{menu}" v-data="menu()" @keydown.escape.window="close()" @click.outside="close()">
   <button class="k-icon-btn k-menu-btn" type="button" aria-controls="k-nav-list" :aria-expanded="String(open)" @click="toggle()" aria-label="{menu}">{menu_i}</button>
   <ul id="k-nav-list" class="k-nav-list" :class="{{'is-open': open}}" @click="close()">{nav}</ul>
  </nav>
  <div class="k-tools">
   <div class="k-lang" v-data="langs()" @keydown="key($event)" @focusout="blur($event)" @click.outside="open = false">
    <button class="k-chip-btn" type="button" aria-haspopup="menu" aria-controls="k-lang-menu" :aria-expanded="String(open)" @click="toggle()">{globe}<span>{short}</span><span class="sr-only">, {langl}</span>{chev}</button>
    <ul id="k-lang-menu" class="k-pop" role="menu" aria-label="{langl}" :class="{{'is-open': open}}">{langs}</ul>
   </div>
   <a class="k-icon-btn" style="display:inline-grid;place-items:center" href="https://github.com/sponsors/kwy404" rel="noopener" aria-label="Sponsor" title="Sponsor"><svg viewBox="0 0 24 24" width="20" height="20" style="fill:#ea4aaa;stroke:none" aria-hidden="true" focusable="false"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.2 3 4.5 6.6 4.5c2.2 0 4 1.2 5.4 3.1 1.4-1.9 3.2-3.1 5.4-3.1 3.6 0 5.7 3.7 4.2 7.2C19.5 16.4 12 21 12 21z"/></svg></a>
   <a class="k-btn k-btn-sm k-btn-primary k-hide-sm" href="{hire}">{hirel}</a>
  </div>
 </div>
</header>'''.format(skip=e(N['skip']), home=home, homel=e(N['home']), mark=ctx['mark'], projects=e(N['projects']),
                    menu=e(N['menu']), menu_i=icon('menu'), nav=nav, globe=icon('globe'), short=T['short'], langl=e(N['lang']),
                    chev=icon('chevron-down', 'i i-chev'), langs=langs, theme=e(N['theme']), sun=icon('sun', 'i i-sun'),
                    moon=icon('moon', 'i i-moon'), hire=hire_href, hirel=e(N['hire']))


def footer(ctx, lang):
    P, T = ctx['profile'], ctx['t'][lang]
    F = T['footer']
    home = P['base_path'] + url_for(lang)
    feats = ''.join('<li><a href="%s">%s</a></li>' % (e(p['site']), e(p['name'])) for p in ctx['featured'])
    langs = ''.join('<li><a href="%s" lang="%s" data-lang="%s">%s</a></li>' % (P['base_path'] + url_for(l2), ctx['t'][l2]['html_lang'], l2, e(ctx['t'][l2]['label'])) for l2 in LANGS)
    libs = P['libs']
    built = '%s <a href="%s">%s</a>, <a href="%s">%s</a> %s <a href="%s">%s</a>' % (
        e(F['built']), libs[0]['url'], libs[0]['name'], libs[1]['url'], libs[1]['name'], e(F['and']), libs[2]['url'], libs[2]['name'])
    return '''<footer class="k-foot">
 <div class="k-wrap">
  <div class="k-foot-grid">
   <div class="k-foot-brand">
    <a class="k-brand" href="{home}">{mark}<span>kwy404</span></a>
    <p>{tagline}</p>
    <p class="k-built">{built}.</p>
   </div>
   <div><h2 class="k-foot-h">{fp}</h2><ul>{feats}</ul></div>
   <div><h2 class="k-foot-h">{fo}</h2><ul><li><a href="{merged}">{fm}</a></li><li><a href="{home}#open-source">{oss}</a></li><li><a href="{gh}">{fpro}</a></li></ul></div>
   <div><h2 class="k-foot-h">{fe}</h2><ul><li><a href="{gh}">GitHub</a></li><li><a href="{npm}">npm</a></li><li><a href="https://github.com/sponsors/kwy404" rel="noopener">Sponsor</a></li><li><a href="{li}">LinkedIn</a></li><li><a href="mailto:{mail}">{mail}</a></li></ul></div>
   <div><h2 class="k-foot-h">{fs}</h2><ul>{langs}</ul></div>
  </div>
  <div class="k-foot-bar"><p>&copy; {year} {name}. {lic}</p><a class="k-foot-what" href="{base}what/">/what</a><a class="k-top" href="#top">{arrow}<span>{top}</span></a></div>
 </div>
</footer>'''.format(base=P['base_path'], home=home, mark=ctx['mark'], tagline=e(F['tagline']), built=built, fp=e(F['projects']), feats=feats,
                    fo=e(F['oss']), merged=P['merged_md'], fm=e(F['merged']), oss=e(T['nav']['oss']), gh=P['github'],
                    fpro=e(F['profile']), fe=e(F['elsewhere']), npm=P['npm'], li=P['linkedin'], mail=P['email'],
                    fs=e(F['site']), langs=langs, year=date.today().year, name=e(P['name']), lic=e(F['license']),
                    arrow=icon('arrow-up'), top=e(F['top']))


def page(ctx, lang, title, desc, rel, alternates, body, ld, page_kind):
    og = 'assets/og-%s.png' % lang
    return '\n'.join([head(ctx, lang, title, desc, rel, alternates, ld, og),
                      '<body id="top" class="k-body k-page-%s">' % page_kind, sprite(),
                      header(ctx, lang, page_kind, alternates),
                      '<main id="main">', body, '</main>', footer(ctx, lang),
                      '<script type="application/json" id="k-i18n">%s</script>' % json.dumps(ctx['js_i18n'][lang], ensure_ascii=False),
                      '</body>', '</html>', ''])


def section_head(eyebrow, h2, lead, ident, line):
    return ('<div class="k-sec-head rv"><p class="k-eyebrow"><span class="k-idx">%02d</span>%s</p>'
            '<h2 id="%s-title" class="k-h2">%s</h2><p class="k-lead">%s</p></div>') % (line, e(eyebrow), ident, e(h2), e(lead))


def stat(n, label, ic=None, suffix=''):
    return ('<div class="k-stat rv"><strong class="k-num" data-count="%d">%d%s</strong><span>%s</span></div>') % (n, n, suffix, e(label))


ORB = ('<div class="k-orb{cls}" data-orb aria-hidden="true"><span class="k-orb-halo"></span><span class="k-orb-in"><i class="r1"></i><i class="r2"></i>'
       '<i class="r3"></i><i class="r4"></i></span><span class="k-orb-glass"></span></div>')


def orb(cls=''):
    return ORB.format(cls=(' ' + cls) if cls else '')


def words(text, start=0):
    """Splits a heading into words that fade up one by one; languages without spaces stay whole."""
    parts = text.split(' ')
    return ' '.join('<span class="w" style="--i:%d">%s</span>' % (start + i, e(p)) for i, p in enumerate(parts))


# ---------------------------------------------------------------- the network map (hero)

MAP_LINES = 8  # organizations with their own gray tone


def top_orgs(orgs):
    return sorted(orgs, key=lambda o: -o['count'])[:MAP_LINES]


def hero(ctx, lang):
    T = ctx['t'][lang]
    H = T['hero']
    S = ctx['stats']
    P = ctx['profile']
    stats = ''.join([stat(S['prs'], H['stat_prs']), stat(S['orgs'], H['stat_orgs']), stat(S['projects'], H['stat_projects']), stat(S['npm'], H['stat_npm'])])
    hire = P['base_path'] + T['hire']['path']
    if lang == 'ja':
        h1 = '<span class="w" style="--i:0">%s</span><span class="w k-dim" style="--i:1">%s</span>' % (e(H['h1a']), e(H['h1b']))
    else:
        n = len(H['h1a'].split(' '))
        h1 = words(H['h1a']) + ' <span class="k-dim">%s</span>' % words(H['h1b'], n)
    hl = ctx['highlights'][0] if ctx['highlights'] else None
    term = [('$', 'gh search prs --author kwy404 --merged'), ('', '%d merged pull requests in %d organizations' % (S['prs'], S['orgs']))]
    if hl:
        term += [('$', 'git log %s --oneline -1' % hl['repo']), ('', re.sub(r'<[^>]+>', '', html.unescape(hl['title'])))]
    term += [('$', 'npm i voodoojs monsooncss glyphfox'), ('', 'ready')]
    tlines = ''.join('<span class="k-tl%s">%s%s</span>' % (' k-tc' if p else ' k-to', '<b>$</b> ' if p else '', e(x)) for p, x in term)
    return '''<section class="k-hero" aria-labelledby="hero-title" data-hero>
 <div class="k-hero-light" aria-hidden="true"></div>
 <div class="k-wrap k-hero-in">
  <p class="k-pill k-rise"><span class="k-live" aria-hidden="true"></span><span>{eyebrow}</span></p>
  <div class="k-hero-row">
   <h1 id="hero-title" class="k-h1">{h1}</h1>
   {orb}
  </div>
  <p class="k-hero-lead k-rise" style="--d:.35s">{lead}</p>
  <div class="k-cta k-rise" style="--d:.5s">
   <a class="k-btn k-btn-primary k-btn-lg" href="#projects" data-charge>{cta}{arrow}</a>
   <a class="k-btn k-btn-ghost k-btn-lg" href="{hire}" data-charge>{cta2}</a>
  </div>
  <div class="k-hero-base">
   <div class="k-board k-board-4">{stats}</div>
   <div class="k-term k-rise" style="--d:.65s" role="group" aria-label="terminal"><div class="k-term-bar" aria-hidden="true"><i></i><i></i><i></i><span>~/kwy404</span></div><pre class="k-term-body" data-term translate="no">{tlines}<span class="k-caret" aria-hidden="true"></span></pre></div>
  </div>
 </div>
</section>'''.format(orb=orb('k-orb-hero'), eyebrow=e(H['eyebrow']), h1=h1, lead=e(H['lead']), cta=e(H['cta']), arrow=icon('arrow-right'),
                     hire=hire, cta2=e(H['cta2']), stats=stats, tlines=tlines)


def marquee(ctx, lang):
    items = ''.join('<li>%s</li>' % e(o['name']) for o in ctx['orgs'])
    return '''<section class="k-ticker" aria-label="{label}">
 <p class="k-ticker-label"><span class="k-ticker-lamp" aria-hidden="true"></span>{label}</p>
 <div class="k-ticker-win"><div class="k-ticker-track"><ul>{items}</ul><ul aria-hidden="true">{items}</ul></div></div>
</section>'''.format(label=e(ctx['t'][lang]['marquee']), items=items)


CAT_ICON = {'frameworks': 'layers', 'libraries': 'library', 'tools': 'wrench', 'apps': 'app-window'}
CAT_LINE = {'frameworks': 1, 'libraries': 2, 'tools': 3, 'apps': 4}


def project_card(ctx, lang, p):
    T = ctx['t'][lang]['projects']
    tx = p['i18n'].get(lang) or p['i18n']['en']
    links = []
    if p.get('app'):
        links.append('<a class="k-btn k-btn-sm k-btn-primary" href="%s">%s%s</a>' % (e(p['app']), icon('rocket'), e(T['app'])))
    if p.get('site'):
        links.append('<a class="k-btn k-btn-sm k-btn-soft" href="%s">%s%s</a>' % (e(p['site']), icon('globe'), e(T['website'])))
    if p.get('npm'):
        links.append('<a class="k-btn k-btn-sm k-btn-soft" href="https://www.npmjs.com/package/%s">%s%s</a>' % (e(p['npm']), icon('package'), e(T['npm'])))
    links.append('<a class="k-btn k-btn-sm k-btn-soft" href="https://github.com/%s">%s%s</a>' % (e(p['repo']), icon('brand-github'), e(T['source'])))
    tags = ''.join('<li>%s</li>' % e(t) for t in p.get('tags', []))
    feat = p.get('featured')
    size = 72 if feat else 44
    logo = '<img src="%s" alt="%s logo" width="%d" height="%d" loading="lazy" decoding="async">' % (
        p['logo_local'], e(p['name']), size, size) if p.get('logo_local') else icon(CAT_ICON[p['category']])
    badge = '<span class="k-badge k-badge-feat">%s%s</span>' % (icon('star', 'i i-xs'), e(T['featured'])) if feat else ''
    npm_line = '<p class="k-pc-npm" v-pre><code>npm i %s</code></p>' % e(p['npm']) if (feat and p.get('npm')) else ''
    return '''<article class="k-pc{fc}" id="p-{slug}" style="--c:var(--l{line})" :class="{{'is-hidden': !show('{slug}')}}">
 <div class="k-pc-top">
  <span class="k-pc-logo">{logo}</span>
  <div class="k-pc-title"><h3><a href="{href}">{name}</a></h3><p class="k-pc-tag" v-pre>{tagline}</p></div>
 </div>
 <div class="k-pc-body">
  <div class="k-pc-badges"><span class="k-badge k-badge-line">{cat}</span>{badge}</div>
  <p class="k-pc-desc" v-pre>{desc}</p>
  {npm_line}
  <ul class="k-tags" v-pre>{tags}</ul>
  <div class="k-pc-links">{links}</div>
 </div>
</article>'''.format(fc=' k-pc-feat' if feat else '', slug=p['slug'], line=CAT_LINE[p['category']], logo=logo,
                     href=e(p.get('site') or 'https://github.com/' + p['repo']), name=e(p['name']), tagline=e(tx['tagline']),
                     cat=e(T[p['category']]), badge=badge, desc=e(tx['description']), npm_line=npm_line, tags=tags, links=''.join(links))


def projects_section(ctx, lang):
    T = ctx['t'][lang]['projects']
    cats = ['all'] + ctx['cats']
    counts = {c: sum(1 for p in ctx['projects'] if c == 'all' or p['category'] == c) for c in cats}
    seg = ''.join('<button type="button" role="radio" class="k-seg-btn" data-cat="{c}" :aria-checked="String(cat === \'{c}\')" '
                  ':tabindex="cat === \'{c}\' ? 0 : -1" aria-checked="{ac}" tabindex="{ti}" @click="pick(\'{c}\')"{st}><span class="k-seg-dot" aria-hidden="true"></span>'
                  '<span>{label}</span><span class="k-seg-n">{n}</span></button>'.format(
                      c=c, ac='true' if c == 'all' else 'false', ti='0' if c == 'all' else '-1', label=e(T[c]), n=counts[c],
                      st='' if c == 'all' else ' style="--c:var(--l%d)"' % CAT_LINE[c]) for c in cats)
    feats = ''.join(project_card(ctx, lang, p) for p in ctx['projects'] if p.get('featured'))
    others = ''.join(project_card(ctx, lang, p) for p in ctx['projects'] if not p.get('featured'))
    lead = fmt(T['lead'], projects=len(ctx['projects']))
    return '''<section id="projects" class="k-sec k-sec-projects" aria-labelledby="projects-title">
 <div class="k-wrap">
  {head}
  <div class="k-projects" v-data="projects()">
   <div class="k-toolbar">
    <div class="k-seg" role="radiogroup" aria-label="{fl}" @keydown="segKey($event)">{seg}</div>
    <div class="k-search">
     {search_i}
     <label class="sr-only" for="k-q">{sl}</label>
     <input id="k-q" class="k-input" type="search" autocomplete="off" spellcheck="false" placeholder="{ph}" v-model="q" @keydown.escape="q = ''" data-slash>
     <kbd class="k-kbd" aria-hidden="true">/</kbd>
     <button class="k-icon-btn k-search-x" type="button" :class="{{'is-on': q}}" @click="clear()" aria-label="{clear}">{x}</button>
    </div>
   </div>
   <p class="k-count" aria-live="polite">{{ countText() }}</p>
   <div class="k-route-feat">{feats}</div>
   <div class="k-grid-projects">{others}</div>
   <div class="k-empty" :class="{{'is-on': none()}}">
    {empty_art}
    <h3>{et}</h3><p>{ex}</p>
    <button class="k-btn k-btn-soft" type="button" @click="reset()">{clear}</button>
   </div>
  </div>
 </div>
</section>'''.format(head=section_head(T['eyebrow'], T['h2'], lead, 'projects', 1),
                     fl=e(T['filter_label']), seg=seg, search_i=icon('search', 'i k-search-i'), sl=e(T['search']), ph=e(T['search_ph']),
                     clear=e(T['clear']), x=icon('x'), feats=feats, others=others, empty_art=art('empty'), et=e(T['empty_title']), ex=e(T['empty_text']))


def org_line(ctx, o):
    k = ctx['line_of'].get(o['slug'])
    return 'var(--l%d)' % (k + 1) if k is not None else 'var(--ring)'


def oss_section(ctx, lang):
    T = ctx['t'][lang]['oss']
    S = ctx['stats']
    lead = fmt(T['lead'], prs=S['prs'], orgs=S['orgs'])
    stats = ''.join([stat(S['prs'], T['stat_prs']), stat(S['orgs'], T['stat_orgs']), stat(S['repos'], T['stat_repos'])])
    top = sorted(ctx['orgs'], key=lambda o: -o['count'])[:10]
    mx = top[0]['count']
    bars = ''.join('<li><a href="#org-{slug}" class="k-bar-row" data-open="{slug}" style="--c:{c}"><img src="{logo}" alt="" width="24" height="24" loading="lazy" decoding="async">'
                   '<span class="k-bar-name">{name}</span><span class="k-bar"><i style="--w:{w:.3f}"></i></span><span class="k-bar-n">{n}</span></a></li>'.format(
                       slug=o['slug'], c=org_line(ctx, o), logo=o.get('logo', ''), name=e(o['name']), w=o['count'] / mx, n=o['count']) for o in top)
    hl = ''.join('<li class="k-hl"><p class="k-hl-repo"><a href="{ru}">{repo}</a></p><p class="k-hl-title" v-pre><a href="{u}">{t}</a></p>'
                 '<p class="k-hl-stars">{star}{stars}<span class="sr-only"> {sl}</span></p></li>'.format(
                     ru=e(h['repo_url']), repo=e(h['repo']), star=icon('star', 'i i-xs'), stars=e(h['stars']), sl=e(T['stars']), u=e(h['url']), t=h['title'])
                 for h in ctx['highlights'])
    cards = []
    for o in ctx['orgs']:
        prs_label = T['prs_one'] if o['count'] == 1 else fmt(T['prs'], n=o['count'])
        repos = ''.join('<li class="k-repo"><p class="k-repo-name"><a href="{u}">{n}</a>{d}</p><ul class="k-prs">{prs}</ul></li>'.format(
            u=e(r['url']), n=e(r['name']), d=('<span>%s</span>' % e(r['desc'])) if r['desc'] else '',
            prs=''.join('<li><a href="{u}"><span>{t}{nt}</span><span class="k-pr-n">#{num}</span></a></li>'.format(
                u=e(p['url']), ic=icon('git-pull-request', 'i i-xs'), t=p['title'], num=p['num'], nt=('<small class="k-pr-note">%s</small>' % p['note']) if p['note'] else '') for p in r['prs'])) for r in o['repos'])
        search = ' '.join([o['name'], o['login']] + [r['name'] for r in o['repos']]).lower()
        cards.append('''<article class="k-org" id="org-{slug}" style="--c:{c}" :class="{{'is-open': isOpen('{slug}'), 'is-hidden': !match('{slug}')}}" data-q="{q}">
 <button class="k-org-head" type="button" aria-controls="org-{slug}-prs" :aria-expanded="String(isOpen('{slug}'))" aria-expanded="false" @click="toggle('{slug}')">
  <img src="{logo}" alt="" width="40" height="40" loading="lazy" decoding="async">
  <span class="k-org-txt"><span class="k-org-name">{name}</span><span class="k-org-meta">{label}</span></span>
  <span class="k-org-count" aria-hidden="true">{n}</span>{chev}
 </button>
 <div class="k-org-body" id="org-{slug}-prs" v-pre><template>{note}<ul class="k-repos">{repos}</ul></template></div>
</article>'''.format(slug=o['slug'], c=org_line(ctx, o), q=e(search), logo=o.get('logo', ''), name=e(o['name']), label=e(prs_label), n=o['count'],
                     chev=icon('chevron-down', 'i i-chev'), note=('<p class="k-org-note">%s</p>' % e(o['note'])) if o['note'] else '', repos=repos))
    P = ctx['profile']
    return '''<section id="open-source" class="k-sec k-sec-oss" aria-labelledby="open-source-title">
 <div class="k-wrap">
  {head}
  <div class="k-board k-board-3 rv">{stats}</div>
  <div class="k-oss-grid">
   <div class="k-panel k-ridership rv"><h3 class="k-h3">{tt}</h3><ol class="k-bars-list">{bars}</ol></div>
   <div class="k-departures rv" style="--d:.1s"><h3 class="k-dep-t"><span class="k-ticker-lamp" aria-hidden="true"></span>{ht}</h3><ol class="k-hls">{hl}</ol></div>
  </div>
  <div class="k-orgs" v-data="orgs()">
   <div class="k-orgs-head">
    <div><h3 class="k-h3">{ot}</h3><p class="k-muted">{ol}</p></div>
    <div class="k-search k-search-sm">{search_i}<label class="sr-only" for="k-oq">{osl}</label><input id="k-oq" class="k-input" type="search" autocomplete="off" spellcheck="false" placeholder="{oph}" v-model="q" @keydown.escape="q = ''"></div>
   </div>
   <div class="k-org-grid">{cards}</div>
   <p class="k-muted k-orgs-empty" :class="{{'is-on': none()}}">{oe}</p>
  </div>
  <p class="k-center"><a class="k-btn k-btn-ghost" href="{merged}">{fi}{all}{ar}</a></p>
 </div>
</section>'''.format(head=section_head(T['eyebrow'], T['h2'], lead, 'open-source', 2),
                     stats=stats, tt=e(T['top']), bars=bars, ht=e(T['highlights']), hl=hl, ot=e(T['orgs']), ol=e(T['orgs_lead']),
                     search_i=icon('search', 'i k-search-i'), osl=e(T['search']), oph=e(T['search_ph']), cards=''.join(cards), oe=e(T['orgs_empty']),
                     merged=P['merged_md'], fi=icon('file-text'), all=e(T['all']), ar=icon('arrow-up-right'))


def stack_section(ctx, lang):
    T = ctx['t'][lang]['stack']
    strips = ''.join('<div class="k-strip rv" style="--c:var(--l{n});--d:{d}s"><h3 class="k-strip-t"><span class="k-rd">{ic}</span>{t}</h3><ol class="k-stops">{items}</ol></div>'.format(
        n=(i % 5) + 1, d=i * 0.06, ic=icon(g['icon']), t=e(T[g['key']]), items=''.join('<li><span>%s</span></li>' % e(x) for x in g['items']))
        for i, g in enumerate(ctx['profile']['stack']))
    return '''<section id="stack" class="k-sec k-sec-stack" aria-labelledby="stack-title">
 <div class="k-wrap">{head}<div class="k-strips">{strips}</div></div>
</section>'''.format(head=section_head(T['eyebrow'], T['h2'], T['lead'], 'stack', 3), strips=strips)


def contact_band(ctx, lang, heading_id='contact-title'):
    P, T = ctx['profile'], ctx['t'][lang]
    C = T['contact']
    return '''<section id="contact" class="k-sec k-sec-contact" aria-labelledby="{hid}">
 <div class="k-wrap">
  <div class="k-ticket rv">
   <div class="k-ticket-main">
    <p class="k-eyebrow">{eyebrow}</p>
    <h2 id="{hid}" class="k-h2">{h2}</h2>
    <p class="k-lead">{text}</p>
    <div class="k-mail" v-data="mail()">
     <a class="k-mail-addr" href="mailto:{mail}">{mail_i}<span>{mail}</span></a>
     <button class="k-btn k-btn-primary" type="button" data-charge @click="copy()">{copy_i}<span v-text="done ? '{copied}' : '{copy}'">{copy}</span></button>
     <span class="sr-only" aria-live="polite" v-text="done ? '{copied}' : ''"></span>
    </div>
    <ul class="k-band-links">
     <li><a class="k-btn k-btn-soft" href="{li}">{li_i}{lil}</a></li>
     <li><a class="k-btn k-btn-soft" href="{gh}">{gh_i}GitHub</a></li>
     <li><a class="k-btn k-btn-soft" href="{wa}">{wa_i}{wal}</a></li>
     <li><a class="k-btn k-btn-soft" href="{resume}" type="application/pdf">{dl_i}{rl}</a></li>
     <li><a class="k-btn k-btn-soft" href="{hire}">{br_i}{hl}</a></li>
    </ul>
    <p class="k-muted k-founder">{founder} <a href="{zupte}">zupte.com</a></p>
   </div>
   <div class="k-ticket-stub" aria-hidden="true">{art}</div>
  </div>
 </div>
</section>'''.format(hid=heading_id, eyebrow=e(C['eyebrow']), h2=e(C['h2']), text=e(C['text']), mail=P['email'], mail_i=icon('mail'),
                     copy_i=icon('copy'), copied=e(C['copied']).replace("'", ''), copy=e(C['copy']).replace("'", ''), li=P['linkedin'],
                     li_i=icon('brand-linkedin'), lil=e(C['linkedin']), gh=P['github'], gh_i=icon('brand-github'), wa=P['whatsapp'],
                     wa_i=icon('message-circle'), wal=e(C['whatsapp']), resume=P['base_path'] + P['resume'][lang], dl_i=icon('download'),
                     rl=e(C['resume']), hire=P['base_path'] + T['hire']['path'], br_i=icon('briefcase'), hl=e(C['hire']),
                     founder=e(C['founder']), zupte=P['zupte'], art=orb('k-orb-sm'))


def json_ld_home(ctx, lang):
    P, T = ctx['profile'], ctx['t'][lang]
    url = P['base_url'] + url_for(lang)
    person = {'@type': 'Person', '@id': P['base_url'] + '#person', 'name': P['name'], 'alternateName': P['handle'], 'url': P['base_url'],
              'image': P['base_url'] + 'assets/avatar.jpg', 'email': 'mailto:' + P['email'], 'jobTitle': 'Senior Full Stack Software Engineer',
              'address': {'@type': 'PostalAddress', 'addressLocality': 'Brusque', 'addressRegion': 'SC', 'addressCountry': 'BR'},
              'sameAs': [P['github'], P['linkedin'], P['npm']],
              'knowsAbout': [x for g in P['stack'] for x in g['items']][:16]}
    items = [{'@type': 'ListItem', 'position': i + 1, 'item': {
        '@type': 'SoftwareSourceCode', 'name': p['name'], 'description': (p['i18n'].get(lang) or p['i18n']['en'])['tagline'],
        'codeRepository': 'https://github.com/' + p['repo'], 'url': p.get('site') or 'https://github.com/' + p['repo'],
        'license': ['https://opensource.org/licenses/MIT', 'https://www.apache.org/licenses/LICENSE-2.0'] if p['slug'] == 'valkyr' else 'https://opensource.org/licenses/MIT', 'author': {'@id': P['base_url'] + '#person'}}} for i, p in enumerate(ctx['projects'])]
    return [{'@context': 'https://schema.org', '@type': 'ProfilePage', 'url': url, 'name': T['meta']['title'], 'inLanguage': T['html_lang'],
             'dateModified': date.today().isoformat(), 'mainEntity': person},
            {'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'kwy404', 'url': P['base_url'], 'inLanguage': [ctx['t'][l]['html_lang'] for l in LANGS]},
            {'@context': 'https://schema.org', '@type': 'ItemList', 'name': T['projects']['h2'], 'itemListElement': items}]


def build_home(ctx, lang):
    T = ctx['t'][lang]
    S = ctx['stats']
    alternates = [(l2, url_for(l2)) for l2 in LANGS]
    body = '\n'.join([hero(ctx, lang), marquee(ctx, lang), projects_section(ctx, lang), oss_section(ctx, lang),
                      stack_section(ctx, lang), contact_band(ctx, lang)])
    desc = fmt(T['meta']['description'], prs=S['prs'], orgs=S['orgs'], projects=S['projects'])
    write(url_for(lang, 'index.html'), page(ctx, lang, T['meta']['title'], desc, url_for(lang), alternates, body, json_ld_home(ctx, lang), 'home'))


# ---------------------------------------------------------------- hire page

SVC_ICONS = ['server', 'layers', 'app-window', 'eye', 'git-merge', 'wrench']


def build_hire(ctx, lang):
    P, T = ctx['profile'], ctx['t'][lang]
    H = T['hire']
    S = ctx['stats']
    big = 'Google, Microsoft, Meta, Apple, Amazon, Netflix, NVIDIA, Mozilla and Cloudflare' if lang == 'en' else None
    lead = fmt(H['lead'], prs=S['prs'], orgs=S['orgs'], big=big or {'pt': 'Google, Microsoft, Meta, Apple, Amazon, Netflix, NVIDIA, Mozilla e Cloudflare',
                                                                     'es': 'Google, Microsoft, Meta, Apple, Amazon, Netflix, NVIDIA, Mozilla y Cloudflare',
                                                                     'ja': 'Google、Microsoft、Meta、Apple、Amazon、Netflix、NVIDIA、Mozilla、Cloudflare'}[lang])
    alternates = [(l2, ctx['t'][l2]['hire']['path']) for l2 in LANGS]
    paths = ''.join('<div class="k-path rv" style="--d:{d}s;--c:var(--l{n})"><span class="k-rd k-rd-lg">{ic}</span><h3 class="k-h3">{t}</h3><p>{dd}</p><ul class="k-checks">{pts}</ul></div>'.format(
        d=i * .08, n=i + 1, ic=icon(['rocket', 'briefcase'][i]), t=e(x['t']), dd=e(x['d']), pts=''.join('<li>%s%s</li>' % (icon('check', 'i i-xs'), e(pt)) for pt in x['pts']))
        for i, x in enumerate(H['paths']))
    svc = ''.join('<div class="k-svc rv" style="--d:{d}s;--c:var(--l{n})"><span class="k-rd k-rd-lg">{ic}</span><h3 class="k-h3">{t}</h3><p>{dd}</p></div>'.format(
        d=i * .05, n=(i % 5) + 1, ic=icon(SVC_ICONS[i % len(SVC_ICONS)]), t=e(x['t']), dd=e(x['d'])) for i, x in enumerate(H['svc']))
    avail = ''.join('<li>%s%s</li>' % (icon(ic, 'i i-xs'), e(a)) for ic, a in zip(['globe', 'map-pin', 'message-circle', 'briefcase'], H['avail']))
    faq = ''.join('''<div class="k-faq-item" :class="{{'is-open': isOpen({i})}}"><h3><button type="button" id="faq-b{i}" aria-controls="faq-p{i}" aria-expanded="false" :aria-expanded="String(isOpen({i}))" @click="toggle({i})"><span>{q}</span>{chev}</button></h3>
<div class="k-faq-a" id="faq-p{i}" role="region" aria-labelledby="faq-b{i}" v-pre><p>{a}</p></div></div>'''.format(i=i, q=e(x['q']), a=e(x['a']), chev=icon('chevron-down', 'i i-chev'))
                  for i, x in enumerate(H['faq']))
    stack = ''.join('<li>%s</li>' % e(x) for g in P['stack'] for x in g['items'][:5])
    founder = H['founder'].replace('<a href="https://zupte.com" rel="noopener">', '<a href="https://zupte.com">')
    body = '''<section class="k-hero k-hero-sub" aria-labelledby="hire-title">
 <div class="k-wrap">
  <nav class="k-crumbs" aria-label="Breadcrumb"><ol><li><a href="{home}">{homel}</a></li><li aria-current="page">{eyebrow}</li></ol></nav>
  <div class="k-sub-grid">
   <div class="rv">
    <p class="k-sign"><span class="k-sign-dot" aria-hidden="true"></span><span>{eyebrow}</span></p>
    <h1 id="hire-title" class="k-h1 k-h1-sub">{h1}</h1>
    <p class="k-hero-lead">{lead}</p>
    <div class="k-cta"><a class="k-btn k-btn-primary k-btn-lg" href="mailto:{mail}">{mail_i}{mail}</a><a class="k-btn k-btn-ghost k-btn-lg" href="{resume}">{dl}{rl}</a></div>
   </div>
   <div class="k-sub-art rv" style="--d:.1s" aria-hidden="true">{art}</div>
  </div>
 </div>
</section>
<section class="k-sec" aria-labelledby="paths-title"><div class="k-wrap"><h2 id="paths-title" class="k-h2">{pt}</h2><div class="k-paths">{paths}</div></div></section>
<section class="k-sec k-sec-alt" aria-labelledby="svc-title"><div class="k-wrap"><h2 id="svc-title" class="k-h2">{st}</h2><div class="k-svc-grid">{svc}</div></div></section>
<section class="k-sec" aria-labelledby="avail-title"><div class="k-wrap"><div class="k-avail-grid">
 <div class="k-panel rv"><h2 id="avail-title" class="k-h3">{at}</h2><ul class="k-checks">{avail}</ul><h3 class="k-h3 k-mt">{stt}</h3><ul class="k-chips">{stack}</ul></div>
 <div class="k-panel k-proof rv" style="--d:.1s"><h2 class="k-h3">{prt}</h2><div class="k-board k-board-2">{s1}{s2}</div><p>{prx}</p><p class="k-muted">{founder}</p><a class="k-btn k-btn-soft" href="{home}#open-source">{oss}{ar}</a></div>
</div></div></section>
<section class="k-sec k-sec-alt" aria-labelledby="faq-title"><div class="k-wrap k-narrow"><h2 id="faq-title" class="k-h2">{ft}</h2><div class="k-faq" v-data="faq()">{faq}</div></div></section>
'''.format(home=P['base_path'] + url_for(lang), homel=e(T['nav']['home']), brief=icon('briefcase'), eyebrow=e(H['eyebrow']), h1=e(H['h1']),
           lead=lead, mail=P['email'], mail_i=icon('mail'), resume=P['base_path'] + P['resume'][lang], dl=icon('download'), rl=e(T['contact']['resume']),
           art=orb('k-orb-sub'), pt=e(H['paths_title']), paths=paths, st=e(H['svc_title']), svc=svc, at=e(H['avail_title']), avail=avail,
           stt=e(H['stack_title']), stack=stack, prt=e(H['proof_title']), s1=stat(S['prs'], T['oss']['stat_prs'], 'git-merge'),
           s2=stat(S['orgs'], T['oss']['stat_orgs'], 'building'), prx=e(fmt(H['proof_text'], prs=S['prs'], orgs=S['orgs'])), founder=founder,
           oss=e(T['nav']['oss']), ar=icon('arrow-right'), ft=e(H['faq_title']), faq=faq)
    body += contact_band(ctx, lang)
    ld = [{'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': T['nav']['home'], 'item': P['base_url'] + url_for(lang)},
        {'@type': 'ListItem', 'position': 2, 'name': H['eyebrow'], 'item': P['base_url'] + H['path']}]},
        {'@context': 'https://schema.org', '@type': 'FAQPage', 'inLanguage': T['html_lang'], 'mainEntity': [
            {'@type': 'Question', 'name': x['q'], 'acceptedAnswer': {'@type': 'Answer', 'text': x['a']}} for x in H['faq']]}]
    write(H['path'] + 'index.html', page(ctx, lang, H['title'], H['desc'], H['path'], alternates, body, ld, 'hire'))


# ---------------------------------------------------------------- 404, redirects, sitemap, manifest, og images

def build_404(ctx):
    T = ctx['t']['en']
    N = T['notfound']
    P = ctx['profile']
    others = ''.join('<li><a href="%s" lang="%s">%s</a></li>' % (P['base_path'] + url_for(l), ctx['t'][l]['html_lang'], e(ctx['t'][l]['notfound']['home'])) for l in LANGS[1:])
    body = '''<section class="k-hero k-hero-sub k-lost" aria-labelledby="lost-title">
 <div class="k-wrap k-lost-in"><div class="k-lost-art" aria-hidden="true">{art}</div>
 <p class="k-sign"><span class="k-sign-dot" aria-hidden="true"></span><span>404</span></p><h1 id="lost-title" class="k-h1 k-h1-sub">{h1}</h1><p class="k-hero-lead">{text}</p>
 <p class="k-cta k-center"><a class="k-btn k-btn-primary k-btn-lg" href="{home}">{arrow}{homel}</a></p><ul class="k-lost-langs">{others}</ul></div></section>'''.format(
        art=orb('k-orb-sub'), icon=icon('compass'), h1=e(N['h1']), text=e(N['text']), home=P['base_path'], arrow=icon('arrow-right'), homel=e(N['home']), others=others)
    html_ = page(ctx, 'en', N['title'], N['description'], '404.html', [(l, url_for(l)) for l in LANGS], body, [], 'lost')
    html_ = html_.replace('<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex">')
    write('404.html', html_)


def build_what(ctx):
    """The personal /what/ page. Its text and pictures come from WHAT.md; it stays out of search results."""
    P = ctx['profile']
    icons = {'door': 'eye', 'window': 'app-window', 'stars': 'heart', 'tree': 'git-merge', 'blame': 'code', 'light': 'users'}
    # the age is computed: each build refreshes WHAT.md, and the page itself recomputes it for the reader
    src = os.path.join(ROOT, 'WHAT.md')
    today = date.today()
    age = today.year - 1999 - (today.month < 7)
    text = re.sub(r'Brasileiro, \d+ anos', 'Brasileiro, %d anos' % age, read(src))
    with open(src, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    scenes, end = [], ''
    for block in text.split('\n\n')[1:]:
        block = block.strip()
        m = re.match(r'<img src="assets/what/([a-z]+)\.svg" alt="([^"]*)"', block)
        if m:
            scenes.append([m.group(1), m.group(2), []])
        elif block.startswith('**'):
            end = block.strip('*')
        elif block:
            scenes[-1][2].append(md_inline(block))
    out = []
    for name, alt, paras in scenes:
        write('assets/what/%s.svg' % name, read(os.path.join(ROOT, 'assets', 'what', name + '.svg')))
        out.append('<section class="k-what-s rv"><img src="%sassets/what/%s.svg" alt="%s" width="1200" height="420"%s><div class="k-what-t"><span class="k-what-i">%s</span><div>%s</div></div></section>' % (
            P['base_path'], name, e(alt), '' if name == 'door' else ' loading="lazy"', icon(icons.get(name, 'heart')), ''.join('<p>%s</p>' % x for x in paras)))
    body = '<article class="k-wrap k-what"><h1 class="k-h1 k-h1-sub">/what</h1>%s<p class="k-what-end">%s</p></article>' % (''.join(out), e(end))
    doc = page(ctx, 'pt', '/what | kwy404', 'Uma página pessoal de kwy404, para quem foi fuçar.', 'what/', [(l, url_for(l)) for l in LANGS], body, [], 'what')
    doc = re.sub(r'<link rel="alternate" hreflang[^>]*>\n', '', doc)
    doc = doc.replace('content="index,follow,max-image-preview:large"', 'content="noindex,follow"')
    doc = doc.replace('Brasileiro, %d anos' % age, 'Brasileiro, <span id="age">%d</span> anos' % age)
    doc = doc.replace('</body>', '<script>(function(){var d=new Date();document.getElementById("age").textContent=d.getFullYear()-1999-(d.getMonth()<6?1:0)})()</script>\n</body>')
    write('what/index.html', doc)


def build_redirects(ctx):
    """Old addresses (per organization pages of the previous site) keep working: they forward to the new section."""
    P = ctx['profile']
    n = 0
    for lang in LANGS:
        target_base = P['base_url'] + url_for(lang)
        entries = [(P['legacy_contrib'][lang], target_base + '#open-source')]
        entries += [(P['legacy_contrib'][lang] + o['slug'] + '/', target_base + '#org-' + o['slug']) for o in ctx['orgs']]
        for rel, target in entries:
            write(rel + 'index.html', '''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><title>kwy404</title><meta name="robots" content="noindex,follow">
<link rel="canonical" href="{t}"><meta http-equiv="refresh" content="0; url={t}"></head>
<body><p><a href="{t}">{msg}</a></p></body></html>
'''.format(lang=ctx['t'][lang]['html_lang'], t=e(target), msg=e(ctx['t'][lang]['redirect'])))
            n += 1
    return n


def build_meta_files(ctx):
    P = ctx['profile']
    today = date.today().isoformat()
    groups = [[(l, url_for(l)) for l in LANGS], [(l, ctx['t'][l]['hire']['path']) for l in LANGS]]
    urls = []
    for g in groups:
        alts = ''.join('<xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % (ctx['t'][l]['hreflang'], P['base_url'] + r) for l, r in g)
        alts += '<xhtml:link rel="alternate" hreflang="x-default" href="%s"/>' % (P['base_url'] + g[0][1])
        for l, r in g:
            urls.append('<url><loc>%s</loc><lastmod>%s</lastmod>%s</url>' % (P['base_url'] + r, today, alts))
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n%s\n</urlset>\n' % '\n'.join(urls))
    write('robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n' % P['base_url'])
    write('.nojekyll', '')
    S = ctx['stats']
    write('site.webmanifest', json.dumps({
        'name': 'Alexandre Kohler (kwy404)', 'short_name': 'kwy404',
        'description': fmt(ctx['t']['en']['meta']['description'], prs=S['prs'], orgs=S['orgs'], projects=S['projects']),
        'start_url': P['base_path'], 'scope': P['base_path'], 'display': 'standalone', 'background_color': '#000000', 'theme_color': '#000000',
        'icons': [{'src': P['base_path'] + 'assets/icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
                  {'src': P['base_path'] + 'assets/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
                  {'src': P['base_path'] + 'assets/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]}, indent=2) + '\n')
    os.makedirs(os.path.join(DOCS, 'assets', 'fonts'), exist_ok=True)
    for f in FONT_FILES:
        shutil.copyfile(os.path.join(HERE, 'fonts', f), os.path.join(DOCS, 'assets', 'fonts', f))
    for f in os.listdir(os.path.join(HERE, 'static')):
        shutil.copyfile(os.path.join(HERE, 'static', f), os.path.join(DOCS, 'assets', f))


def find_chrome():
    cands = [os.environ.get('CHROME', ''), r'C:\Program Files\Google\Chrome\Application\chrome.exe',
             r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', '/usr/bin/google-chrome', '/usr/bin/chromium',
             '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    for c in cands:
        if c and os.path.exists(c):
            return c
    for name in ('google-chrome', 'chromium', 'chrome', 'msedge'):
        p = shutil.which(name)
        if p:
            return p
    return None


def build_og(ctx):
    """1200x630 PNG per language, drawn from site/art/og.html with a headless browser. Keeps the old image if none is found."""
    chrome = find_chrome()
    tpl = read(os.path.join(HERE, 'art', 'og.html'))
    S = ctx['stats']
    made = 0
    for lang in LANGS:
        T = ctx['t'][lang]
        out = os.path.join(DOCS, 'assets', 'og-%s.png' % lang)
        cached = os.path.join(CACHE, 'og-%s.png' % lang)
        page_ = fmt(tpl, h1a=e(T['hero']['h1a']), h1b=e(T['hero']['h1b']), prs=S['prs'], orgs=S['orgs'], projects=S['projects'], npm=S['npm'],
                    l_prs=e(T['hero']['stat_prs']), l_orgs=e(T['hero']['stat_orgs']), l_projects=e(T['hero']['stat_projects']),
                    l_npm=e(T['hero']['stat_npm']), lang=T['html_lang'], mark=ctx['mark'], base='file://' + HERE.replace('\\', '/') + '/fonts/')
        key = hashlib.sha1(page_.encode()).hexdigest()[:12]
        stamp = cached + '.' + key
        if not os.path.exists(stamp) and chrome:
            with tempfile.TemporaryDirectory() as tmp:
                src = os.path.join(tmp, 'og.html')
                with open(src, 'w', encoding='utf-8') as f:
                    f.write(page_)
                try:
                    subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
                                    '--window-size=1200,630', '--virtual-time-budget=4000', '--screenshot=' + cached,
                                    '--user-data-dir=' + os.path.join(tmp, 'p'), 'file:///' + src.replace('\\', '/')],
                                   check=True, capture_output=True, timeout=90)
                    for old in [x for x in os.listdir(CACHE) if x.startswith('og-%s.png.' % lang)]:
                        os.remove(os.path.join(CACHE, old))
                    open(stamp, 'w').close()
                except Exception as ex:
                    WARN.append('og image for %s not rendered (%s)' % (lang, ex))
        if os.path.exists(cached):
            shutil.copyfile(cached, out)
            made += 1
        elif os.path.exists(os.path.join(HERE, 'static', 'og.png')):
            shutil.copyfile(os.path.join(HERE, 'static', 'og.png'), out)
    if not chrome:
        WARN.append('no Chrome or Edge found, og images reused from cache')
    return made


# ---------------------------------------------------------------- validation

DASHES = re.compile('[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u2E3A\u2E3B\uFE58\uFE63\uFF0D]')
EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]')
# words the site must never contain, stored in rot13 so this file stays clean as well
BANNED = re.compile(r'\b(' + codecs.decode(r'NV|N\.V\.|Pynhqr|Naguebcvp|nffvfgnagf?|PungTCG', 'rot13') + r')\b')


def visible_text(doc):
    doc = re.sub(r'<script\b[^>]*>.*?</script>', ' ', doc, flags=re.S)
    doc = re.sub(r'<style\b[^>]*>.*?</style>', ' ', doc, flags=re.S)
    doc = re.sub(r'<svg\b.*?</svg>', ' ', doc, flags=re.S)
    return html.unescape(re.sub(r'<[^>]+>', ' ', doc))


def validate(ctx):
    errors = []
    pages = []
    for dp, _, files in os.walk(DOCS):
        if os.path.relpath(dp, DOCS).split(os.sep)[0] in KEEP:
            continue
        for f in files:
            if f.endswith('.html'):
                pages.append(os.path.join(dp, f))
    full = 0
    for path in pages:
        rel = os.path.relpath(path, DOCS).replace('\\', '/')
        doc = read(path)
        if 'http-equiv="refresh"' in doc:
            continue
        full += 1
        if len(re.findall(r'<h1\b', doc)) != 1:
            errors.append('%s: needs exactly one h1' % rel)
        t = re.search(r'<title>(.*?)</title>', doc, re.S)
        title = html.unescape(t.group(1)) if t else ''
        if not title or len(title) > 60:
            errors.append('%s: title missing or over 60 chars (%d)' % (rel, len(title)))
        d = re.search(r'<meta name="description" content="([^"]*)"', doc)
        desc = html.unescape(d.group(1)) if d else ''
        if not desc or len(desc) > 160:
            errors.append('%s: description missing or over 160 chars (%d)' % (rel, len(desc)))
        text = visible_text(doc) + ' ' + title + ' ' + desc
        for rx, what in ((DASHES, 'dash'), (EMOJI, 'emoji')):
            m = rx.search(text)
            if m:
                errors.append('%s: %s found near "%s"' % (rel, what, text[max(0, m.start() - 30):m.end() + 30].strip()))
        if re.search(r'\s-{1,2}\s', text):
            m = re.search(r'\s-{1,2}\s', text)
            errors.append('%s: spaced hyphen used as a dash near "%s"' % (rel, text[max(0, m.start() - 30):m.end() + 30].strip()))
        m = BANNED.search(text)
        if m:
            errors.append('%s: banned word "%s"' % (rel, m.group(0)))
        for m in re.finditer(r'<(?:script|img|source|iframe)\b[^>]*\ssrc="(https?:)?//([^/"]+)', doc):
            if m.group(2) not in ALLOWED_HOSTS:
                errors.append('%s: resource from %s' % (rel, m.group(2)))
        for m in re.finditer(r'<link\b[^>]*rel="(?:stylesheet|preload|modulepreload|preconnect)"[^>]*href="(?:https?:)?//([^/"]+)', doc):
            if m.group(1) not in ALLOWED_HOSTS:
                errors.append('%s: stylesheet or preconnect to %s' % (rel, m.group(1)))
        for m in re.finditer(r'url\((?:["\']?)(https?:)?//([^/"\')]+)', doc):
            if m.group(2) not in ALLOWED_HOSTS and m.group(2) != 'www.w3.org':
                errors.append('%s: css url from %s' % (rel, m.group(2)))
        ids = re.findall(r'\sid="([^"]+)"', doc)
        dup = {i for i in ids if ids.count(i) > 1}
        if dup:
            errors.append('%s: duplicate ids %s' % (rel, ', '.join(sorted(dup))[:120]))
        for m in re.finditer(r'<img\b(?![^>]*\balt=)[^>]*>', doc):
            errors.append('%s: img without alt %s' % (rel, m.group(0)[:80]))
        if 'hreflang' not in doc and rel != '404.html':
            errors.append('%s: missing hreflang' % rel)
    for f in ('sitemap.xml', 'robots.txt', 'site.webmanifest', 'assets/og-en.png'):
        if not os.path.exists(os.path.join(DOCS, f)):
            errors.append('missing ' + f)
    return errors, full, len(pages) - full


# ---------------------------------------------------------------- main

def clean_docs():
    if not os.path.isdir(DOCS):
        os.makedirs(DOCS)
    for name in os.listdir(DOCS):
        if name in KEEP:
            continue
        p = os.path.join(DOCS, name)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


def hashed(src, ext):
    data = read(src)
    h = hashlib.sha1(data.encode()).hexdigest()[:10]
    return data, h


def main():
    global ICONS
    profile = load(os.path.join(HERE, 'data', 'profile.json'))
    pdata = load(os.path.join(HERE, 'data', 'projects.json'))
    t = {l: load(os.path.join(HERE, 'i18n', l + '.json')) for l in LANGS}
    head_prs, head_orgs, orgs = parse_merged()
    total, n_orgs, readme_counts, highlights, readme_projects = parse_readme()

    # numbers must agree everywhere, or the build stops
    problems = []
    sum_prs = sum(o['count'] for o in orgs)
    listed = sum(len(r['prs']) for o in orgs for r in o['repos'])
    if not (total == head_prs == sum_prs == listed):
        problems.append('pull request totals differ: README %d, MERGED.md heading %d, sum of org counts %d, rows %d' % (total, head_prs, sum_prs, listed))
    if not (n_orgs == head_orgs == len(orgs)):
        problems.append('organization totals differ: README %d, MERGED.md heading %d, sections %d' % (n_orgs, head_orgs, len(orgs)))
    for o in orgs:
        rows = sum(len(r['prs']) for r in o['repos'])
        if rows != o['count']:
            problems.append('%s: heading says %d, table has %d' % (o['name'], o['count'], rows))
        if readme_counts.get(o['name']) != o['count']:
            WARN.append('%s: README says %s, MERGED.md says %d' % (o['name'], readme_counts.get(o['name']), o['count']))
    known = {p['repo'].split('/')[1].lower() for p in pdata['projects']}
    for r in readme_projects:
        if r.lower() not in known:
            problems.append('README project %s has no entry in site/data/projects.json' % r)
    for p in pdata['projects']:
        for l in LANGS:
            if l not in p['i18n']:
                WARN.append('%s has no %s text, English is used' % (p['name'], l))
        if p['category'] not in pdata['categories']:
            problems.append('%s: unknown category %s' % (p['name'], p['category']))
    if problems:
        print('Data check failed:')
        for x in problems:
            print('  ' + x)
        sys.exit(1)

    clean_docs()
    os.makedirs(os.path.join(DOCS, 'assets'), exist_ok=True)
    ICONS = load_icons(profile)

    order = {s: i for i, s in enumerate(profile['featured_order'])}
    last = profile.get('last_order', [])
    projects = sorted(pdata['projects'], key=lambda p: (2 if p['slug'] in last else 0 if p.get('featured') else 1, order.get(p['slug'], 99)))
    for p in projects:
        p['logo_local'] = asset_logo(p['logo'], 'p-' + p['slug']) if p.get('logo') else None
        if p['logo_local']:
            p['logo_local'] = profile['base_path'] + p['logo_local']
    for o in orgs:
        lg = asset_logo(o['avatar'], 'o-' + re.sub(r'[^a-z0-9]+', '-', o['login'].lower()))
        if lg:
            o['logo'] = profile['base_path'] + lg

    css = read(os.path.join(HERE, 'assets', 'site.css'))
    css = css.replace('{base}', profile['base_path'])
    css = re.sub(r'/\*(?!!).*?\*/', '', css, flags=re.S)
    css = re.sub(r'\s*\n\s*', '\n', css).strip()
    js, jh = hashed(os.path.join(HERE, 'assets', 'app.js'), 'js')
    app_rel = 'assets/app.%s.js' % jh
    write(app_rel, js)

    stats = {'prs': total, 'orgs': n_orgs, 'projects': len(projects), 'npm': sum(1 for p in projects if p.get('npm')),
             'repos': len({r['name'] for o in orgs for r in o['repos']})}
    boot = read(os.path.join(HERE, 'assets', 'boot.js')).strip()
    js_i18n = {l: {'count': t[l]['projects']['count'], 'count_one': t[l]['projects']['count_one'], 'dark': t[l]['nav']['theme_dark'],
                   'light': t[l]['nav']['theme_light'], 'langs': LANGS,
                   'index': {p['slug']: {'c': p['category'], 's': ' '.join([p['name'], (p['i18n'].get(l) or p['i18n']['en'])['tagline'],
                                                                           (p['i18n'].get(l) or p['i18n']['en'])['description'], p['category'],
                                                                           t[l]['projects'][p['category']], p.get('npm') or ''] + p.get('tags', [])).lower()}
                             for p in projects}} for l in LANGS}
    ctx = {'profile': profile, 't': t, 'projects': projects, 'cats': pdata['categories'], 'featured': [p for p in projects if p.get('featured')],
           'orgs': orgs, 'highlights': highlights, 'stats': stats, 'css': css, 'app_js': app_rel, 'boot_js': boot, 'js_i18n': js_i18n,
           'line_of': {o['slug']: k for k, o in enumerate(top_orgs(orgs))},
           'mark': art('mark'), 'og_alt': {l: fmt(t[l]['meta']['og_alt'], prs=total, orgs=n_orgs, projects=len(projects)) for l in LANGS}}
    for lang in LANGS:
        build_home(ctx, lang)
        build_hire(ctx, lang)
    build_404(ctx)
    build_what(ctx)
    n_redirects = build_redirects(ctx)
    build_meta_files(ctx)
    n_og = build_og(ctx)

    errors, n_pages, _ = validate(ctx)
    size = sum(os.path.getsize(os.path.join(DOCS, url_for(l, 'index.html'))) for l in LANGS) // 4
    print('kwy404 portfolio built into docs/')
    print('  merged pull requests %d in %d organizations (%d repositories), README and MERGED.md agree' % (total, n_orgs, stats['repos']))
    print('  own projects %d (%d featured, %d on npm), highlights %d' % (len(projects), len(ctx['featured']), stats['npm'], len(highlights)))
    print('  pages %d in %s, redirects for old addresses %d, og images %d, home page about %d kB' % (n_pages, ', '.join(LANGS), n_redirects, n_og, size // 1024))
    for w in WARN:
        print('  warning: ' + w)
    if errors:
        print('Validation failed:')
        for x in errors[:60]:
            print('  ' + x)
        sys.exit(1)
    print('  validation passed: one h1 per page, titles and descriptions, no dashes or emoji, allowed hosts only')


if __name__ == '__main__':
    main()
