"""Render the home page sections from bilingual content data."""

import re
from pathlib import Path
from urllib.parse import quote

from tools.media import image_dimensions
from tools.render.common import (
    closed_fold,
    code_panel,
    display_date,
    esc,
    filled,
    heading,
    link,
    localized_text,
    mobile_fold,
    real,
    result_summary,
    timeline_sort_key,
    visible_timeline_items,
)


def _hero_section(lang, shared, text, entries, ui):
    hero = text.get("hero", {})
    status = {row.get("key", ""): row.get("value", "") for row in hero.get("status", []) if filled(row.get("value"))}
    email = shared.get("email", "")
    subject = quote(ui["emailSubject"], safe="") if email else ""
    email_cta = f'<a class="email-cta" href="{esc("mailto:" + email + "?subject=" + subject)}">{esc(ui["emailMe"])}</a>' if email else ""
    location, looking_for = status.get("location", ""), status.get("looking_for", "")
    if lang == "en":
        intro_facts = f'Based in {esc(location)}. Looking for {esc(looking_for)}.'
    else:
        intro_facts = f'Sijainti: {esc(location)}. Haussa: {esc(looking_for)}.'
    availability = status.get("availability", "").split(" · ", 1)
    availability_html = "".join(f"<span>{esc(line)}</span>" for line in availability if filled(line))
    contact_links = []
    for key in ("github", "linkedin"):
        url = shared.get(key, "")
        if real(url):
            contact_links.append(f'<a href="{esc(url)}" rel="noopener noreferrer">{esc(ui[key])}<span aria-hidden="true"> ↗</span></a>')
    contact_html = f'<div class="intro-contact-links">{"".join(contact_links)}</div>' if contact_links else ""
    results = result_summary(entries, lang)
    result_html = '<ul class="hero-results">' + "".join(
        f'<li class="hero-result"><span class="result-word">{esc(word)}</span> <span class="result-label">{esc(label).replace(" · ", "&#160;·&#160;")}</span></li>'
        for word, label in results) + "</ul>" if results else ""
    return (f'<section class="intro"><div class="hero"><h1>{esc(shared.get("name", ""))}</h1>'
            f'<p class="headline">{esc(text.get("headline", ""))}</p><p class="intro-facts">{intro_facts}</p>{result_html}</div>'
            f'<div class="contact"><p class="availability">{availability_html}</p>{email_cta}{contact_html}</div></section>')


def _timeline_filters(entries, ui):
    kinds = [kind for kind in ("hackathon", "project", "role") if any(item.get("type") == kind for item in entries)]
    if len(kinds) <= 1:
        return ""
    labels = {"hackathon": ui["filterHackathons"], "project": ui["filterProjects"], "role": ui["filterRoles"]}
    choices = [("all", ui["filterAll"])] + [(kind, labels[kind]) for kind in kinds]
    controls = "".join(
        f'<input type="radio" name="timeline-filter" id="f-{kind}" {"checked" if kind == "all" else ""}>'
        f'<label for="f-{kind}"><span>{esc(label)}</span><span class="filter-count">'
        f'{sum(item.get("type") == kind for item in entries) if kind != "all" else len(entries)}</span></label>'
        for kind, label in choices)
    return f'<fieldset class="filters"><legend class="sr-only">{esc(ui["filterLegend"])}</legend>{controls}</fieldset>'


