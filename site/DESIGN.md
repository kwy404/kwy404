# Design: black, white and one living light

The site, the README banner and the og images share one direction: the calm of a black canvas with a single soft light, like the orb a phone shows while it listens. Most of the page is black and white. Color only lives inside the light.

## Base

- Canvas `#000`. Panels `#09090a`. Hairline borders in white at 8, 14 and 22 percent.
- Type: Geist (self hosted, `site/fonts/geist-latin.woff2`, variable weight) for everything, a mono (`mono-latin.woff2`) for numbers, counters and labels. Japanese falls back to Hiragino Sans or Noto Sans JP.
- Text `#f5f5f7`, secondary `#a8a8b0`, tertiary `#83838c`. All pass WCAG AA on black.
- Huge confident headlines (up to 6.4rem, tracking around minus 0.045em), lots of negative space, a 1200 px grid with two faint vertical hairlines in the hero.
- Radii: 999 px for buttons, pills and segmented controls; 18 px for cards; 28 px for the contact panel.
- Dark only. No light theme, no theme switch.

## The light

- `.k-orb`: four blurred radial shapes (ice blue `#bcd6ff`, violet `#b3a8ff`, teal `#9fe2d6`, white) that drift and morph on 12 to 27 second loops, a slow conic ring and a white core. Low saturation, never rainbow, never neon.
- `.k-edge`: the same light as a thin glow that breathes around the edge of the screen.
- One energy value (`--e`, 0 to 1) set by `app.js` brightens and scales every orb and the edge glow. It rises when the pointer comes near the hero orb, when a section heading enters (with a ripple ring), and it pulses like listening while a search field or the email field has focus.
- Cost: only transform and opacity animate. Orbs pause when off screen or when the tab is hidden; weak devices drop one shape, use a smaller blur and run the energy loop at 30 fps. With `prefers-reduced-motion` everything stands still on a single frame.

## Motion

- Spring easing `cubic-bezier(.16,1,.3,1)`, slow durations (0.6 to 1.6 s).
- The hero headline fades up word by word with a short blur. Numbers count up once. Cards lift 2 px and a faint light follows the pointer. Nothing bounces.

## Components

- Hero: orb, pill, headline, lead, two buttons, four big numbers on a hairline board.
- Organizations: a calm two column list with logos in grayscale (color on hover), counts in mono, open to show each pull request.
- Filters are custom segmented controls (radio group with arrow key support), never a native select.
- Project cards: hairline border, logo in grayscale until hover, mono install line.
- Contact: one large panel with the small orb; email, WhatsApp, LinkedIn, resume and the Zupte line.

## Rules

No glassmorphism overload, no tilted code windows, no clip art, no emoji, no dashes used as punctuation. `build.py` blocks dashes, emoji, unknown hosts and a short list of banned words.
