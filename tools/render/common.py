"""Shared escaping, URL, and page helpers for renderers reading bilingual content."""

import html
import json
import os
import posixpath
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlparse

__all__ = ['esc', 'real', 'filled', 'localized_text', 'profile_key', 'rel_dir', 'page_file', 'clean_url', 'build_year', 'link_url', 'link', 'heading', 'json_ld', 'content_model', 'check_registry', 'page_dirs', 'page_url', 'language_switch', 'brand_link', 'site_menu', 'top_bar', 'structured_data', 'code_panel', 'mobile_fold', 'closed_fold', 'display_date', 'timeline_sort_key', 'VISIBLE_ROLE_IDS', 'visible_timeline_items', 'result_summary', 'count_external_resources', 'external_request_count', 'size_line', 'valid_lighthouse', 'not_found']

VISIBLE_ROLE_IDS = {"forward-forever", "art-zenter-academy"}


def esc(value):
    return html.escape(str(value), quote=True)


def real(value):
    return isinstance(value, str) and bool(value.strip()) and not value.strip().startswith("[")


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def localized_text(value, lang):
    if isinstance(value, dict):
        value = value.get(lang, "")
    return value if isinstance(value, str) else ""


def profile_key(value):
    transliteration = str.maketrans({"ä": "a", "ö": "o", "å": "a"})
    normalized = value.lower().translate(transliteration)
    return re.sub(r"[^a-z0-9]+", "_", normalized).strip("_") or "skills"


def rel_dir(source, target):
    path = posixpath.relpath(target or ".", source or ".")
    return ("./" if path == "." else path.rstrip("/") + "/")


def page_file(base, directory):
    base = Path(base)
    target = base / directory / "index.html" if directory else base / "index.html"
    try:
        target.resolve().relative_to(base.resolve())
    except ValueError as error:
        raise ValueError(f"generated page path escapes output directory: {directory!r}") from error
    return target


def clean_url(value):
    return value.rstrip("/") + "/" if value else ""


def build_year():
    return os.environ.get("CV_BUILD_YEAR", str(date.today().year))


def link_url(value):
    return value.get("url", "") if isinstance(value, dict) else value


def link(url, label, lang=None):
    if isinstance(url, dict):
        override = localized_text(url.get("label", {}), lang) if lang else ""
        label = override or label
        url = link_url(url)
    if not url:
        return ""
    external = str(url).startswith(("http://", "https://"))
    attrs = ' rel="noopener noreferrer"' if external else ""
    return f'<a href="{esc(url)}"{attrs}>{esc(label)}</a>'


def heading(title):
    return f'<h2>{esc(title)}</h2>'