def _media_figure(item, media, media_index, entry_index, lang, root, sample, ui):
    src = ("../" if lang == "fi" else "") + "img/" + media.get("file", "")
    alt = media.get("alt", {}).get(lang, "")
    if src == "img/" or not alt:
        return ""
    base = (root / "preview" / "img" if sample else root / "site" / "img") if root else Path()
    try:
        dimensions = image_dimensions(base / media.get("file", ""))
    except (OSError, ValueError):
        dimensions = None
    dimensions_html = f' width="{dimensions[0]}" height="{dimensions[1]}"' if dimensions else ""
    caption = media.get("caption", {}).get(lang, "")
    caption_text = ("SAMPLE " if sample else "") + f"fig.{media_index} — {caption}" if caption else ""
    label = ui["fullSizeImage"]
    responsive = sorted(
        (row for row in media.get("responsive", []) if isinstance(row, dict) and row.get("file") and isinstance(row.get("width"), int)),
        key=lambda row: row["width"])
    thumb_src = src
    srcset_attr = ""
    if responsive:
        responsive_srcset = ", ".join(f'{("../" if lang == "fi" else "")}img/{row["file"]} {row["width"]}w' for row in responsive)
        thumb_src = ("../" if lang == "fi" else "") + "img/" + responsive[0]["file"]
        sizes = "(min-width: 1280px) 26rem, (min-width: 1024px) 32vw, (min-width: 720px) 32vw, calc(100vw - 3rem)"
        srcset_attr = f' srcset="{esc(responsive_srcset)}" sizes="{esc(sizes)}"'
    entry_key = re.sub(r"[^a-z0-9-]+", "-", str(item.get("id") or entry_index + 1).lower()).strip("-")
    lightbox_id = f"lightbox-{entry_key}-{media_index}"
    close_label = ui["closeLightbox"]
    lightbox = (f'<div id="{esc(lightbox_id)}" class="lightbox" role="dialog" aria-modal="true" aria-label="{esc(label)}" tabindex="-1">'
                f'<a class="lightbox-backdrop" href="#main" aria-label="{esc(close_label)}"></a>'
                f'<div class="lightbox-content"><a class="lightbox-close" href="#main" aria-label="{esc(close_label)}">{esc(close_label)}</a>'
                f'<a class="lightbox-image-close" href="#main" aria-label="{esc(close_label)}"><img src="{esc(src)}" alt="{esc(alt)}"{dimensions_html} loading="lazy" decoding="async"></a>'
                f'{f"<p>{esc(caption_text)}</p>" if caption_text else ""}</div></div>')
    figure = (f'<figure><a class="media-fullsize" href="#{esc(lightbox_id)}" aria-label="{esc(label)}">'
              f'<img src="{esc(thumb_src)}"{srcset_attr} alt="{esc(alt)}"{dimensions_html} loading="lazy" decoding="async">'
              f'<span>{esc(label)}</span></a>{f"<figcaption>{esc(caption_text)}</figcaption>" if caption_text else ""}</figure>')
    return figure + lightbox


def _entry_media(item, entry_index, lang, root, sample, ui):
    kind = item.get("type")
    rows = item.get("project", {}).get("media", []) if kind == "hackathon" else item.get("media", [])
    figures = [_media_figure(item, media, media_index, entry_index, lang, root, sample, ui)
               for media_index, media in enumerate(rows, 1)]
    figures = [figure for figure in figures if figure]
    return f'<div class="media-gallery">{"".join(figures)}</div>' if figures else ""


def _entry_tags_and_links(item, kind, lang, sample, ui):
    links = item.get("project", {}).get("links", {}) if kind == "hackathon" else item.get("links", {})
    tag_rows = item.get("project", {}).get("tags", []) if kind == "hackathon" else item.get("tags", [])
    tag_values = [localized_text(tag, lang) for tag in tag_rows]
    tags = "".join(f'<span>{("SAMPLE #" + esc(value[7:] if value.startswith("SAMPLE ") else value)) if sample else "#" + esc(value)}</span>'
                   for value in tag_values if filled(value))
    commits_label = localized_text(links.get("commits_label", {}), lang) or ui["myCommits"]
    commit_link = link(links.get("commits"), commits_label, lang)
    commit_note = localized_text(links.get("commits_note", {}), lang)
    commit_item = f'{commit_link} <span class="commit-search-note">{esc(commit_note)}</span>' if commit_link and commit_note else commit_link
    destinations = (link(links.get("demo"), ui["demo"], lang), link(links.get("code"), ui["repo"], lang),
                    commit_item, link(links.get("commits_other"), ui["otherCommits"], lang), link(links.get("writeup"), ui["writeup"], lang))
    return tags, " ".join(filter(None, destinations))


def _role_entry_content(item, date_text, lang, ui):
    points = item.get("points", {}).get(lang, [])
    role = item.get("role", {}).get(lang, "")
    note = item.get("note", {}).get(lang, "") if isinstance(item.get("note"), dict) else ""
    note_html = f'<p class="role-note">{esc(note)}</p>' if note else ""
    bullets = "<ul>" + "".join(f"<li>{esc(point)}</li>" for point in points) + "</ul>" if points else ""
    content = (f'<span class="entry-kind"><span>{esc(ui["role"])}</span> <span>{esc(item.get("employer", ""))}</span></span>'
               f'<h3>{esc(role)}</h3>{note_html}{bullets}')
    end = item.get("end", "")
    if end:
        if end != item.get("start", ""):
            date_text += f' – {display_date({"date": end}, lang)}'
    else:
        date_text += f' – {ui["present"]}'
    return date_text, content


