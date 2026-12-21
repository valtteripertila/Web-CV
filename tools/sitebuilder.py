"""Stable rendering facade: read content structures and write generated pages to site/."""

import shutil
from datetime import date
from pathlib import Path

from tools.quality import contrast_report
from tools.render.common import *
from tools.render.home import home_sections
from tools.render.llms import make_llms
from tools.render.print_page import print_body

def how_body(lang, shared, text, site_info, quality, pages, sizes, contrast_pass, root, sample=False):
    ui = text["ui"]
    labels = ui
    intro = site_info.get("intro", {}).get(lang, "")
    architecture_lines = ["content/*.json", "  -> build.py", "  -> site/", "  -> GitHub main", "  -> Cloudflare Workers"]
    if sample:
        architecture_lines = ["SAMPLE " + line for line in architecture_lines]
    diagram = "\n".join(architecture_lines)
    files_table = content_model(root / "content", ui, sample)
    checks = check_registry(lang, sample)
    csp = ""
    headers = root / "site" / "_headers"
    if headers.exists():
        for line in headers.read_text(encoding="utf-8").splitlines():
            if "Content-Security-Policy:" in line:
                csp = line.split("Content-Security-Policy:", 1)[1].strip()
                break
    if sample and csp:
        csp = "SAMPLE " + csp
    fact_text = f'{ui["externalRequests"]}: {sizes["external"]}; {ui["siteBytes"]}: {sizes[lang] / 1000:.1f} KB; {ui["contrastPass"] if contrast_pass else ui["contrastFail"]}.'
    score = quality.get("lighthouse", {}) if isinstance(quality, dict) else {}
    if valid_lighthouse(score):
        sections = []
        for language in ("en", "fi") if "en" in score and "fi" in score else ("",):
            values = score[language] if language else score
            prefix = language.upper() + " " if language else ""
            sections.append(prefix + ", ".join(f"{name.replace('_', ' ')} {values[name]}" for name in ("performance", "accessibility", "best_practices", "seo")))
        fact_text += " " + ui["lighthouseLabel"] + ": " + "; ".join(sections) + f" ({score['measured_on']})."
    sections = [
        f'<section id="overview">{heading(labels["overview"])}<p>{esc(intro)}</p></section>',
        f'<section id="architecture">{heading(labels["architecture"])}<pre aria-label="{esc(ui["architecture"])}">{esc(diagram)}</pre></section>',
        f'<section id="content-model">{heading(labels["contentModel"])}{files_table}</section>',
        f'<section id="automated-checks">{heading(labels["automatedChecks"])}{checks}</section>',
        f'<section id="constraints">{heading(labels["constraints"])}<h3>{esc(ui["cspLabel"])}</h3><pre>{esc(csp)}</pre><h3>{esc(ui["buildFacts"])}</h3><p>{esc(fact_text)}</p></section>'
    ]
    if real(shared.get("repo")) and urlparse(shared["repo"]).scheme in ("http", "https"):
        sections.append(f'<section id="source">{heading(labels["source"])}<p>{link(shared["repo"], ui["source"])}</p></section>')
    note = text.get("profile", {}).get("ai_use", {}).get("text", "")
    if real(note):
        sections.append(f'<section id="ai-assisted">{heading(labels["aiAssisted"])}<p>{esc(note)}</p></section>')
    return "".join(sections)


def changelog_body(lang, text, changelog):
    ui = text["ui"]
    entries = []
    for item in changelog:
        value = item.get(lang, "")
        if real(value):
            entries.append(f'<li><time datetime="{esc(item["date"])}">{esc(item["date"])}</time> — {esc(value)}</li>')
    return f'<section id="entries"><ol class="changelog-list">{"".join(entries)}</ol></section>'


def now_body(lang, text, now):
    ui = text["ui"]
    entries = [item.get(lang, "") for item in now.get("items", []) if real(item.get(lang, ""))]
    return (f'<section id="now">{heading(ui["navNow"])}'
            f'<p>{esc(ui["nowIntro"])}</p><p><strong>{esc(ui["updated"])}:</strong> <time datetime="{esc(now["updated"])}">{esc(now["updated"])}</time></p>'
            f'<ul>{"".join(f"<li>{esc(value)}</li>" for value in entries)}</ul></section>')


