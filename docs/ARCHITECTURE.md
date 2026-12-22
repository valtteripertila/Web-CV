# Site architecture

## Data flow

The editable source is the bilingual JSON in `content/`. `build.py` reads and validates those files, then calls the stable `tools.sitebuilder.generate()` entry point. The facade delegates home, print CV, and `llms.txt` rendering to `tools/render/`; shared escaping, URL, date, and document helpers live in `common.py`. The generator writes deterministic HTML, metadata, and text files to `site/`. Images and other local assets are maintained under `site/` and are referenced by content records.

Run `python3 build.py` after editing source content and commit the regenerated output with it. Cloudflare Workers is connected to this GitHub repository and deploys on every push to `main`. There is no build command; deployment runs `npx wrangler deploy` and serves static assets from `./site`. Commit the generated `site/` files with each content change; the freshness check in `tools/check.py` enforces that the generated files are current.

## Checks and freshness

`python3 tools/check.py` runs content validation, unit tests, visible-label and spelling checks, links and fragments, language parity, HTML structure, top bar, external resources, domain consistency, code overflow, changelog heading, contrast, responsive layout, Open Graph asset lock, print pages, SEO descriptions, privacy patterns, and freshness.

The freshness check builds into a temporary directory and compares generated files with committed `site/` output. This catches stale output without replacing the committed site. CI runs the same check suite and a Lighthouse audit for both home pages.

## Constraints and decisions

- The build and checks use only the Python standard library. Builds run offline and do not fetch remote resources.
- English and Finnish content stays paired in the same source records and page-generation flow.
- The output uses a strict self-only script policy; `site/theme.js` is the sole script.
- Timeline filters use native controls and CSS `:has()`; image lightboxes use local fragment targets. Both work without added JavaScript.
- Generated pages are committed because deployment serves repository output directly. Source JSON remains the editing source of truth.