def _hackathon_results(item, project, lang, ui):
    result_value = item.get("result", {}).get(lang, "")
    result_lines = [line.strip() for line in result_value.splitlines() if line.strip()] if isinstance(result_value, str) else []
    items = []
    for line in result_lines:
        proof = next((row for row in project.get("proofs", []) if localized_text(row.get("result", {}), lang) == line), None)
        proof_html = ""
        if proof:
            href = ("../" if lang == "fi" else "") + proof.get("file", "")
            label = localized_text(proof.get("label", {}), lang)
            if label:
                proof_html = f'<a class="result-proof" href="{esc(href)}">{esc(label)}</a>'
        items.append('<li class="result-panel">' + esc(line).replace(" · ", "&#160;·&#160;") + proof_html + "</li>")
    results_html = f'<ul class="result-panels">{"".join(items)}</ul>' if result_lines else ""
    summary = localized_text(item.get("summary", ""), lang)
    summary_html = f'<p class="entry-summary">{esc(summary)}</p>' if summary else ""
    return results_html, summary_html


def _hackathon_challenges(item, lang, ui):
    rows = []
    for challenge in item.get("challenges", []):
        if not isinstance(challenge, dict):
            continue
        rows.append((localized_text(challenge.get("track", ""), lang), challenge.get("description", {}).get(lang, "")))
        if challenge.get("team_context"):
            rows.append(("team_context", localized_text(challenge["team_context"], lang)))
    panel = code_panel(rows, "challenge-code", ui)
    return closed_fold(panel, ui["fullChallengeDescriptions"], "challenge-details") if rows else ""


def _hackathon_contribution(item, lang, ui):
    source = item.get("contribution", {})
    contribution = source.get(lang, {})
    commits = source.get("commits", {})
    rows = [(entry.get("label", ""), entry.get("text", ""))
            for entry in contribution.get("items", []) if isinstance(entry, dict)]
    note = contribution.get("note", "")
    note_html = f'<p class="contribution-note">{esc(note)}</p>' if note else ""
    summary = ui["mobileFoldContribution"].format(mine=commits.get("mine", 0), total=commits.get("total", 0))
    return (closed_fold(f'{note_html}{code_panel(rows, "contribution-code", ui)}',
                        summary, "contribution-details") if rows else "")


def _hackathon_info(item, lang, ui):
    info = []
    for key in ("what", "where", "theme"):
        value = item.get(key, {}).get(lang, "")
        if value:
            info.append((key, value))
    team_name = item.get("team", {}).get("name", "")
    if team_name:
        info.append((ui["teamLabel"], team_name))
    size = item.get("team", {}).get("size")
    if size:
        info.append(("team", ui["teamSize"].format(count=size)))
    return info


def _hackathon_role(item, lang, ui):
    if item.get("contribution"):
        return ""
    role = item.get("role", {}).get(lang, "")
    role_lines = [line.strip() for line in role.splitlines() if line.strip()]
    role_html = (f'<section class="hackathon-role"><h4>{esc(ui["fieldLabels"]["my_role"])}</h4>'
                 f'<ul>{"".join(f"<li>{esc(line)}</li>" for line in role_lines)}</ul></section>' if len(role_lines) > 1 else "")
    return mobile_fold(role_html, ui["fieldLabels"]["my_role"]) if role_html and item.get("summary") else role_html


def _hackathon_content(item, lang, ui, role_html, tags):
    project = item.get("project", {})
    results_html, summary_html = _hackathon_results(item, project, lang, ui)
    challenges_html = _hackathon_challenges(item, lang, ui)
    contribution_html = _hackathon_contribution(item, lang, ui)
    project_title = localized_text(project.get("title", ""), lang)
    project_description = project.get("description", {}).get(lang, "")
    subtitle = project.get("subtitle", {}).get(lang, "") if isinstance(project.get("subtitle"), dict) else ""
    title_html = f"<h4>{esc(project_title)}</h4>" if project_title else ""
    subtitle_html = f'<p class="project-subtitle">{esc(subtitle)}</p>' if subtitle else ""
    description_html = f"<p>{esc(project_description)}</p>" if project_description else ""
    team_name = item.get("team", {}).get("name", "")
    size = item.get("team", {}).get("size")
    team_parts = []
    if team_name:
        team_parts.append(f'{ui["teamLabel"]}: {team_name}')
    if size:
        size_label = ui["teamSize"].format(count=size)
        team_parts.append(size_label if team_name else f'{ui["teamLabel"]}: {size_label}')
    team_html = f'<p class="project-team">{" ".join(f"<span>{esc(part)}</span>" for part in team_parts)}</p>' if team_parts else ""
    event = esc(item.get("event", ""))
    learned = item.get("learned", {}).get(lang, "")
    learned_html = f'<details><summary>{esc(ui["learned"])}</summary><p>{esc(learned)}</p></details>' if learned else ""
    what_built = ("SAMPLE // " + esc(ui["whatBuilt"][7:])) if ui["whatBuilt"].startswith("SAMPLE ") else "// " + esc(ui["whatBuilt"])
    info_html = closed_fold(code_panel(_hackathon_info(item, lang, ui), "hackathon-code", ui), ui["mobileFoldDetails"])
    return (f'<span class="entry-kind">{esc(ui["hackathon"])}</span><h3>{event}</h3>{summary_html}{results_html}'
            f'{title_html}{team_html}{subtitle_html}{description_html}{role_html}{contribution_html}{info_html}'
            f'{challenges_html}<p class="what-built">{what_built}</p>{learned_html}')