def render_document(page, lang, shared, text, body, pages, domain, sizes, contrast_pass, root, sample=False):
    directory = pages[page][lang]
    depth = rel_dir(directory, "")
    asset_prefix = "" if not directory else depth
    if asset_prefix == "./":
        asset_prefix = ""
    ui = text["ui"]
    page_title = shared["name"] if page == "home" else ui["navHow"] if page == "how" else ui["navChangelog"] if page == "changelog" else ui["printVersion"] if page == "print" else ui["navNow"]
    description = text.get("ui", {}).get("meta_description", "")
    canonical = page_url(domain, directory)
    counterpart = page_url(domain, pages[page]["fi" if lang == "en" else "en"])
    lang_alts = (f'<link rel="alternate" hreflang="en" href="{esc(page_url(domain, pages[page]["en"]))}">'
                 f'<link rel="alternate" hreflang="fi" href="{esc(page_url(domain, pages[page]["fi"]))}">'
                 f'<link rel="alternate" hreflang="x-default" href="{esc(page_url(domain, pages[page]["en"]))}">')
    depth_path = asset_prefix
    structured = structured_data(page, lang, shared, text, domain, pages)
    structured_tag = '<script type="application/ld+json">' + json_ld(structured) + "</script>"
    og_image = "og.png" if lang == "en" else "og-fi.png"
    og = ""
    if not sample and (root / "site" / og_image).exists():
        og = '<meta property="og:image" content="' + esc(clean_url(domain) + og_image) + '"><meta name="twitter:card" content="summary_large_image">'
    bar = top_bar(lang, page, pages, shared, text, sample)

    title = page_title if real(page_title) else ui["navHome"]
    if page == "home":
        prompt = ""
        header_h1 = ""
        page_intro = ""
        title_tag = text.get("ui", {}).get("meta_title", title)
    else:
        prompt = ("SAMPLE " if sample else "") + "cat " + page
        header_h1 = esc(title)
        page_intro = f'<p class="page-intro">{esc(ui["changelogIntro"] if page == "changelog" else ui["pageIntro"])}</p>'
        title_tag = f'{shared["name"]} – CV' if page == "print" else title
    footer = (f'<footer><p>{"SAMPLE " if sample else ""}© {build_year()} {esc(shared["name"])}</p>'
              f'<a class="back-to-top" href="#top">{esc(ui["backToTop"])}</a></footer>')
    prefix = "SAMPLE " if sample else ""
    body_class = ' class="print-cv-page"' if page == "print" else ""
    return "\n".join([
        "<!doctype html>", f'<html lang="{esc(lang)}"><head>',
        '  <meta charset="utf-8">', '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f'  <title>{esc(title_tag)}</title>', f'  <meta name="description" content="{esc(description)}">',
        *(['  <meta name="robots" content="noindex">'] if page == "print" else []),
        '  <meta name="color-scheme" content="dark light">', '  <meta name="theme-color" content="#101614">',
        f'  <link rel="canonical" href="{esc(canonical)}">', f'  {lang_alts}',
        f'  <meta property="og:title" content="{esc(title_tag)}">', f'  <meta property="og:locale" content="{esc(text.get("locale", "en_US" if lang == "en" else "fi_FI"))}">', f'  <meta property="og:description" content="{esc(description)}">',
        f'  <meta property="og:type" content="website"><meta property="og:url" content="{esc(canonical)}">{og}',
        f'  <link rel="icon" href="{depth_path}favicon.svg" type="image/svg+xml">',
        f'  <script defer src="{depth_path}theme.js"></script>', f'  <link rel="stylesheet" href="{depth_path}style.css">', f'  {structured_tag}',
        f'</head><body id="top"{body_class}>', f'  <a class="skip-link" href="#main">{esc(ui["skip"])}</a>',
        f'  {bar}',
        f'  <main id="main">{("<section class=page-hero><p class=shell-prompt>$ cat "+esc(page)+"</p><h1>"+esc(title)+"</h1><p class=page-intro>"+esc(ui["changelogIntro"] if page == "changelog" else ui["pageIntro"])+"</p></section>" if page not in ("home", "print") else "")}{body}</main>', f'  {footer}', '</body></html>', ""
    ])


