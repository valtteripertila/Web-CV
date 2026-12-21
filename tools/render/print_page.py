"""Render the print CV blocks from bilingual content data."""

from tools.render.common import (
    display_date,
    esc,
    filled,
    link,
    localized_text,
    timeline_sort_key,
    visible_timeline_items,
)


def _sentence_end(value):
    value = str(value).strip()
    return value if value.endswith(".") else value + "."


def _print_header(lang, shared, text, ui):
    availability = next((row.get("value", "") for row in text.get("hero", {}).get("status", []) if row.get("key") == "availability"), "")
    availability_html = esc(availability)
    status = {row.get("key", ""): row.get("value", "") for row in text.get("hero", {}).get("status", [])}
    location, looking_for = status.get("location", ""), status.get("looking_for", "")
    facts = (f"Based in {location}. Looking for {looking_for}." if lang == "en"
             else f"Sijainti: {location}. Haussa: {looking_for}.")
    intro = f'<p class="print-headline">{esc(text.get("headline", ""))}</p><p class="print-intro-facts">{esc(facts)}</p>'
    contact = [link("mailto:" + shared.get("email", ""), shared.get("email", ""))]
    contact.extend(filter(None, (link(shared.get("github"), ui["github"]), link(shared.get("linkedin"), ui["linkedin"]))))
    contact_html = " ".join(value for value in contact if value)
    header = (f'<header><h1>{esc(shared.get("name", ""))}</h1>{intro}<div class="print-contact">{contact_html}</div>'
              f'<p class="print-availability"><strong>{esc(ui["printAvailability"])}:</strong> {availability_html}</p></header>')
    return header


def _print_project_summary(item, project, lang):
    subtitle = project.get("subtitle", {}).get(lang, "") if isinstance(project.get("subtitle"), dict) else ""
    description = project.get("description", {}).get(lang, "")
    summary = subtitle or (description.split(". ", 1)[0].rstrip(".") + "." if description else "")
    if item.get("id") == "trace":
        summary = ("AI-powered continuous behavioral biometrics prototype. Not validated."
                   if lang == "en" else "Tekoälypohjainen jatkuvan käyttäytymisbiometriikan prototyyppi. Ei validoitu.")
    return localized_text(project.get("title", ""), lang), summary


def _print_event(item, lang):
    where = item.get("where", {}).get(lang, "")
    what = item.get("what", {}).get(lang, "")
    event = (f'<p class="print-event"><span>{esc(item.get("event", ""))}</span> '
             f'<span>{esc(display_date(item, lang))}</span> <span>{esc(where)}</span></p>')
    return event + f'<p class="print-event-details">{esc(what)}</p>'


def _print_project_role(item, lang, ui):
    role_text = item.get("role", {}).get(lang, "")
    lines = [line.strip() for line in role_text.splitlines() if line.strip()]
    if len(lines) > 1:
        return f'<div class="print-role"><strong>{esc(ui["printMyRole"])}:</strong><ul>{"".join(f"<li>{esc(line)}</li>" for line in lines)}</ul></div>'
    return f'<p class="print-role"><strong>{esc(ui["printMyRole"])}:</strong> {esc(role_text)}</p>' if role_text else ""


def _print_results(item, project, lang):
    lines = [line.strip() for line in item.get("result", {}).get(lang, "").splitlines() if line.strip()]
    proofs = project.get("proofs", [])
    prefix = "../" if lang == "en" else "../../"
    items = []
    for line in lines:
        proof = next((row for row in proofs if localized_text(row.get("result", {}), lang) == line), None)
        proof_link = link(prefix + proof.get("file", ""), localized_text(proof.get("label", {}), lang)) if proof else ""
        items.append(f'<p class="print-result"><strong>{esc(line).replace(" · ", "&#160;·&#160;")}</strong> {proof_link}</p>')
    return "".join(items)


def _print_project_links(project, ui, lang):
    urls = project.get("links", {})
    links = (link(urls.get("demo"), ui["demo"], lang),
             link(urls.get("code"), ui["repo"], lang),
             link(urls.get("commits"), localized_text(urls.get("commits_label", {}), lang) or ui["myCommits"], lang),
             link(urls.get("commits_other"), ui["otherCommits"], lang),
             link(urls.get("writeup"), ui["writeup"], lang))
    rendered = " ".join(filter(None, links))
    return f'<div class="print-links">{rendered}</div>' if rendered else ""


def _print_project(item, lang, ui):
    is_hackathon = item.get("type") == "hackathon"
    project = item.get("project", {}) if is_hackathon else item
    title, summary = _print_project_summary(item, project, lang)
    if not title:
        return ""
    event = _print_event(item, lang) if is_hackathon else ""
    role = _print_project_role(item, lang, ui)
    contribution = item.get("contribution", {}).get(lang, {}) if is_hackathon else {}
    note = contribution.get("print_note", contribution.get("note", ""))
    note_html = f'<p class="print-contribution-note">{esc(note)}</p>' if note else ""
    results = _print_results(item, project, lang) if is_hackathon else ""
    links = _print_project_links(project, ui, lang)
    return (f'<article class="print-project"><h3>{esc(title)}</h3>{event}<p>{esc(_sentence_end(summary))}</p>'
            f'{role}{note_html}{results}{links}</article>')


