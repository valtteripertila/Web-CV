"""Render llms.txt from bilingual site content and visible timeline entries."""

from tools.render.common import (
    display_date,
    link_url,
    localized_text,
    page_url,
    real,
    timeline_sort_key,
    visible_timeline_items,
)


def _append_language_profile(lines, lang, text):
    if real(text.get("headline")):
        lines.append(text["headline"])
    if real(text.get("summary")):
        lines.append(text["summary"])
    for group in text.get("skills", []):
        labels = [item.get("label", "") if isinstance(item, dict) else item for item in group.get("items", [])]
        labels = [label for label in labels if real(label)]
        if labels:
            lines.append(f'{group.get("group", "")}: {", ".join(labels)}')
    description = text.get("ui", {}).get("meta_description", "")
    if real(description):
        lines.append(description)
    ai_text = text.get("profile", {}).get("ai_use", {}).get("text", "")
    if real(ai_text):
        lines.append(ai_text)
    status_labels = text.get("ui", {}).get("fieldLabels", {})
    status = {row.get("key", ""): row.get("value", "") for row in text.get("hero", {}).get("status", [])}
    location, looking_for = status.get("location", ""), status.get("looking_for", "")
    if real(location) and real(looking_for):
        intro = f"Based in {location}. Looking for {looking_for}." if lang == "en" else f"Sijainti: {location}. Haussa: {looking_for}."
        lines.append(intro)
    for row in text.get("hero", {}).get("status", []):
        key, value = row.get("key", ""), row.get("value", "")
        if key == "availability" and real(value):
            lines.append(f'{status_labels.get(key, key)}: {value}')


def _append_hackathon(lines, event, lang):
    if not (event.get("type") == "hackathon" and real(event.get("where", {}).get(lang))):
        return
    lines.append(f'{event.get("event", "")}: {event["where"][lang]}. {event.get("what", {}).get(lang, "")}')
    role_lines = [line.strip() for line in event.get("role", {}).get(lang, "").splitlines() if line.strip()]
    if role_lines:
        lines.append("My role:" if lang == "en" else "Roolini:")
        lines.extend(f"- {line}" for line in role_lines)
    contribution_note = event.get("contribution", {}).get(lang, {}).get("note", "")
    if real(contribution_note):
        lines.append(contribution_note)
    commit_note = localized_text(event.get("project", {}).get("links", {}).get("commits_note", {}), lang)
    if real(commit_note):
        lines.append(commit_note)


def _append_role(lines, event, lang):
    if event.get("type") != "role":
        return
    if event.get("compact") is True:
        compact_line = localized_text(event.get("compact_text", {}), lang)
        if real(compact_line):
            lines.append(compact_line)
        return
    role_title = localized_text(event.get("role", {}), lang)
    role_date = display_date({"date": event.get("start", "")}, lang)
    if event.get("end"):
        if event["end"] != event.get("start", ""):
            role_date += " – " + display_date({"date": event["end"]}, lang)
    else:
        role_date += " – " + ("Present" if lang == "en" else "nykyhetki")
    lines.append(f'{role_title} · {event.get("employer", "")} ({role_date})')
    note = localized_text(event.get("note", {}), lang)
    if real(note):
        lines.append(f"- {note}")
    lines.extend(f"- {point}" for point in event.get("points", {}).get(lang, []))


def _append_site_links(lines, lang, text, pages, domain):
    lines.append(f"- [{lang.upper()} CV]({page_url(domain, pages['home'][lang])})")
    lines.append(f"- [{text['ui']['navHow']}]({page_url(domain, pages['how'][lang])})")
    lines.append(f"- [{text['ui']['navChangelog']}]({page_url(domain, pages['changelog'][lang])})")
    if "now" in pages:
        lines.append(f"- [{text['ui']['navNow']}]({page_url(domain, pages['now'][lang])})")


def _named_projects(timeline):
    ordered = [item for _, item in sorted(visible_timeline_items(timeline), key=timeline_sort_key, reverse=True)]
    named = []
    for item in ordered:
        if item.get("type") == "role":
            continue
        name = item.get("event") if item.get("type") == "hackathon" else localized_text(item.get("title"), "en")
        if real(name):
            named.append((name, item))
    return named


def _project_destinations(item):
    links = item.get("project", {}).get("links", {}) if item.get("type") == "hackathon" else item.get("links", {})
    destinations = []
    for key in ("demo", "code", "commits", "commits_other", "writeup"):
        value = links.get(key)
        url = link_url(value)
        if real(url):
            label = localized_text(value.get("label", {}), "en") if isinstance(value, dict) else ""
            destinations.append(f"[{label}]({url})" if real(label) else url)
    return ", ".join(destinations)


def make_llms(shared, en, fi, timeline, pages, domain):
    lines = ["# " + shared["name"], ""]
    for lang, text in (("en", en), ("fi", fi)):
        _append_language_profile(lines, lang, text)
        ordered_timeline = [item for _, item in sorted(visible_timeline_items(timeline), key=timeline_sort_key, reverse=True)]
        for event in ordered_timeline:
            _append_hackathon(lines, event, lang)
            _append_role(lines, event, lang)
        _append_site_links(lines, lang, text, pages, domain)
    for label, value in (("GitHub", shared.get("github")), ("LinkedIn", shared.get("linkedin"))):
        if real(value):
            lines.append(f"- {label}: {value}")
    named = _named_projects(timeline)
    if named:
        lines.extend(["", "## Projects"])
        for name, item in named:
            suffix = _project_destinations(item)
            lines.append(f"- {name}" + (" — " + suffix if suffix else ""))
    return "\n".join(lines) + "\n"