def json_ld(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def content_model(content_dir, ui, sample=False):
    descriptions = ui.get("contentDescriptions", {})
    rows = []
    for path in sorted(content_dir.glob("*.json"), key=lambda item: item.name):
        key = path.stem
        detail = descriptions.get(key, "Structured project content." if ui.get("lang") == "en" else "Rakenteinen projektisisältö.")
        filename = ("SAMPLE " if sample else "") + path.name
        description = ("SAMPLE " if sample else "") + detail
        rows.append(f"<tr><th scope=\"row\"><code>{esc(filename)}</code></th><td>{esc(description)}</td></tr>")
    return "<table><thead><tr><th scope=\"col\">" + esc(ui["contentFile"]) + "</th><th scope=\"col\">" + esc(ui["contentHolds"]) + "</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def check_registry(lang, sample=False):
    from tools.check import CHECKS
    index = 1 if lang == "en" else 2
    return "<ul>" + "".join(f"<li>{esc(('SAMPLE ' if sample else '') + item[index])}</li>" for item in CHECKS) + "</ul>"


def page_dirs(en, fi, has_now):
    pages = {"home": {"en": "", "fi": "fi"},
             "how": {"en": en["slugs"]["how"], "fi": "fi/" + fi["slugs"]["how"]},
             "changelog": {"en": en["slugs"]["changelog"], "fi": "fi/" + fi["slugs"]["changelog"]}}
    if has_now:
        pages["now"] = {"en": en["slugs"]["now"], "fi": "fi/" + fi["slugs"]["now"]}
    pages["print"] = {"en": "cv-print", "fi": "fi/cv-print"}
    return pages


def page_url(domain, directory):
    return clean_url(domain) + (directory.rstrip("/") + "/" if directory else "")


def language_switch(lang, page, pages, ui):
    current = pages[page][lang]
    other_lang = "fi" if lang == "en" else "en"
    href = rel_dir(current, pages[page][other_lang])
    current_mark = ' aria-current="true"'
    en_mark = current_mark if lang == "en" else ""
    fi_mark = current_mark if lang == "fi" else ""
    return (f'<nav class="language-switch" aria-label="{esc(ui["languageNav"])}">'
            f'<a href="{rel_dir(current, pages[page]["en"])}"{en_mark}>EN</a><span aria-hidden="true">|</span>'
            f'<a href="{rel_dir(current, pages[page]["fi"])}"{fi_mark}>FI</a></nav>')


def brand_link(name, href):
    parts = name.split(" ", 1)
    brand = f'<span class="first">{esc(parts[0])}</span>'
    if len(parts) == 2 and parts[1]:
        brand += f' <span class="last">{esc(parts[1])}</span>'
    return f'<a class="brand" href="{esc(href)}">{brand}</a>'


def site_menu(lang, page, pages, shared, text):
    ui = text["ui"]
    groups = []
    about = [(key, ui[label]) for key, label in (("how", "navHow"), ("changelog", "navChangelog")) if key in pages]
    more = [("now", ui["navNow"])] if "now" in pages else []
    if "print" in pages:
        more.append(("print", ui["printVersion"]))
    more.extend((key, label) for key, label, url in (("github", "GitHub", shared.get("github")), ("linkedin", "LinkedIn", shared.get("linkedin"))) if real(url))
    for label, entries in ((ui["menuAbout"], about), (ui["menuMore"], more)):
        if not entries:
            continue
        links = []
        for key, title in entries:
            external = key in ("github", "linkedin")
            href = shared[key] if external else rel_dir(pages[page][lang], pages[key][lang])
            marker = "↗" if external else "→"
            attrs = ' rel="noopener noreferrer"' if external else ""
            links.append(f'<a href="{esc(href)}"{attrs}>{esc(title)}<span aria-hidden="true">{marker}</span></a>')
        groups.append(f'<div class="menu-group"><p class="menu-label">// {esc(label)}</p>{"".join(links)}</div>')
    if not groups:
        return ""
    return (f'<details class="menu-wrap"><summary aria-label="{esc(ui["navMenu"])}"><span class="menu-icon" aria-hidden="true"><i></i><i></i><i></i></span></summary>'
            f'<nav aria-label="{esc(ui["mainNav"])}">{"".join(groups)}</nav></details>')


def top_bar(lang, page, pages, shared, text, sample=False):
    ui = text["ui"]
    home_href = rel_dir(pages[page][lang], pages["home"][lang])
    brand = brand_link(shared.get("name", ""), home_href)
    menu = site_menu(lang, page, pages, shared, text)
    switch = language_switch(lang, page, pages, ui)
    if sample:
        switch = switch.replace(">EN<", ">SAMPLE EN<").replace(">FI<", ">SAMPLE FI<")
    toggle = (f'<button class="theme-toggle" type="button" aria-pressed="false" '
              f'data-light-label="{esc(ui["themeLabelLight"])}" data-dark-label="{esc(ui["themeLabelDark"])}" '
              f'data-light-aria="{esc(ui["themeToLight"])}" data-dark-aria="{esc(ui["themeToDark"])}" '
              f'aria-label="{esc(ui["themeToLight"])}">{esc(ui["themeLabelLight"])}</button>')
    return f'<header class="topbar">{brand}<div class="topbar-controls">{switch}{toggle}{menu}</div></header>'


def structured_data(page, lang, shared, text, domain, pages):
    person = {"@type": "Person"}
    for key, value in (("name", shared.get("name")), ("email", shared.get("email")), ("jobTitle", text.get("headline"))):
        if real(value):
            person[key] = value
    availability = next((row.get("value", "") for row in text.get("hero", {}).get("status", [])
                         if row.get("key") == "availability" and real(row.get("value"))), "")
    if availability:
        person["description"] = availability
    same_as = [value for value in (shared.get("linkedin"), shared.get("github"), shared.get("repo")) if real(value)]
    if same_as:
        person["sameAs"] = same_as
    skills = [entry.get("group", "") for entry in text.get("skills", []) if real(entry.get("group"))]
    skills.extend(item.get("label", "") if isinstance(item, dict) else item
                  for entry in text.get("skills", []) for item in entry.get("items", [])
                  if real(item.get("label", "") if isinstance(item, dict) else item))
    if skills:
        person["knowsAbout"] = skills
    if page == "home":
        graph = [person, {"@type": "WebSite", "name": shared["name"], "url": page_url(domain, pages["home"][lang]), "inLanguage": text["lang"]}]
        return {"@context": "https://schema.org", "@graph": graph}
    current_url = page_url(domain, pages[page][lang])
    home_url = page_url(domain, pages["home"][lang])
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": text["ui"]["navHome"], "item": home_url},
        {"@type": "ListItem", "position": 2, "name": text["ui"].get("navHow" if page == "how" else "navChangelog" if page == "changelog" else "navNow"), "item": current_url}]}


