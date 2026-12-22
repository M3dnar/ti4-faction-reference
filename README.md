# TI4 Faction Reference

An interactive Twilight Imperium 4th Edition faction reference: pick factions, view side-by-side
sheets (home system, abilities, technologies, units, leaders, promissory notes, breakthroughs),
randomize factions, and export the selection as a Word file.

## What's here

```
public/
  faction-data.json   # Data for all 65 factions: the one file to edit
  index.html          # Reference page (Vue 3 from a CDN, no build step); loads faction-data.json
  TI4_Reactive.html   # Interactive viewer (Alpine.js); also loads faction-data.json
  ti4-faction-reference.pdf  # Printable reference, built from faction-data.json (served at /pdf)
  rules/index.html    # Living Rules Reference page
  art/                # Faction symbols and art crops
  _redirects          # Short links: /te /pok /ds /learn /pdf
  _headers            # Inline PDF headers for those links
tools/
  make_pdf.py         # Rebuilds public/ti4-faction-reference.pdf from faction-data.json
  fonts/              # DejaVu Sans, used by make_pdf.py
  sheets/             # Optional faction sheet images (<id>_front.jpg, <id>_back.jpg) for the PDF
```

## Updating the data

1. Edit `public/faction-data.json`.
2. Rebuild the PDF: `python3 tools/make_pdf.py` (first time only: `python3 -m pip install reportlab pillow`).
3. Deploy (below). Both pages and the PDF pick up the change.

Both pages fetch `/faction-data.json`, so they need to be opened from the website or a local server,
not straight from a file on disk.

## Other files

`server.js`, `functions/`, `generate-filtered.js` and `fix_bookmarks_api.py` are left over from an earlier
local version and aren't used by the pages in `public/`.

## Data sources

Card text, stats, home planets, starting units and starting technologies follow the current
printed cards (base game, Prophecy of Kings, Codex revisions, Thunder's Edge) and the current
Discordant Stars release, as tracked in the AsyncTI4 bot's card data
(github.com/AsyncTI4/TI4_map_generator_bot), checked December 22, 2026.

## Run locally

Any static file server works, for example: `npx serve public`

## Deploy

The site (freier.fun) is built by Cloudflare from the `main` branch of this repository, so merging to `main` publishes it.
