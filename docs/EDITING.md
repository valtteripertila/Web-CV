[Back to the README](../README.md)

# Editing content

## Content files

| File | Edit |
| --- | --- |
| `content/shared.json` | Name, initials, email field, profile URLs, site domain, optional repository URL, and shared status keys |
| `content/en.json`, `content/fi.json` | Translated CV fields, interface text, page slugs, and the AI-use statement |
| `content/timeline.json` | Hackathons, personal projects, and roles; newest entries appear first within their relevance group |
| `content/site_info.json` | Site overview and AI-use note |
| `content/changelog.json` | Dated bilingual history entries, newest first |
| `content/now.json` | Current focus; the page is absent while the item list is empty |
| `content/quality.json` | Optional, manually measured Lighthouse results |

## Add entries

Use `py -3 add.py hackathon`, `py -3 add.py project`, or `py -3 add.py role` to add timeline entries. The equivalent Unix command is `python3 add.py <type>`. Use `py -3 add.py media` or `python3 add.py media` to attach an image, and `add.py now` or `add.py changelog` for those entry types.

The media command copies an image into `site/img/` without overwriting an existing file. Timeline media paths are relative to `site/img/`. Remove the JSON entry and its unused image file to remove an image.

## Relevance and ordering

Hackathon, project, and role entries may set `relevance` to `"tech"` or `"other"`. The helper accepts `--relevance tech|other`; when the field is absent, the entry defaults to `"tech"`. Tech entries appear first, with newer entries first within each group.

Timeline dates use `YYYY-MM` or `YYYY-MM-DD`. A blank role end date means the role is current.

## Roles

Role entries may include an optional bilingual `note` string. It appears below the role title; `add.py role` prompts for it.

## Images

Image alt text is required in both languages; captions are optional. Supported formats are PNG, JPEG, WebP, GIF, SVG, and AVIF. Keep images at or below 1600px on their longest side and preferably below 300 KB. The validator warns above 1600px or 400 KB and rejects files over 5 MB.

A media item may include local `responsive` variants with `file` and pixel `width` values. Declare variants in increasing width order and pre-generate them: the builder checks their widths and emits `srcset` for thumbnails while keeping `file` as the full-size lightbox image. This keeps the build deterministic, offline, and standard-library-only.

## Results and proof labels

For the home-page results line, keep placement words such as `3rd`, `1st`, or `Winner` in the localized `result` text. Add an optional localized `short_label` to `result` for a single award, or to the matching `project.proofs` row when one hackathon has multiple award lines. The generator pairs each placement with that concise label; if none is supplied, it derives a fallback from the result line and event name.

## Links

Project titles and individual tags accept either a string used in both languages or an `{ "en": "...", "fi": "..." }` object. Timeline links may be URL strings or localized objects with `url` and bilingual `label` values. `links.commits` and `links.commits_other` are optional; when present, they render after the demo and repository links. A link group may include bilingual `commits_label` and `commits_note` fields to label an author-name commit search and explain it beside its link. The add helper prompts for optional bilingual link labels; leave both blank to use the shared default.

## Sample entries

The samples below use invented values. Replace every sample value with verified information before adding an entry to the real content files.

### Role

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

### Hackathon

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

### Personal project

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

## Contribution details

Hackathon and personal-project entries may include an optional top-level `contribution` object. It contains `en` and `fi` objects, each with a `heading` string and an `items` list of `{ "label": "...", "text": "..." }` objects. `add.py hackathon` and `add.py project` offer an optional prompt for this field.

The “My role” disclosure is used only for multi-line hackathon roles when the entry has a summary. It starts open in the HTML fallback, closes below 720px after the script loads, and remains open at wider sizes. Secondary details and contribution disclosures start open in the HTML fallback and close at every width after the script loads. All disclosures open before printing, then return to their prior state.

## Mobile summaries

Hackathon and personal-project entries may include an optional top-level `summary` object with short `en` and `fi` strings. `add.py hackathon` and `add.py project` offer an optional prompt for it. The summary appears above awards only below 720px; it is not shown at wider sizes or on the print page.

Timeline filters use native radio controls and CSS, so they work without JavaScript.

## AI-use statement

Each language file must include `profile.ai_use` with localized `title` and `text` strings. The title and statement render as a full-width card on the home page and as a profile section on the print page; the statement is also included in `site/llms.txt`.
