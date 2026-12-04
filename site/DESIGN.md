# Design note: the upstream network

The portfolio is drawn as a transit network map. Every merged pull request is a stop, and the
organizations with the most merges are lines that spiral into one interchange holding the total.

## Type
- Overpass (400 to 900, italics for the river label): signage, headings, body
- Overpass Mono (400 to 700): station names, counters, labels, code

## Palette
- Light, the printed map: paper #f4f1e8, paper 2 #ebe6d8, card #fffdf7, signage ink #16181d
- Dark, the night service: #0f1318, #141a21, card #171d25, ink #eef0f3
- Lines: red #d93a2b, blue #2457d6, green #0a8a6a, amber #e09a00, purple #7d45e8, pink #d6457f,
  teal #0b8fb0, brown #8a5a2b (brighter in dark mode); circle line #959ba4; river #cfe3ee
- Board numbers in LED amber #ffcf3f on signage ink

## Grid
1240 px wrap. The hero splits copy and map; the board of numbers spans the full width. Featured
projects are stations on one vertical route (logo, name, details); the other projects are enamel
station signs in three columns. Section headers carry a numbered line roundel.

## Hero concept
`network_map()` in build.py computes the map from MERGED.md: the top eight organizations are lines,
two of their repositories are stops with metro style labels, the other organizations sit on the
circle line, and the river below is labeled upstream. The legend under it lists the lines.

## Motion
Lines draw in when the map scrolls into view, small trains run toward the interchange, the ticker
of organizations scrolls like a station display, bars on the ridership chart grow to their stations.
Everything stops with reduced motion.

## Signature interactions
1. Hovering or focusing a legend entry or a line lights that route and dims the rest of the map.
2. The category filter uses line roundels; picking one is like choosing a line.
3. Opening an organization unfolds its strip map: repositories as stations on its line color, each
   merged pull request listed under its station.

## Rules
Only Overpass fonts, no gradient mesh, no glass, no tilted code windows. Shadows are hard offsets in a
line color, corners are small, controls are custom. Forced dark browsers are kept out with
`color-scheme: only light` and `only dark`.
