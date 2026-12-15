# Portfolio site

Source of https://kwy404.github.io/kwy404/ (GitHub Pages, branch main, folder docs).
Built with Monsoon, Voodoo.js and glyphfox, loaded from jsDelivr at pinned versions.

## Build

```
python site/build.py            # build docs/, validate, print a summary
python site/build.py --offline  # same, using only site/.cache (no network)
```

Needs Python 3.10 or newer and nothing else. Google Chrome is used, when installed,
to render the social images (docs/assets/og-<lang>.png); they are only redrawn when
their text changes. Logos and the glyphfox icon set are downloaded once into
site/.cache (ignored by git).

The build fails when the numbers disagree: the README total, the MERGED.md heading,
the per organization counts and the pull request rows must all match. A per
organization difference between README.md and MERGED.md is printed as a warning.
After writing docs/ it validates every page: one h1, title of 60 characters or
less, description of 160 or less, no dashes or emoji, hreflang links, alt text,
unique ids and only allowed hosts (cdn.jsdelivr.net and Google Fonts).

## Where the content comes from

| File | What it holds |
|---|---|
| README.md | merged pull request totals, counts per organization, highlights, projects table |
| MERGED.md | every merged pull request, grouped by organization (notes under a row become notes on the site) |
| site/data/projects.json | own projects, with text in en, pt, es and ja |
| site/data/profile.json | links, stack, featured order, library versions |
| site/i18n/<lang>.json | interface text per language |
| site/art/*.svg | illustrations (colors come from CSS variables) |
| site/assets/ | site.css, app.js (Voodoo islands and the orb light) and boot.js (dark only, language before paint) |
| site/static/ | icons and avatar copied as they are |

Nothing under docs/ is edited by hand; it is rebuilt every time (docs/resume and the
IndexNow key file are kept).

## Add a project

1. Add the project row to the projects table in README.md (that file is the source
   of truth, the build fails if a README project has no entry in projects.json).
2. Add one object to `projects` in site/data/projects.json:

```json
{
  "slug": "lockbadger",
  "name": "lockbadger",
  "category": "libraries",
  "featured": false,
  "logo": "https://cdn.jsdelivr.net/gh/kwy404/lockbadger@<commit>/assets/logo.svg",
  "repo": "kwy404/lockbadger",
  "site": "https://kwy404.github.io/lockbadger/",
  "app": "",
  "npm": "lockbadger",
  "tags": ["Node", "File locks", "Zero deps"],
  "i18n": {
    "en": { "tagline": "File locks that survive crashes", "description": "One or two sentences." },
    "pt": { "tagline": "...", "description": "..." },
    "es": { "tagline": "...", "description": "..." },
    "ja": { "tagline": "...", "description": "..." }
  }
}
```

   - `category` is one of frameworks, libraries, tools or apps.
   - `featured: true` puts it in the large cards at the top; the order comes from
     `featured_order` in site/data/profile.json (Valkyr is already listed there and
     shows up as soon as it has an entry).
   - `app` is a link to a live app (shows an Open button), `npm` the package name.
     Leave either empty or out when there is none.
   - No dashes or emoji in any language; the build checks it.
3. Run `python site/build.py`, check the summary, commit site/ and docs/ together.

## Add a merged pull request

Only README.md and MERGED.md change. Run the build; the totals, the bars, the
organization list and the structured data follow from them.