def _project_content(item, lang, ui):
    title = localized_text(item.get("title", ""), lang)
    role = item.get("role", {}).get(lang, "")
    description = item.get("description", {}).get(lang, "")
    summary = localized_text(item.get("summary", ""), lang)
    summary_html = f'<p class="entry-summary">{esc(summary)}</p>' if summary else ""
    role_html = f'<p class=project-role>{esc(role)}</p>' if role else ""
    title_html = f"<h3>{esc(title)}</h3>" if title else ""
    description_html = f"<p>{esc(description)}</p>" if description else ""
    learned = item.get("learned", {}).get(lang, "")
    learned_html = f'<details><summary>{esc(ui["learned"])}</summary><p>{esc(learned)}</p></details>' if learned else ""
    return f'<span class="entry-kind">{esc(ui["project"])}</span>{title_html}{summary_html}{role_html}{description_html}{learned_html}'


def _timeline_entry(item, entry_index, lang, ui, sample, root):
    kind = item.get("type")
    date_text = display_date(item, lang)
    if sample:
        date_text = "SAMPLE " + date_text
    media = _entry_media(item, entry_index, lang, root, sample, ui)
    tags, linkrows = _entry_tags_and_links(item, kind, lang, sample, ui)
    if kind == "role":
        date_text, content = _role_entry_content(item, date_text, lang, ui)
    elif kind == "hackathon":
        content = _hackathon_content(item, lang, ui, _hackathon_role(item, lang, ui), tags)
    else:
        content = _project_content(item, lang, ui)
    if tags:
        content += f'<p class="project-tags">{tags}</p>'
    if linkrows:
        content += f'<p class="project-links">{linkrows}</p>'
    entry_id = f' id="{esc(item["id"])}"' if item.get("id") else ""
    has_media = " has-media" if media else ""
    return (f'<article{entry_id} class="timeline-entry" data-kind="{kind}"><div class="entry-date">{esc(date_text)}</div>'
            f'<div class="entry-card"><div class="entry-layout{has_media}"><div class="entry-text">{content}</div>{media}</div></div></article>')


def _compact_role_group(items, lang, ui):
    lines = [localized_text(item.get("compact_text", {}), lang) for item in items]
    lines = [line for line in lines if line]
    content = "".join(f"<li>{esc(line)}</li>" for line in lines)
    return (f'<article class="timeline-entry compact-role-group" data-kind="role"><div class="entry-date" aria-hidden="true"></div>'
            f'<div class="entry-card"><div class="entry-layout"><div class="entry-text"><span class="entry-kind">{esc(ui["role"])}</span>'
            f'<h3>{esc(ui["earlierWorkExperience"])}</h3><ul class="compact-role-lines">{content}</ul></div></div></div></article>')


def _timeline_section(entries, lang, ui, sample, root):
    ordered = [item for _, item in sorted(visible_timeline_items(entries), key=timeline_sort_key, reverse=True)]
    filters = _timeline_filters(ordered, ui)
    cards = []
    index = 0
    while index < len(ordered):
        item = ordered[index]
        if item.get("type") == "role" and item.get("compact") is True:
            end = index + 1
            while end < len(ordered) and ordered[end].get("type") == "role" and ordered[end].get("compact") is True:
                end += 1
            cards.append(_compact_role_group(ordered[index:end], lang, ui))
            index = end
            continue
        cards.append(_timeline_entry(item, index, lang, ui, sample, root))
        index += 1
    if not cards:
        return ""
    return f'<section id="timeline">{heading(ui["timeline"])}{filters}<div class="timeline">{"".join(cards)}</div></section>'