def _print_projects(lang, text, timeline):
    ui = text["ui"]
    visible = [(index, item) for index, item in visible_timeline_items(timeline) if item.get("type") in ("hackathon", "project")]
    items = [_print_project(item, lang, ui) for _, item in sorted(visible, key=timeline_sort_key, reverse=True)]
    return f'<section class="print-section" id="print-projects"><h2>{esc(ui["printProjects"])}</h2>{"".join(items)}</section>'


def _print_role_cards(lang, roles, ui):
    cards = []
    index = 0
    while index < len(roles):
        role = roles[index]
        if role.get("compact") is True:
            end = index + 1
            while end < len(roles) and roles[end].get("compact") is True:
                end += 1
            lines = [localized_text(item.get("compact_text", {}), lang) for item in roles[index:end]]
            lines = [line for line in lines if line]
            text = "".join(f"<p>{esc(line)}</p>" for line in lines)
            cards.append(f'<div class="print-role-compact print-earlier-work"><p class="print-role-heading"><strong>{esc(ui["earlierWorkExperience"])}</strong></p>{text}</div>')
            index = end
            continue
        role_date = display_date({"date": role.get("start", "")}, lang)
        if role.get("end"):
            if role["end"] != role.get("start", ""):
                role_date += " – " + display_date({"date": role["end"]}, lang)
        else:
            role_date += " – " + ui["present"]
        title = localized_text(role.get("role", {}), lang)
        employer = role.get("employer", "")
        role_label = title
        if role.get("id") == "art-zenter-academy":
            role_label = localized_text(role.get("role", {}), lang)
            role_date = "Jan 2024 – present" if lang == "en" else "tammikuu 2024 – nyt"
        if role.get("id") == "forward-forever" and lang == "en":
            role_date = "Aug 2021"
        points = role.get("points", {}).get(lang, [])
        if role.get("id") == "forward-forever":
            points = points[:2]
        bullets = f'<ul>{"".join(f"<li>{esc(_sentence_end(point))}</li>" for point in points)}</ul>' if points else ""
        note = localized_text(role.get("note", {}), lang)
        note_html = f'<p class="print-role-note">{esc(note)}</p>' if note else ""
        cards.append(f'<div class="print-role-compact"><p class="print-role-heading"><strong>{esc(role_label)}</strong> '
                     f'<span>{esc(employer)}</span> <span>{esc(role_date)}</span></p>{note_html}{bullets}</div>')
        index += 1
    return cards


def _print_experience(lang, timeline, ui):
    roles = [item for _, item in sorted(
        [(index, item) for index, item in visible_timeline_items(timeline) if item.get("type") == "role"],
        key=timeline_sort_key, reverse=True)]
    cards = _print_role_cards(lang, roles, ui)
    return (f'<section class="print-section" id="print-experience"><h2>{esc(ui["printExperience"])}</h2>{"".join(cards)}</section>'
            if cards else "")


def _print_education(text, ui):
    education = []
    for item in text.get("education", []):
        parts = [item.get(key, "") for key in ("degree", "school", "years") if filled(item.get(key))]
        if parts:
            education.append(parts)
    items = "".join(f'<li class="print-education-item">{" ".join(f"<span>{esc(_sentence_end(part) if index == len(parts) - 1 else part)}</span>" for index, part in enumerate(parts))}</li>'
                    for parts in education)
    certifications = []
    for credential in text.get("certifications", []):
        if isinstance(credential, dict):
            label = credential.get("label", "")
            proof = credential.get("proof", "")
            if filled(label):
                certifications.append(f"<p>{link(proof, label) if proof else esc(label)}</p>")
        elif filled(credential):
            certifications.append(f"<p>{esc(credential)}</p>")
    certification_html = (f'<h3>{esc(ui["fieldLabels"]["certifications"])}</h3>{"".join(certifications)}'
                          if certifications else "")
    skills = []
    for group in text.get("skills", []):
        labels = [item.get("label", "") if isinstance(item, dict) else item for item in group.get("items", [])]
        labels = [label for label in labels if filled(label)]
        if labels:
            skills.append(f'<li><strong>{esc(group.get("group", ""))}:</strong> {esc(_sentence_end(", ".join(labels)))}</li>')
    return items, certification_html, "".join(skills)


def _print_ai_profile(text, ui):
    ai_use = text.get("profile", {}).get("ai_use", {})
    statement = ui["printAiStatement"]
    if not (ai_use.get("title") and statement):
        return ""
    return f'<section class="print-section" id="print-profile"><h2>{esc(ai_use["title"])}</h2><p>{esc(statement)}</p></section>'


def print_body(lang, shared, text, timeline):
    ui = text["ui"]
    header = _print_header(lang, shared, text, ui)
    projects = _print_projects(lang, text, timeline)
    experience = _print_experience(lang, timeline, ui)
    education_items, certification_html, skills = _print_education(text, ui)
    education = f'<section class="print-section" id="print-education"><h2>{esc(ui["printEducation"])}</h2><ul>{education_items}</ul>{certification_html}</section>'
    skill_section = f'<section class="print-section" id="print-skills"><h2>{esc(ui["printSkills"])}</h2><ul class="print-skills">{skills}</ul></section>'
    ai_profile = _print_ai_profile(text, ui)
    return f'<div class="cv-print">{header}{projects}{experience}{education}{skill_section}{ai_profile}</div>'