def _sample_label(value):
    if isinstance(value, dict):
        return {key: _sample_label(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sample_label(item) for item in value]
    if isinstance(value, str) and value and not value.startswith("SAMPLE "):
        return "SAMPLE " + value
    return value


def _sample_media(preview_img, count, prefix):
    rows = []
    for number in range(1, count + 1):
        name = f"{prefix}-{number}.svg"
        target = preview_img / name
        target.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><rect width="640" height="360" fill="#1a2420"/><text x="320" y="190" text-anchor="middle" fill="#8bd6ae" font-family="monospace" font-size="42">SAMPLE</text></svg>\n', encoding="utf-8")
        rows.append({"file": name, "alt": {"en": "SAMPLE preview image", "fi": "SAMPLE esimerkkikuva"},
                     "caption": {"en": "SAMPLE preview", "fi": "SAMPLE esikatselu"}})
    return rows


def _sample_timeline(preview_img):
    blank_links = {"demo": "", "code": "", "writeup": ""}
    blank_bi = {"en": "SAMPLE preview text", "fi": "SAMPLE esimerkkiteksti"}
    preview_hack = {"type": "hackathon", "date_start": "2026-09-18", "date_end": "2026-09-20", "event": "SAMPLE Hackathon",
                    "what": blank_bi, "where": blank_bi, "theme": blank_bi,
                    "team": {"name": "SAMPLE Team", "size": 5}, "role": blank_bi, "result": blank_bi,
                    "project": {"title": "SAMPLE Build", "description": blank_bi, "tags": ["SAMPLE Data"],
                                "links": blank_links, "media": _sample_media(preview_img, 4, "SAMPLE-hackathon")},
                    "learned": blank_bi}
    return [preview_hack,
            {"type": "project", "date": "2026-08", "title": "SAMPLE One image project", "role": blank_bi,
             "description": blank_bi, "tags": ["SAMPLE Build"], "links": blank_links,
             "media": _sample_media(preview_img, 1, "SAMPLE-project-one"), "learned": blank_bi},
            {"type": "project", "date": "2026-07", "title": "SAMPLE Two image project", "role": blank_bi,
             "description": blank_bi, "tags": [], "links": blank_links,
             "media": _sample_media(preview_img, 2, "SAMPLE-project-two"), "learned": blank_bi},
            {"type": "project", "date": "2026-06", "title": "SAMPLE Text project", "role": blank_bi,
             "description": blank_bi, "tags": [], "links": blank_links, "media": [], "learned": blank_bi},
            {"type": "hackathon", "date_start": "2026-05-01", "date_end": "", "event": "SAMPLE Hackathon without images",
             "what": blank_bi, "where": blank_bi, "theme": blank_bi, "team": {"name": "", "size": 0},
             "role": blank_bi, "result": {"en": "", "fi": ""},
             "project": {"title": "SAMPLE Entry", "description": blank_bi, "tags": [], "links": blank_links, "media": []},
             "learned": {"en": "", "fi": ""}},
            {"type": "role", "start": "2026-04", "end": "", "employer": "SAMPLE Employer", "role": blank_bi,
             "points": {"en": ["SAMPLE Contribution"], "fi": ["SAMPLE Työpanos"]}},
            {"type": "role", "start": "2026-03", "end": "2026-04", "employer": "SAMPLE Employer", "role": blank_bi,
             "points": {"en": [], "fi": []}}]


def _prepare_sample(root, out, shared, en, fi, site_info, quality, changelog):
    shared, en, fi = _sample_label(shared), _sample_label(en), _sample_label(fi)
    shared.update({"name": "SAMPLE Person", "initials": "SAMPLE", "email": "", "github": "", "linkedin": "", "repo": ""})
    en.update({"headline": "SAMPLE Computer science student", "summary": "SAMPLE Building small software projects and learning through team work.",
               "education": [{"degree": "SAMPLE First-year student", "school": "SAMPLE Example University", "years": "SAMPLE 2026–present"}],
               "certifications": ["SAMPLE Certificate"], "skills": [{"group": "SAMPLE Tools", "items": ["SAMPLE Python", "SAMPLE Git"]}],
               "languages": ["SAMPLE Finnish", "SAMPLE English"],
               "profile": {"ai_use": {"title": "SAMPLE Working with AI", "text": "SAMPLE AI use statement."}},
               "hero": {"prompt": "SAMPLE whoami", "status": [{"key": "location", "value": "SAMPLE Espoo"},
                         {"key": "looking_for", "value": "SAMPLE learning opportunities"}, {"key": "availability", "value": "SAMPLE available"}]}})
    fi.update({"headline": "SAMPLE Tietojenkäsittelytieteen opiskelija", "summary": "SAMPLE Rakennan ohjelmistoprojekteja ja opin tiimityössä.",
               "education": [{"degree": "SAMPLE Ensimmäisen vuoden opiskelija", "school": "SAMPLE Esimerkkikorkeakoulu", "years": "SAMPLE 2026–nykyhetki"}],
               "certifications": ["SAMPLE Todistus"], "skills": [{"group": "SAMPLE Työkalut", "items": ["SAMPLE Python", "SAMPLE Git"]}],
               "languages": ["SAMPLE suomi", "SAMPLE englanti"],
               "profile": {"ai_use": {"title": "SAMPLE Tekoälyn käyttö", "text": "SAMPLE tekoälyn käyttöä koskeva lausunto."}},
               "hero": {"prompt": "SAMPLE whoami", "status": [{"key": "location", "value": "SAMPLE Espoo"},
                         {"key": "looking_for", "value": "SAMPLE oppimismahdollisuudet"}, {"key": "availability", "value": "SAMPLE käytettävissä"}]}})
    changelog = []
    site_info = {"intro": {"en": "SAMPLE This page documents the example site.", "fi": "SAMPLE Tämä sivu kuvaa esimerkkisivustoa."}}
    site_info, quality, changelog = _sample_label(site_info), _sample_label(quality), _sample_label(changelog)
    shared["domain"] = ""
    preview_img = out / "img"
    preview_img.mkdir(parents=True, exist_ok=True)
    timeline = _sample_timeline(preview_img)
    en["slugs"] = {"how": "how-this-site-is-built", "changelog": "changelog", "now": "now"}
    fi["slugs"] = {"how": "sivuston-rakenne", "changelog": "muutosloki", "now": "nyt"}
    now = {"updated": "", "items": []}
    return shared, en, fi, timeline, site_info, quality, changelog, now


def _site_resources(root, shared, quality):
    stylesheet = (root / "site" / "style.css").read_text(encoding="utf-8")
    theme = (root / "site" / "theme.js").read_text(encoding="utf-8")
    contrast_pass, _ = contrast_report(stylesheet)
    favicon = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="10" fill="#8bd6ae"/>'
               f'<text x="32" y="42" text-anchor="middle" font-family="system-ui,sans-serif" font-size="30" font-weight="700" fill="#101614">{esc(shared.get("initials", ""))}</text></svg>')
    css_bytes, js_bytes, icon_bytes = (len(value.encode("utf-8")) for value in (stylesheet, theme, favicon))
    size = {"external": external_request_count("", stylesheet, theme, favicon), "en": 0, "fi": 0, "quality": quality}
    return stylesheet, theme, contrast_pass, favicon, css_bytes, js_bytes, icon_bytes, size


