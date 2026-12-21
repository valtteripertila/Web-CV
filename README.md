# Web-CV

A bilingual, static CV site generated from structured English and Finnish content.

[Live site](https://cv.valtteri-pertila.workers.dev) · [CI workflow](https://github.com/valtteripertila/Web-CV/actions/workflows/ci.yml)

## Overview

The site presents a computer science student's education, skills, roles, and projects.
Its content is authored in JSON, validated, and rendered to static HTML with Python's
standard library. The generated `site/` directory can be served by a static host.

## Screenshot

![Desktop view in the dark theme](docs/img/cv-desktop-dark.webp)

## Features

- English and Finnish pages with page-by-page language switching.
- Dark and light themes, responsive layouts, and print/PDF-friendly CV output.
- Timeline filters and screenshot lightboxes that work without JavaScript.
- Localized project links, optional mobile summaries, contribution details, and changelog.
- Same-origin assets and a restrictive Content Security Policy.

## Run locally

From the repository root, build the pages and run the offline checks:

```sh
python3 build.py
python3 tools/check.py
```

On Windows, use `py -3 build.py` and `py -3 tools/check.py`.
Serve the generated site locally:

```sh
python3 -m http.server 8000 --directory site
```

Then open `http://localhost:8000/`. On Windows, use
`py -3 -m http.server 8000 --directory site`.

## Content

The editable source is under `content/`; generated pages and static assets are under
`site/`. Edit the source JSON, rebuild, and include the generated output when publishing.
See the [content editing guide](docs/EDITING.md) for entry fields, examples, and media rules.

| File | Purpose |
| --- | --- |
| `content/shared.json` | Shared profile links, name, domain, and status |
| `content/en.json`, `content/fi.json` | Localized profile and interface text |
| `content/timeline.json` | Bilingual roles, hackathons, and project entries |
| `content/site_info.json` | Site overview and AI-use statement |
| `content/changelog.json`, `content/now.json` | Change history and current focus |
| `content/quality.json` | Optional recorded Lighthouse measurements |

## Build and checks

`build.py` validates content and writes the static pages. `tools/check.py` runs content,
unit-test, link, language-parity, HTML, privacy-pattern, contrast, and generated-output
checks. GitHub Actions runs the checks and a Lighthouse audit. Local checks do not deploy
the site.

To regenerate the social preview images, run `python3 tools/make_og.py` or
`py -3 tools/make_og.py`. The command uses an already available headless browser; it is
not part of the standard build.

## Deployment

The Cloudflare Worker is named `cv` and serves static assets from `./site`.
Deploy manually with:

```sh
npx wrangler deploy
```

The repository does not establish whether an external Cloudflare integration deploys
automatically on pushes.

## AI-assisted development

I use AI tools in my work and disclose their use. My usual workflow is Claude for
planning, Codex for building, and GitHub Copilot for reviewing. In the Junction project,
GitHub Copilot and Codex, as AI coding agents, wrote code in roughly equal measure.
This website is built with Codex. I review all AI-generated output myself. The site
publishes this disclosure in both languages.

## Selected project history

- I generated the CV site from structured content. <!-- from-user-history -->
- I organized projects by hackathon and personal project type. <!-- from-user-history -->
- I moved work experience into bilingual entries. <!-- from-user-history -->
- I added a dark-default theme toggle and responsive layouts. <!-- from-user-history -->
- I added CSS-only screenshot lightboxes and documented the bilingual workflow. <!-- from-user-history -->

## License and personal content

The source code and tooling are available under the [MIT License](LICENSE).
Personal content and media are excluded; see the [content notice](CONTENT-NOTICE.md)
before copying or republishing this project.