def code_panel(lines, cls="", ui=None):
    if not lines: return ""
    rows = []
    for key, vals in lines:
        label = (ui or {}).get("fieldLabels", {}).get(key, str(key).replace("_", " "))
        parts = str(label).split(" · ")
        label_html = (f'<span class="code-label-parts">{"".join(f"<span>{esc(part)}</span>" for part in parts)}</span>'
                      if len(parts) > 1 else esc(label))
        if isinstance(vals, list):
            items = []
            for value in vals:
                if isinstance(value, dict) and value.get("proof"):
                    label = value.get("label", "")
                    aria = (ui or {}).get("proofSkill", "See proof for {skill}").format(skill=label)
                    items.append(f'<li><a class="skill-proof" href="{esc(value["proof"])}" aria-label="{esc(aria)}">{esc(label)}</a></li>')
                else:
                    items.append(f"<li>{esc(value.get('label', '') if isinstance(value, dict) else value)}</li>")
            rows.append(f'<div class="code-line"><dt>{label_html}</dt><dd class="array"><ul>{"".join(items)}</ul></dd></div>')
        else:
            rows.append(f'<div class="code-line"><dt>{label_html}</dt><dd>{esc(vals)}</dd></div>')
    return f'<div class="code {cls}"><dl>{"".join(rows)}</dl></div>'


def mobile_fold(content, summary, cls=""):
    if not content:
        return ""
    class_attr = f" {cls}" if cls else ""
    return f'<details class="mobile-fold{class_attr}" open><summary>{esc(summary)}</summary>{content}</details>'


def closed_fold(content, summary, cls=""):
    if not content:
        return ""
    class_attr = f" {cls}" if cls else ""
    return f'<details class="fold-closed{class_attr}" open><summary>{esc(summary)}</summary>{content}</details>'


def display_date(item, lang):
    value = item.get("date_start") or item.get("start") or item.get("date", "")
    end = item.get("date_end", "")
    if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", str(value)): return str(value)
    y, m = int(value[:4]), int(value[5:7])
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    months_fi = ("tammi", "helmi", "maalis", "huhti", "touko", "kesä", "heinä", "elo", "syys", "loka", "marras", "joulu")
    if len(value) == 7: return f"{m:02d}/{y}" if lang == "fi" else f"{months[m-1]} {y}"
    d = int(value[8:10])
    if lang == "fi": return f"{d}.–{int(end[8:10])}.{m}.{y}" if len(end) == 10 and end[:7] == value[:7] else f"{d}.{m}.{y}"
    return f"{d}–{int(end[8:10])} {months[m-1]} {y}" if len(end) == 10 and end[:7] == value[:7] else f"{d} {months[m-1]} {y}"


def timeline_sort_key(pair):
    index, item = pair
    value = item.get("date_start") or item.get("start") or item.get("date", "")
    if re.fullmatch(r"\d{4}-\d{2}", str(value)):
        value += "-01"
    try:
        relevance = 0 if item.get("relevance", "tech") == "other" else 1
        return (relevance, 1, date.fromisoformat(value).toordinal(), -index)
    except (TypeError, ValueError):
        relevance = 0 if item.get("relevance", "tech") == "other" else 1
        return (relevance, 0, 0, -index)


def visible_timeline_items(timeline):
    return [(index, item) for index, item in enumerate(timeline)
            if item.get("type") != "role" or item.get("id") in VISIBLE_ROLE_IDS or item.get("compact") is True]


def result_summary(items, lang):
    patterns = {
        "en": re.compile(r"\b(?:winner|\d+(?:st|nd|rd|th))\b", re.IGNORECASE),
        "fi": re.compile(r"\b(?:voittaja|\d+\.\s*sija)\b", re.IGNORECASE),
    }
    output = []
    for item in items:
        if item.get("type") != "hackathon":
            continue
        result = item.get("result", {})
        raw = result.get(lang, "") if isinstance(result, dict) else ""
        lines = [line.strip() for line in raw.splitlines() if line.strip()] if isinstance(raw, str) else []
        project = item.get("project", {})
        proofs = project.get("proofs", [])
        for line in lines:
            match = patterns[lang].search(line)
            if not match:
                continue
            proof = next((row for row in proofs if localized_text(row.get("result", {}), lang) == line), {})
            label = localized_text(proof.get("short_label", {}), lang)
            if not label and isinstance(result, dict):
                label = localized_text(result.get("short_label", {}), lang)
            if not label:
                prefix = line[:match.start()].strip(" —–·")
                event = item.get("event", "")
                label = ", ".join(value for value in (prefix, event) if value)
            output.append((match.group(0).lower(), label))
    return output