def _measure_home_pages(root, shared, en, fi, timeline, pages, domain, contrast_pass, sample,
                        stylesheet, theme, favicon, css_bytes, js_bytes, icon_bytes, size):
    rendered = {}
    for lang, text in (("en", en), ("fi", fi)):
        body = home_sections(lang, shared, text, timeline, text["ui"], sample=sample, root=root)
        rendered[("home", lang)] = body
        total = css_bytes + js_bytes + icon_bytes
        for _ in range(6):
            size[lang] = total
            document = render_document("home", lang, shared, text, body, pages, domain, size, contrast_pass, root, sample)
            size["external"] = external_request_count(document, stylesheet, theme, favicon)
            updated = len(document.encode("utf-8")) + css_bytes + js_bytes + icon_bytes
            if updated == total:
                break
            total = updated
        size[lang] = total
    return rendered


def _render_pages(root, out, shared, en, fi, timeline, site_info, quality, changelog, now,
                  pages, domain, size, contrast_pass, rendered, sample):
    out_files = {}
    for page in ("home", "how", "changelog", "now", "print"):
        if page not in pages:
            continue
        for lang, text in (("en", en), ("fi", fi)):
            if page == "home":
                body = rendered[(page, lang)]
            elif page == "how":
                body = how_body(lang, shared, text, site_info, quality, pages, size, contrast_pass, root, sample)
            elif page == "changelog":
                body = changelog_body(lang, text, changelog)
            elif page == "print":
                body = print_body(lang, shared, text, timeline)
            else:
                body = now_body(lang, text, now)
            document = render_document(page, lang, shared, text, body, pages, domain, size, contrast_pass, root, sample)
            out_files[page_file(out, pages[page][lang])] = document
    return out_files