def _profile_items(values, ui):
    rows = []
    for value in values:
        if isinstance(value, dict) and value.get("proof"):
            label = value.get("label", "")
            proof = value["proof"]
            external = proof.startswith("https://")
            template = ui.get("verifyCredential", "Verify credential: {name}") if external else ui.get("proofSkill", "See proof for {skill}")
            aria = template.format(name=label, skill=label)
            rel = ' rel="noopener noreferrer"' if external else ""
            rows.append(f'<li><a class="skill-proof" href="{esc(proof)}"{rel} aria-label="{esc(aria)}">{esc(label)}</a></li>')
        else:
            rows.append(f"<li>{esc(value.get('label', '') if isinstance(value, dict) else value)}</li>")
    return "<ul>" + "".join(rows) + "</ul>" if rows else ""


def _profile_skills(text, ui):
    skill_groups, tool_groups = [], []
    for index, group in enumerate(text.get("skills", [])):
        values = [value for value in group.get("items", []) if filled(value.get("label", "") if isinstance(value, dict) else value)]
        if values:
            (tool_groups if index == 1 else skill_groups).append((group, values))
    cards = []
    if skill_groups:
        grouped = "".join(f'<div class="profile-subgroup"><h4>{esc(group.get("group", ""))}</h4>{_profile_items(values, ui)}</div>' for group, values in skill_groups)
        cards.append(f'<article class="profile-card"><h3>{esc(ui["printSkills"])}</h3>{grouped}</article>')
    for group, values in tool_groups:
        cards.append(f'<article class="profile-card"><h3>{esc(group.get("group", ""))}</h3>{_profile_items(values, ui)}</article>')
    return cards


def _profile_education(text, ui):
    education_parts = [[str(item.get(key, "")) for key in ("degree", "school", "years") if filled(item.get(key))]
                       for item in text.get("education", [])]
    certs = [value for value in text.get("certifications", [])
             if filled(value.get("label", "") if isinstance(value, dict) else value)]
    languages = [value for value in text.get("languages", []) if filled(value)]
    education_items = "".join(f'<li class="education-parts">{" ".join(f"<span>{esc(part)}</span>" for part in parts)}</li>'
                              for parts in education_parts if parts)
    education_html = (f'<div class="profile-subgroup"><h4>{esc(ui["printEducation"])}</h4><ul>{education_items}</ul></div>'
                      if education_items else "")
    certifications_html = (f'<div class="profile-subgroup"><h4>{esc(ui["fieldLabels"]["certifications"])}</h4>{_profile_items(certs, ui)}</div>'
                           if certs else "")
    languages_html = (f'<div class="profile-subgroup"><h4>{esc(ui["fieldLabels"]["spoken"])}</h4>{_profile_items(languages, ui)}</div>'
                      if languages else "")
    if not (education_html or certifications_html or languages_html):
        return ""
    return (f'<article class="profile-card"><h3>{esc(ui["profileEducationLanguages"])}</h3>'
            f'{education_html}{certifications_html}{languages_html}</article>')


def _profile_section(text, ui):
    cards = _profile_skills(text, ui)
    education = _profile_education(text, ui)
    if education:
        cards.append(education)
    ai_use = text.get("profile", {}).get("ai_use", {})
    if ai_use.get("title") and ai_use.get("text"):
        cards.append(f'<article class="profile-card profile-ai"><h3>{esc(ai_use["title"])}</h3><p>{esc(ai_use["text"])}</p></article>')
    return f'<section id="profile">{heading(ui["profile"])}<div class="profile-grid">{"".join(cards)}</div></section>' if cards else ""


def _contact_section(shared, ui, email_cta):
    links = [f'<a href="{esc(shared[key])}" rel="noopener noreferrer">{esc(ui[key])}</a>'
             for key in ("github", "linkedin") if real(shared.get(key))]
    actions = " ".join(filter(None, (email_cta, *links)))
    return f'<section id="contact">{heading(ui["contact"])}<div class="contact-buttons">{actions}</div></section>' if actions else ""


def home_sections(lang, shared, text, timeline, ui, sample=False, root=None):
    entries = [item for _, item in sorted(visible_timeline_items(timeline), key=timeline_sort_key, reverse=True)]
    hero = _hero_section(lang, shared, text, entries, ui)
    timeline_html = _timeline_section(timeline, lang, ui, sample, root)
    profile = _profile_section(text, ui)
    email = shared.get("email", "")
    subject = quote(ui["emailSubject"], safe="") if email else ""
    email_cta = f'<a class="email-cta" href="{esc("mailto:" + email + "?subject=" + subject)}">{esc(ui["emailMe"])}</a>' if email else ""
    contact = _contact_section(shared, ui, email_cta)
    return "".join(part for part in (hero, timeline_html, profile, contact) if part)