def count_external_resources(document):
    tags = re.findall(r"<(?:script|img|iframe|source|video|audio|link)\b[^>]*>", document, re.I)
    count = 0
    for tag in tags:
        rel = re.search(r'\brel=["\']([^"\']+)', tag, re.I)
        if tag.lower().startswith("<link") and rel and not set(rel.group(1).lower().split()) & {"stylesheet", "icon", "preload", "modulepreload", "manifest"}:
            continue
        for attr in ("src", "href"):
            match = re.search(rf'\b{attr}=["\']([^"\']+)', tag, re.I)
            if match and urlparse(match.group(1)).scheme in ("http", "https"):
                count += 1
        srcset = re.search(r'\bsrcset=["\']([^"\']+)', tag, re.I)
        if srcset:
            count += sum(urlparse(candidate.strip().split()[0]).scheme in ("http", "https")
                         for candidate in srcset.group(1).split(",") if candidate.strip())
    return count


def external_request_count(document, stylesheet, script, favicon):
    count = count_external_resources(document)
    count += len(re.findall(r"url\(\s*['\"]?https?://", stylesheet, re.I))
    count += len(re.findall(r"(?:import\s*\(|from\s*|src\s*=\s*)['\"]https?://", script, re.I))
    count += len(re.findall(r"(?:href|src)=['\"]https?://", favicon, re.I))
    return count


def size_line(lang, ui, byte_count, external, contrast_pass, quality=None):
    contrast = ui["contrastLabel"] if contrast_pass else ""
    size = f"{byte_count / 1000:.1f}"
    if lang == "fi":
        size = size.replace(".", ",")
    value = ui["buildChecked"].format(external=external, size=size, contrast=contrast)
    quality = quality or {}
    if valid_lighthouse(quality.get("lighthouse", {})):
        lighthouse = quality["lighthouse"]
        if "en" in lighthouse and "fi" in lighthouse:
            footer_values = {f"{lang}_{key}": score for lang in ("en", "fi") for key, score in lighthouse[lang].items()}
        else:
            footer_values = lighthouse
        value += ui["lighthouseFooter"].format(**footer_values)
    return value


def valid_lighthouse(value):
    if not isinstance(value, dict):
        return False
    required = ("measured_on", "source")
    if any(key not in value or value[key] in (None, "") for key in required):
        return False
    try:
        score_keys = ("performance", "accessibility", "best_practices", "seo")
        if "en" in value or "fi" in value:
            if not all(isinstance(value.get(lang), dict) and all(key in value[lang] for key in score_keys) for lang in ("en", "fi")):
                return False
            score_values = [value[lang][key] for lang in ("en", "fi") for key in score_keys]
        else:
            if not all(key in value for key in score_keys):
                return False
            score_values = [value[key] for key in score_keys]
        if any(not isinstance(score, (int, float)) or not 0 <= score <= 100 for score in score_values):
            return False
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value["measured_on"]):
            return False
        date.fromisoformat(value["measured_on"])
    except (ValueError, TypeError):
        return False
    return True


def not_found(shared, en, fi, pages, sizes, contrast_pass, domain, sample=False):
    sample_prefix = "SAMPLE " if sample else ""
    bar = top_bar("en", "home", pages, shared, en, sample)
    not_found_title = f'{en["ui"]["notFoundTitle"]} / {fi["ui"]["notFoundTitle"]}'
    og_image = clean_url(domain) + "og.png"
    return "\n".join(["<!doctype html>", '<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="dark light"><meta name="theme-color" content="#101614">',
        f'<title>{esc(not_found_title)}</title>', f'<meta property="og:title" content="{esc(not_found_title)}"><meta property="og:locale" content="en_US"><meta property="og:image" content="{esc(og_image)}"><meta name="twitter:card" content="summary_large_image">',
        '<script src="theme.js"></script><link rel="stylesheet" href="style.css"></head><body id="top">',
        f'<a class="skip-link" href="#main">{esc(sample_prefix + en["ui"]["skip"])}</a>{bar}',
        f'<main id="main" class="not-found"><section class="hero"><h1>{esc(sample_prefix + en["ui"]["notFoundTitle"])} / {esc(sample_prefix + fi["ui"]["notFoundTitle"])}</h1></section><p lang="en">{esc(sample_prefix + en["ui"]["notFoundText"])}</p><p lang="fi">{esc(sample_prefix + fi["ui"]["notFoundText"])}</p></main>',
        f'<footer><p>{sample_prefix}© {build_year()} {esc(shared["name"])}</p><a class="back-to-top" href="#top">{esc(sample_prefix + en["ui"]["backToTop"])}</a></footer>', '</body></html>', ""])