def _write_site_outputs(root, out, shared, en, fi, timeline, pages, domain, size,
                        contrast_pass, favicon, out_files, sample, has_now):
    for path, content in out_files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    if not has_now:
        for directory in (en["slugs"]["now"], "fi/" + fi["slugs"]["now"]):
            path = page_file(out, directory)
            if path.exists():
                path.unlink()
    (out / "favicon.svg").write_text(favicon, encoding="utf-8", newline="\n")
    llms = make_llms(shared, en, fi, timeline, pages, domain)
    if sample:
        llms = "SAMPLE " + llms
    (out / "llms.txt").write_text(llms, encoding="utf-8", newline="\n")
    robots = f"User-agent: *\nAllow: /\nSitemap: {domain.rstrip('/')}/sitemap.xml\n"
    (out / "robots.txt").write_text(robots, encoding="utf-8", newline="\n")
    sitemap_urls = [(page, lang, page_url(domain, langs[lang]))
                    for page, langs in pages.items() if page != "print" for lang in ("en", "fi")]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for page, lang, url in sitemap_urls:
        sitemap.append(f'  <url><loc>{esc(url)}</loc>')
        for alt_lang in ("en", "fi"):
            alternate = page_url(domain, pages[page][alt_lang])
            sitemap.append(f'    <xhtml:link rel="alternate" hreflang="{alt_lang}" href="{esc(alternate)}" />')
        if lang == "en":
            sitemap.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{esc(url)}" />')
        sitemap.append("  </url>")
    sitemap.append("</urlset>")
    (out / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8", newline="\n")
    (out / "404.html").write_text(not_found(shared, en, fi, pages, size, contrast_pass, domain, sample),
                                  encoding="utf-8", newline="\n")
    if sample:
        shutil.copy2(root / "site" / "style.css", out / "style.css")
        shutil.copy2(root / "site" / "theme.js", out / "theme.js")
        shutil.copy2(root / "site" / "_headers", out / "_headers")


def generate(root, shared, en, fi, timeline, site_info, quality, changelog, now, output_dir=None, sample=False):
    root = Path(root)
    out = Path(output_dir) if output_dir else root / "site"
    out.mkdir(parents=True, exist_ok=True)
    if sample and out.resolve() != (root / "preview").resolve():
        raise ValueError("sample output is restricted to preview/")
    if sample:
        shared, en, fi, timeline, site_info, quality, changelog, now = _prepare_sample(
            root, out, shared, en, fi, site_info, quality, changelog)
    has_now = bool(now.get("items"))
    pages = page_dirs(en, fi, has_now)
    domain = shared.get("domain", "")
    resources = _site_resources(root, shared, quality)
    stylesheet, theme, contrast_pass, favicon, css_bytes, js_bytes, icon_bytes, size = resources
    rendered = _measure_home_pages(root, shared, en, fi, timeline, pages, domain, contrast_pass, sample,
                                   stylesheet, theme, favicon, css_bytes, js_bytes, icon_bytes, size)
    out_files = _render_pages(root, out, shared, en, fi, timeline, site_info, quality, changelog, now,
                              pages, domain, size, contrast_pass, rendered, sample)
    _write_site_outputs(root, out, shared, en, fi, timeline, pages, domain, size, contrast_pass,
                        favicon, out_files, sample, has_now)
    print("Generated: " + ", ".join(str(path.relative_to(out)).replace("\\", "/") for path in sorted(out_files)))
    return out_files
