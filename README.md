# Valtteri Pertilä CV

A bilingual static CV site generated from structured English and Finnish content.

[Live site](https://cv.valtteri-pertila.workers.dev) · [![CI](https://github.com/valtteripertila/Web-CV/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/valtteripertila/Web-CV/actions/workflows/ci.yml)

## Features

- English and Finnish pages with page-by-page language switching.
- A sticky top bar holds the language and theme controls plus a grouped links menu; the native menu also opens without JavaScript.
- Dark default theme with a light-theme toggle.
- Static HTML generated with Python's standard library.
- Local checks for content, links, HTML, language parity, privacy patterns, theme contrast and build freshness.
- Generated pages use same-origin CSS, JavaScript and images; the local check confirms no external resource loads in HTML or CSS.
- Optional changelog, current-focus page, project write-ups and social preview image.

## How it works

```mermaid
flowchart LR
  A[content JSON] --> B[build.py]
  B --> C[site/ static files]
  C --> D[GitHub main]
  D --> E[Cloudflare Workers]
```

The JSON files are the editable source. Run the generator and commit both the content and generated `site/` files; Cloudflare serves the static output from the repository.

## Project structure

```text
content/                  CV and optional page content
  en.json, fi.json        Translated CV fields and interface text
  shared.json             Name, contact details, site URL and optional repo URL
  timeline.json           Bilingual hackathon, project and role entries
  site_info.json          Site overview and optional AI note
  changelog.json          Bilingual project history
  now.json                Optional current-focus entries
  quality.json            Optional recorded Lighthouse results
build.py                  Content validation and static-site entry point
add.py                    Interactive content-entry helper
tools/check.py            Offline check registry and runner
tools/quality.py          Shared contrast measurement
tools/sitebuilder.py      Page renderers used by build.py
tools/make_og.py           Optional browser-based social image tool
tests/                    Standard-library unit tests
.github/workflows/ci.yml  CI and Lighthouse jobs
site/                     Generated pages and static assets
```

## Quick start

From the repository root:

```sh
python3 build.py
python3 tools/check.py
python3 -m http.server 8000 --directory site
```

On Windows, use `py -3 build.py`, `py -3 tools/check.py`, and `py -3 -m http.server 8000 --directory site`. Open `http://localhost:8000/` to preview the generated site. `python3 build.py --preview-sample` creates isolated, ignored sample pages in `preview/`.

## Editing content

| File | Edit |
| --- | --- |
| `content/shared.json` | Name, initials, email, profile URLs, site domain and optional repository URL |
| `content/en.json`, `content/fi.json` | Translated CV fields, interface text and page slugs |
| `content/timeline.json` | Hackathons, personal projects and roles; newest entries appear first automatically |
| `content/site_info.json` | Site overview and optional AI note |
| `content/changelog.json` | Dated bilingual history entries, newest first |
| `content/now.json` | Current focus; the page is absent while the item list is empty |
| `content/quality.json` | Optional manually measured Lighthouse result |

Use `py -3 add.py hackathon|project|role|media` (or `python3 add.py ...`) to add a timeline entry or media. Add `--relevance tech|other` to hackathon, project or role commands to set optional timeline relevance; when absent, an entry defaults to `tech`. Role entries may include an optional bilingual `note` string, rendered below the role title; `add.py role` prompts for it. Media is copied into `site/img/` without overwriting existing files. Use `add.py now` or `add.py changelog` for those entry types. Timeline dates use `YYYY-MM` or `YYYY-MM-DD`; blank end dates mark a current role. Image alt text is required in both languages; captions are optional. Keep images under 1600px and preferably below 300KB. Supported formats are PNG, JPEG, WebP, GIF, SVG and AVIF. Put media paths in timeline JSON relative to `site/img/`; remove the JSON entry and unused image file to remove an image. A media item may include local `responsive` variants with `file` and pixel `width` values; the builder emits `srcset` for those thumbnails and keeps `file` as the full-size lightbox image. Pre-generate these variants so the build stays deterministic, offline and standard-library-only. The Now page is generated only after you enter at least one bilingual item. Timeline filters use native radio controls and CSS, so they work without JavaScript.

Every timeline entry may include `relevance: "tech"` or `relevance: "other"`; absent relevance defaults to `tech`. Ordering places tech entries first, newest first within each group. Role `note` is optional and uses `{ "en": "...", "fi": "..." }`.

For the home-page results line, keep placement words such as `3rd`, `1st` or `Winner` in the localized `result` text. Add an optional localized `short_label` to `result` for a single award, or to the matching `project.proofs` row when one hackathon has multiple award lines. The generator pairs each placement with that concise label; it derives a fallback label from the result line and event name when none is supplied.

Timeline links may use a localized object with `url` and bilingual `label` values instead of a URL string. A link group may include bilingual `commits_label` and `commits_note` fields to label an author-name commit search and explain it beside its link.

The following JSON snippets are README-only illustrations with invented example values. Replace every example value with verified information before adding an entry to the real content files.

**Role example**

```json
{
  "type": "role",
  "employer": "SAMPLE employer",
  "start": "2025-01",
  "end": "",
  "role": {"en": "SAMPLE role", "fi": "SAMPLE tehtävä"},
  "points": {
    "en": ["SAMPLE responsibility"],
    "fi": ["SAMPLE vastuu"]
  }
}
```

**Hackathon example**

```json
{
  "type": "hackathon",
  "date_start": "2025-03-14",
  "date_end": "2025-03-16",
  "event": "SAMPLE event",
  "what": {"en": "SAMPLE event details", "fi": "SAMPLE tapahtuman tiedot"},
  "where": {"en": "SAMPLE venue", "fi": "SAMPLE tapahtumapaikka"},
  "theme": {"en": "SAMPLE theme", "fi": "SAMPLE teema"},
  "team": {"name": "SAMPLE team", "size": 0},
  "role": {"en": "SAMPLE role", "fi": "SAMPLE tehtävä"},
  "result": {"en": "", "fi": ""},
  "summary": {"en": "SAMPLE mobile summary", "fi": "SAMPLE mobiiliyhteenveto"},
  "project": {
    "title": {"en": "SAMPLE build", "fi": "SAMPLE toteutus"},
    "description": {"en": "SAMPLE description", "fi": "SAMPLE kuvaus"},
    "tags": [{"en": "SAMPLE tag", "fi": "SAMPLE tunniste"}],
    "links": {"demo": "", "code": "", "commits": "", "writeup": ""},
    "media": []
  },
  "learned": {"en": "", "fi": ""}
}
```

**Personal project example**

```json
{
  "type": "project",
  "date": "2025-03",
  "title": {"en": "SAMPLE project", "fi": "SAMPLE projekti"},
  "role": {"en": "", "fi": ""},
  "description": {"en": "SAMPLE description", "fi": "SAMPLE kuvaus"},
  "summary": {"en": "SAMPLE mobile summary", "fi": "SAMPLE mobiiliyhteenveto"},
  "tags": [{"en": "SAMPLE tag", "fi": "SAMPLE tunniste"}],
  "links": {"demo": "", "code": "", "commits": "", "writeup": ""},
  "media": [],
  "learned": {"en": "", "fi": ""}
}
```

Project titles and individual tags accept either a string (used in both languages) or an `{ "en": "...", "fi": "..." }` object. `links.commits` and `links.commits_other` are optional; when present, they render after the demo and repository links. Each link may be a URL string or an object `{ "url": "...", "label": { "en": "...", "fi": "..." } }` for a localized label override. `add.py` prompts for optional bilingual link labels; leave both blank to use the shared default labels.

Hackathon and personal-project entries may include an optional top-level `contribution` object. It contains `en` and `fi` objects, each with a `heading` string and an `items` list of `{ "label": "...", "text": "..." }` objects. `add.py hackathon` and `add.py project` offer an optional prompt for this field; on the site it appears in a native disclosure. Like other `details.mobile-fold` disclosures, it is closed below 720px and open at wider sizes after the site script runs; the print page omits it.

Hackathon and personal-project entries may also include an optional top-level `summary` object with short `en` and `fi` strings. `add.py hackathon` and `add.py project` offer an optional prompt for it. The summary appears above awards on screens narrower than 720px only; it is not shown on wider screens or the print page. `details.mobile-fold` disclosures render open in their HTML fallback. The site script closes them below 720px, keeps them open at wider sizes, updates their state when crossing the breakpoint, and opens them before printing.

Each language file may include `profile.ai_use` with localized `title` and `text` strings. The title and statement render as a full-width card on the home page and as a profile section on the print page; the statement is also included in `site/llms.txt`.

## Checks and CI

Run `python3 tools/check.py` locally. It runs content validation, unit tests, local link and fragment resolution, language parity, HTML checks, external-resource and contrast checks, privacy-pattern checks and a temporary-build freshness comparison. The GitHub Actions workflow runs the checks and a Lighthouse audit for both home pages. Actions are not run locally.

Regenerate the English and Finnish Open Graph images from the current name and headlines with `python3 tools/make_og.py`. This uses an already available headless browser; do not install one as part of the build. The tool writes `tools/og.lock`, and `tools/check.py` reports a stale image input hash with the regeneration command.

The Lighthouse report is an audit result, not a score claim for this site. To record a measurement, run the `lighthouse` job in GitHub Actions and use its uploaded report artifact. In `content/quality.json`, record the `performance`, `accessibility`, `best_practices` and `seo` scores from each audited language under `lighthouse.en` and `lighthouse.fi`, together with the actual `measured_on` date and a short `source` note naming the workflow run. Record median mobile LCP (milliseconds), CLS and TBT (milliseconds) under `lighthouse.mobile_metrics` when available. The footer displays both sets only when every score field is valid; do not enter estimates or reuse configured minimum thresholds as results.

## Cloudflare Workers deployment

The Worker is named `cv` and serves static assets from `./site`; there is no build command. Deploy with `npx wrangler deploy`.

Live host: [cv.valtteri-pertila.workers.dev](https://cv.valtteri-pertila.workers.dev/).
## Design decisions

- Static output keeps the deployed site simple to host.
- The build and checks use the Python standard library.
- One small script manages the theme toggle, mobile disclosure state and menu dismissal.
- The CSP restricts resource sources to the same origin.
- Content stays separate from page rendering code.
- English and Finnish entries are stored together where they describe the same item.

## Responsive layout

The home page uses three viewport ranges. Below 720px, the content is a single column and timeline dates sit above their cards. From 720px through 1023px, the page remains one column while entries with images place text and screenshots side by side. At 1024px and wider, the page is centered at a maximum width of 80rem with 2.4rem side padding; the intro puts the hero and contact block on one row, and the timeline spans the full page width. Paragraphs and other long text are capped at about 75 characters per line.

The compact sticky top bar keeps the brand, language switch, theme toggle and native menu together at every width. Timeline filters are radio controls styled as plain text and filtered by CSS `:has()`, so choosing a category does not depend on JavaScript.

Timeline screenshots remain in static galleries. Selecting a screenshot links to its local `:target` lightbox overlay; the visible close link, image area and backdrop return to the page. The overlay uses the existing bilingual alt text and caption, requires no JavaScript, and is hidden when printing. When an entry has several screenshots, the gallery stacks them in the card's image column on wider screens and wraps them on narrow screens.

