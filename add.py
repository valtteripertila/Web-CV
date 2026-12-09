#!/usr/bin/env python3
"""Add timeline, Now, and changelog content without replacing existing entries."""
import argparse
import json
import re
import shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
SITE = ROOT / "site"


def ask(prompt): return input(prompt + ": ").strip()
def bilingual(prompt): return {"en": ask(prompt + " EN"), "fi": ask(prompt + " FI")}
def optional_bilingual(prompt):
    value = bilingual(prompt + " (blank to skip)")
    return value if any(text.strip() for text in value.values()) else None
def links():
    result = {}
    for key, label in (("demo", "Demo"), ("code", "Code"), ("commits", "My commits"), ("commits_other", "Other author-name commits"), ("writeup", "Write-up")):
        url = ask(label + " URL (blank to skip)")
        if not url:
            result[key] = ""
            continue
        override = bilingual(label + " link label (leave blank to use default)")
        result[key] = {"url": url, "label": override} if any(value.strip() for value in override.values()) else url
    return result
def tags(): return [v.strip() for v in ask("Tags (comma-separated)").split(",") if v.strip()]
def contribution():
    if ask("Add contribution details? (y/N)").lower() not in ("y", "yes"):
        return None
    result = {}
    for lang in ("en", "fi"):
        heading = ask(f"Contribution heading {lang.upper()}")
        items = []
        while True:
            label = ask(f"Contribution item label {lang.upper()} (blank to finish)")
            if not label:
                break
            items.append({"label": label, "text": ask(f"Contribution item text {lang.upper()}")})
        result[lang] = {"heading": heading, "items": items}
    return result

def add_entry_with_contribution(entry, relevance=None):
    value = contribution()
    if value is not None:
        entry["contribution"] = value
    add_entry(entry, relevance)
def add_entry(entry, relevance=None):
    if relevance is not None:
        entry["relevance"] = relevance
    path=CONTENT/"timeline.json"
    entries=json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    entries.insert(0,entry)
    temp=path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    temp.replace(path)

def add_role(relevance=None):
    entry={"type":"role","start":ask("Start (YYYY-MM or YYYY-MM-DD)"),"end":ask("End (YYYY-MM, YYYY-MM-DD, or blank for present)"),"employer":ask("Employer"),"role":bilingual("Role")}
    note=bilingual("Role note (blank to skip)")
    if any(value.strip() for value in note.values()):
        entry["note"]=note
    entry["points"]={"en":_lines("Achievement EN"),"fi":_lines("Achievement FI")}
    add_entry(entry,relevance)

def _lines(prompt):
    print(prompt+" (blank line to finish)"); rows=[]
    while True:
        row=input("- ").strip()
        if not row: return rows
        rows.append(row)

def add_project(relevance=None):
    entry={"type":"project","date":ask("Date (YYYY-MM or YYYY-MM-DD)"),"title":ask("Title"),"role":bilingual("Role"),"description":bilingual("Description"),"tags":tags(),"links":links(),"media":[],"learned":bilingual("What I learned (blank to skip)")}
    summary=optional_bilingual("Mobile summary")
    if summary: entry["summary"]=summary
    add_entry_with_contribution(entry,relevance)

def add_hackathon(relevance=None):
    # Optional result.short_label ({"en": ..., "fi": ...}) supplies a concise
    # hero-summary label. For separate award lines, use short_label on each
    # corresponding project.proofs row; placement words remain in result text.
    entry={"type":"hackathon","date_start":ask("Start (YYYY-MM-DD)"),"date_end":ask("End (YYYY-MM-DD or blank)") or "","event":ask("Event name"),"what":bilingual("Event and build details"),"where":bilingual("Venue"),"theme":bilingual("Theme"),"team":{"name":ask("Team name (blank to skip)"),"size":int(ask("Team size (0 if unknown)"))},"role":bilingual("My role"),"result":bilingual("Result or award (blank to skip)"),"project":{"title":ask("Project title"),"description":bilingual("Project description"),"tags":tags(),"links":links(),"media":[]},"learned":bilingual("What I learned (blank to skip)")}
    summary=optional_bilingual("Mobile summary")
    if summary: entry["summary"]=summary
    add_entry_with_contribution(entry,relevance)

def add_media():
    entries=json.loads((CONTENT/"timeline.json").read_text(encoding="utf-8"))
    candidates=[(i,e) for i,e in enumerate(entries) if e.get("type") in ("hackathon","project")]
    for number,(i,e) in enumerate(candidates,1):
        title=e.get("event") or e.get("title") or e.get("project",{}).get("title","")
        print(f"{number}. {title}")
    selection=int(ask("Entry number"))-1
    if selection<0 or selection>=len(candidates): raise ValueError("Entry number is out of range")
    idx,entry=candidates[selection]
    bucket=entry["project"] if entry["type"]=="hackathon" else entry
    source=Path(ask("Image file path")).expanduser()
    if not source.is_file(): raise ValueError("Image file does not exist")
    title=entry.get("event") or entry.get("title") or entry.get("project",{}).get("title","")
    slug=re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-") or "entry"
    dest_dir=SITE/"img"/slug; dest_dir.mkdir(parents=True,exist_ok=True)
    dest=dest_dir/source.name; suffix=2
    while dest.exists():
        dest=dest_dir/f"{source.stem}-{suffix}{source.suffix}"; suffix+=1
    shutil.copy2(source,dest)
    rel=dest.relative_to(SITE/"img").as_posix()
    item={"file":rel,"alt":bilingual("Alt text"),"caption":bilingual("Caption (blank to skip)")}
    bucket.setdefault("media",[]).append(item)
    (CONTENT/"timeline.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def add_now():
    path=CONTENT/"now.json"; data=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"updated":"","items":[]}
    rows=[]
    while True:
        en=ask("Now item EN (blank to finish)")
        if not en: break
        rows.append({"en":en,"fi":ask("Now item FI")})
    if rows: data["updated"]=date.today().isoformat(); data["items"]=rows+data.get("items",[]); path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def add_changelog():
    path=CONTENT/"changelog.json"; entries=json.loads(path.read_text(encoding="utf-8")); when=ask("Date (YYYY-MM-DD; blank for today)") or date.today().isoformat(); date.fromisoformat(when)
    entries.insert(0,{"date":when,**bilingual("Entry")}); path.write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def parse_cli_args(argv=None):
    parser=argparse.ArgumentParser(description="Add bilingual CV content")
    parser.add_argument("action",choices=("hackathon","project","role","media","now","changelog"))
    parser.add_argument("--relevance",choices=("tech","other"),help="timeline relevance (default: tech)")
    args=parser.parse_args(argv)
    if args.relevance and args.action not in ("hackathon","project","role"):
        parser.error("--relevance applies only to hackathon, project or role entries")
    return args


if __name__=="__main__":
    actions={"hackathon":add_hackathon,"project":add_project,"role":add_role,"media":add_media,"now":add_now,"changelog":add_changelog}
    arguments=parse_cli_args()
    if arguments.action in ("hackathon","project","role"):
        actions[arguments.action](relevance=arguments.relevance)
    else:
        actions[arguments.action]()
