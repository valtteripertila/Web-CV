import contextlib
import html
import html.parser
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import add
import build
from tools.media import image_dimensions
from tools import check, quality, sitebuilder


class HomeLayout(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.ids = set()
        self.hrefs = []
        self.topbar_components = []
        self.menu_links = []
        self.direct_intro = False
        self.intro_children = []
        self.challenge_details = 0

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        classes = set(data.get("class", "").split())
        if data.get("id"):
            self.ids.add(data["id"])
        if data.get("href"):
            self.hrefs.append(data["href"])
        in_topbar = any(parent_tag == "header" and "topbar" in parent_classes for parent_tag, parent_classes, _ in self.stack)
        if in_topbar and classes & {"brand", "language-switch", "theme-toggle", "menu-wrap"}:
            self.topbar_components.append((tag, next(iter(classes & {"brand", "language-switch", "theme-toggle", "menu-wrap"}))))
        if tag == "section" and "intro" in classes and self.stack and self.stack[-1][0] == "main" and self.stack[-1][2] == "main":
            self.direct_intro = True
        if any(parent_tag == "section" and "intro" in parent_classes for parent_tag, parent_classes, _ in self.stack) and classes & {"hero", "contact"}:
            self.intro_children.append((tag, next(iter(classes & {"hero", "contact"}))))
        if tag == "a" and data.get("href") and any("menu-wrap" in parent_classes for _, parent_classes, _ in self.stack):
            self.menu_links.append(data["href"])
        if tag == "details" and "challenge-details" in classes:
            self.challenge_details += 1
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, classes, data.get("id", "")))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break


class MobileFoldAudit(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.details = []
        self.secondary_details = []
        self.stack = []
        self.code_without_fold = []
        self.role_inside_fold = False
        self.role_count = 0
        self.folded_role_count = 0
        self.project_role_inside_fold = False
        self.summaries = []
        self.in_summary = 0

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        classes = set(data.get("class", "").split())
        if tag == "details":
            is_fold = bool(classes & {"mobile-fold", "fold-closed"})
            if is_fold:
                self.details.append(("mobile-fold" in classes, "open" in data, "contribution-details" in classes))
            if "fold-closed" in classes:
                self.secondary_details.append(("open" in data, classes))
            self.stack.append((tag, is_fold))
        elif tag == "summary":
            self.in_summary += 1
        elif tag == "div" and "code" in classes:
            if not any(is_fold for parent_tag, is_fold in self.stack if parent_tag == "details"):
                self.code_without_fold.append(classes)
        elif tag == "section" and "hackathon-role" in classes:
            self.role_count += 1
            if any(is_fold for parent_tag, is_fold in self.stack if parent_tag == "details"):
                self.role_inside_fold = True
                self.folded_role_count += 1
        elif tag == "p" and "project-role" in classes:
            if any(is_fold for parent_tag, is_fold in self.stack if parent_tag == "details"):
                self.project_role_inside_fold = True

    def handle_endtag(self, tag):
        if tag == "summary" and self.in_summary:
            self.in_summary -= 1
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.in_summary:
            self.summaries.append(data)


class BuildTests(unittest.TestCase):
    def test_validation_reports_missing_required_fields(self):
        errors = []
        build.validate({}, {}, {}, [], errors)
        self.assertTrue(any("shared.json: missing name" in value for value in errors))
        self.assertTrue(any("en.json: missing headline" in value for value in errors))

    def test_malformed_json_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "broken.json"
            target.write_text("{oops", encoding="utf-8")
            with patch.object(build, "CONTENT", Path(temporary)):
                errors = []
                self.assertEqual({}, build.load_object("broken.json", errors))
            self.assertTrue(errors)

    def test_placeholder_detection_reports_values(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            build.warn_placeholders({"sample.json": {"headline": "[HEADLINE]"}})
        self.assertIn("placeholder remains", output.getvalue())
        self.assertIn("Placeholder warning count: 1", output.getvalue())

    def test_content_is_html_escaped(self):
        self.assertEqual("&lt;script&gt;&quot;&amp;", sitebuilder.esc('<script>"&'))

    def test_timeline_kind_labels_are_html_escaped(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        text = dict(en, ui=dict(en["ui"], project='<img src=x onerror="alert(1)">'))
        project = {"type": "project", "date": "2025-03", "title": "Example", "role": {"en": "", "fi": ""}, "description": {"en": "", "fi": ""}, "tags": [], "links": {"demo": "", "code": "", "writeup": ""}, "media": [], "learned": {"en": "", "fi": ""}}
        output = sitebuilder.home_sections("en", {}, text, [project], text["ui"])
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", output)
        self.assertNotIn('<img src=x onerror="alert(1)">', output)

    def test_empty_links_and_optional_sections_are_omitted(self):
        self.assertEqual("", sitebuilder.link("", "Demo"))
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        text = dict(en)
        text.update({"skills": [], "education": [], "certifications": [], "languages": [], "hero": {"status": []}, "profile": {"ai_use": {"title": "", "text": ""}}})
        shared = {"email": "", "linkedin": "", "github": ""}
        output = sitebuilder.home_sections("en", shared, text, [], en["ui"])
        self.assertNotIn('id="timeline"', output)
        self.assertNotIn('id="profile"', output)
        self.assertNotIn('id="contact"', output)

    def test_certifications_render_as_verified_bilingual_profile_links(self):
        cases = (
            ("en", "AI Foundations, OpenAI Academy, issued December 2026, valid until 16 June 2027",
             "AI Fluency: Framework and foundations, Claude Academy (course completion badge), issued December 2026",
             "Verify credential:"),
            ("fi", "AI Foundations, OpenAI Academy, myönnetty joulukuussa 2026, voimassa 16. kesäkuuta 2027 asti",
             "AI Fluency: Framework and foundations, Claude Academy (kurssin suoritusmerkki), myönnetty joulukuussa 2026",
             "Tarkista todistus:"),
        )
        urls = (
            "https://oaiacademy.credential.net/07bc0ed6-a2c5-4c9b-9562-85ea7e4e315a",
            "https://academy.claude.com/verify/51982c070eb81e9dc0624cee486333c1",
        )
        for lang, first, second, aria_prefix in cases:
            with self.subTest(lang=lang):
                document = (ROOT / "site" / ("fi/" if lang == "fi" else "") / "index.html").read_text(encoding="utf-8")
                first_index = document.index(first)
                second_index = document.index(second)
                self.assertLess(first_index, second_index)
                for label, url in zip((first, second), urls):
                    escaped_label = html.escape(label, quote=True)
                    self.assertIn(f'href="{url}" rel="noopener noreferrer" aria-label="{aria_prefix} {escaped_label}"', document)
                    self.assertIn(f'>{label}</a>', document)
                self.assertNotIn("Hostingerin Decode the Noise -haaste", document[document.index("Sertifikaatit"):] if lang == "fi" else document[document.index("Certifications"):])

    def test_profile_credentials_reject_non_https_proofs(self):
        for proof in ("http://example.com/credential", "javascript:alert(1)", "//example.com/credential", "https://user:pass@example.com/credential"):
            with self.subTest(proof=proof):
                self.assertFalse(build.valid_profile_proof(proof))

    def test_language_switch_maps_equivalent_subpage(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        pages = sitebuilder.page_dirs(en, fi, False)
        value = sitebuilder.language_switch("en", "how", pages, en["ui"])
        self.assertIn('../fi/sivuston-rakenne/', value)
        self.assertIn('aria-current="true"', value)

    def test_site_menu_is_omitted_when_empty(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        self.assertEqual("", sitebuilder.site_menu("en", "home", {}, {}, en))

    def test_site_menu_omits_empty_groups_and_missing_links(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        pages = {"home": {"en": "", "fi": "fi"}, "now": {"en": "now", "fi": "fi/nyt"}}
        menu = sitebuilder.site_menu("en", "home", pages, {"github": "", "linkedin": "[PROFILE URL]"}, en)
        self.assertIn("// More", menu)
        self.assertIn("Now", menu)
        self.assertNotIn("About this site", menu)
        self.assertNotIn("GitHub", menu)
        self.assertNotIn("LinkedIn", menu)

    def test_site_menu_uses_relative_paths_for_subpages(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        pages = sitebuilder.page_dirs(en, fi, True)
        menu = sitebuilder.site_menu("fi", "how", pages, {}, fi)
        self.assertIn('href="../muutosloki/"', menu)
        self.assertIn('href="../nyt/"', menu)

    def test_brand_uses_name_without_handle_decoration(self):
        value = sitebuilder.brand_link("Valtteri Pertilä", "./")
        self.assertIn('<span class="first">Valtteri</span> <span class="last">Pertilä</span>', value)
        self.assertNotIn("@", value)
        self.assertEqual('<a class="brand" href="./"><span class="first">Single</span></a>', sitebuilder.brand_link("Single", "./"))

    def test_two_builds_are_byte_identical(self):
        env = os.environ.copy()
        env["CV_BUILD_YEAR"] = "2026"
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            for destination in (first, second):
                result = subprocess.run([sys.executable, "build.py", "--output-dir", destination], cwd=ROOT, env=env, capture_output=True, text=True)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            first_files = {path.relative_to(first).as_posix(): path.read_bytes() for path in Path(first).rglob("*") if path.is_file()}
            second_files = {path.relative_to(second).as_posix(): path.read_bytes() for path in Path(second).rglob("*") if path.is_file()}
            self.assertEqual(first_files, second_files)

    def test_add_entry_inserts_at_top_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "timeline.json"
            path.write_text(json.dumps([{"title": "existing"}]), encoding="utf-8")
            with patch.object(add, "CONTENT", Path(temporary)):
                add.add_entry({"title": "new"})
            self.assertEqual([{"title": "new"}, {"title": "existing"}], json.loads(path.read_text(encoding="utf-8")))

    def test_known_contrast_ratio(self):
        self.assertAlmostEqual(21.0, quality.contrast_ratio("#000000", "#ffffff"), places=4)

    def test_link_checker_finds_broken_file_and_fragment(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            page = root / "index.html"
            page.write_text('<a href="missing.html#target">broken</a>', encoding="utf-8")
            errors = check.link_errors(root, page)
            self.assertEqual(1, len(errors))
            self.assertIn("missing target", errors[0])

    def test_generated_page_paths_cannot_escape_output_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "escapes output directory"):
                sitebuilder.page_file(Path(temporary), "../outside")

    def test_html_language_check_uses_relative_path_parts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            (root/"fi").mkdir()
            (root/"index.html").write_text('<html lang="en"><body><h1>Home</h1></body></html>',encoding="utf-8")
            (root/"fi"/"index.html").write_text('<html lang="fi"><body><h1>Etusivu</h1></body></html>',encoding="utf-8")
            self.assertEqual([],check.html_sanity_check(root))

    def test_empty_learned_and_links_are_omitted(self):
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        project = {"type":"project","date":"2025-03","title":"Example","role":{"en":"","fi":""},"description":{"en":"One","fi":"Yksi"},"tags":[],"links":{"demo":"","code":"","writeup":""},"media":[],"learned":{"en":"","fi":""}}
        output = sitebuilder.home_sections("en", {}, en, [project], en["ui"])
        self.assertIn("Example", output)
        self.assertNotIn("<details", output)
        self.assertNotIn("project-links", output)

    def test_date_formatting_and_chronological_sort(self):
        self.assertEqual("18–20 Sep 2026", sitebuilder.display_date({"date_start":"2026-09-18","date_end":"2026-09-20"},"en"))
        self.assertEqual("18.–20.9.2026", sitebuilder.display_date({"date_start":"2026-09-18","date_end":"2026-09-20"},"fi"))
        self.assertEqual("11/2026", sitebuilder.display_date({"date":"2026-11"},"fi"))
        self.assertEqual("08/2021", sitebuilder.display_date({"date":"2021-08"},"fi"))
        self.assertEqual("Nov 2026", sitebuilder.display_date({"date":"2026-11"},"en"))
        rows=list(enumerate([{"date":"[DATE]"},{"date":"2025-01"},{"date":"2026-02"}]))
        self.assertEqual([2,1,0],[i for i,_ in sorted(rows,key=sitebuilder.timeline_sort_key,reverse=True)])

    def test_finnish_profile_groups_transliterate_to_ascii_keys(self):
        self.assertEqual("tyokalut_ja_kaytannot", sitebuilder.profile_key("Työkalut ja käytännöt"))
        self.assertEqual("data_ja_tekoaly", sitebuilder.profile_key("Data ja tekoäly"))
        self.assertEqual("a", sitebuilder.profile_key("Å"))

    def test_localized_titles_and_tags_are_backward_compatible(self):
        project={"type":"project","date":"2026-11","title":{"en":"This CV site","fi":"Tämä CV-sivusto"},"role":{"en":"","fi":""},"description":{"en":"Description","fi":"Kuvaus"},"tags":[{"en":"Accessibility","fi":"Saavutettavuus"},"Python"],"links":{"demo":"","code":"","writeup":""},"media":[],"learned":{"en":"","fi":""}}
        errors=[]
        build.validate_timeline([project],errors)
        self.assertEqual([],errors)
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        output=sitebuilder.home_sections("fi",{},fi,[project],fi["ui"])
        self.assertIn("Tämä CV-sivusto",output)
        self.assertIn("#Saavutettavuus",output)
        self.assertIn("#Python",output)
        legacy=dict(project,title="Legacy title",tags=["Legacy tag"])
        legacy_errors=[]
        build.validate_timeline([legacy],legacy_errors)
        self.assertEqual([],legacy_errors)

    def test_theme_button_labels_match_action_for_both_states_and_languages(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        script=(ROOT/"site/theme.js").read_text(encoding="utf-8")
        self.assertIn('button.setAttribute("aria-pressed", light ? "true" : "false");',script)
        self.assertIn('button.setAttribute("aria-label", light ? button.getAttribute("data-dark-aria") : button.getAttribute("data-light-aria"));',script)
        self.assertIn('button.textContent = light ? button.getAttribute("data-dark-label") : button.getAttribute("data-light-label");',script)
        for lang,text,path in (("en",en,ROOT/"site/index.html"),("fi",fi,ROOT/"site/fi/index.html")):
            with self.subTest(lang=lang):
                self.assertIn(text["ui"]["themeLabelLight"], text["ui"]["themeToLight"])
                self.assertIn(text["ui"]["themeLabelDark"], text["ui"]["themeToDark"])
                document=path.read_text(encoding="utf-8")
                self.assertIn(f'data-light-label="{text["ui"]["themeLabelLight"]}"',document)
                self.assertIn(f'data-dark-label="{text["ui"]["themeLabelDark"]}"',document)
                self.assertIn(f'data-light-aria="{text["ui"]["themeToLight"]}"',document)
                self.assertIn(f'data-dark-aria="{text["ui"]["themeToDark"]}"',document)
                for state,pressed,visible,action in (("dark","false","themeLabelLight","themeToLight"),("light","true","themeLabelDark","themeToDark")):
                    with self.subTest(theme=state):
                        self.assertEqual("true" if state=="light" else "false",pressed)
                        self.assertIn(text["ui"][visible],document)
                        self.assertIn(text["ui"][action],document)
    def test_changelog_uses_its_own_page_intro_and_how_page_is_unchanged(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        for lang,text,changelog_path,how_path in (("en",en,ROOT/"site/changelog/index.html",ROOT/"site/how-this-site-is-built/index.html"),("fi",fi,ROOT/"site/fi/muutosloki/index.html",ROOT/"site/fi/sivuston-rakenne/index.html")):
            with self.subTest(lang=lang):
                changelog=changelog_path.read_text(encoding="utf-8")
                how=how_path.read_text(encoding="utf-8")
                self.assertIn(f'<p class=page-intro>{text["ui"]["changelogIntro"]}</p>',changelog)
                self.assertEqual(1,changelog.count(text["ui"]["changelogIntro"]))
                self.assertIn(text["ui"]["pageIntro"],how)

    def test_recent_cleanup_changelog_entries_are_bilingual_and_newest_first(self):
        entries = json.loads((ROOT / "content/changelog.json").read_text(encoding="utf-8"))[:4]
        self.assertEqual(["2026-12-21"] * 4, [item["date"] for item in entries])
        self.assertEqual([
            "Updated the headline, location, descriptions and skill labels, and regenerated the social preview images.",
            "Cleaned up wording and names across the CV, including results, role titles and terms.",
            "Grouped the earlier short jobs into one Earlier work experience block.",
            "Unified the AI-use statement and cleared unverified Lighthouse results.",
        ], [item["en"] for item in entries])
        self.assertEqual([
            "Päivitettiin otsikot, sijainnit, kuvaukset ja taitojen nimet sekä luotiin sosiaalisen median esikatselukuvat uudelleen.",
            "Selkeytettiin ansioluettelon sanamuotoja ja nimityksiä, kuten tuloksia, roolinimikkeitä ja termejä.",
            "Koottiin aiemmat lyhyet työsuhteet yhdeksi Aiempi työkokemus -osioksi.",
            "Yhtenäistettiin tekoälyn käyttöä koskeva lausunto ja tyhjennettiin vahvistamattomat Lighthouse-tulokset.",
        ], [item["fi"] for item in entries])
    def test_seo_description_length_and_outputs_match_localized_content(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        self.assertTrue(150 <= len(en["ui"]["meta_description"]) <= 160)
        self.assertTrue(150 <= len(fi["ui"]["meta_description"]) <= 160)
        self.assertEqual("Valtteri Pertilä – Computer Science student, web and AI", en["ui"]["meta_title"])
        self.assertEqual("Valtteri Pertilä – Tietotekniikan opiskelija", fi["ui"]["meta_title"])
        self.assertLessEqual(len(en["ui"]["meta_title"]), 65)
        self.assertLessEqual(len(fi["ui"]["meta_title"]), 65)
        self.assertEqual([],check.seo_description_check())
        self.assertEqual([],check.og_lock_check())
        for lang, page in (("en", ROOT / "site/index.html"), ("fi", ROOT / "site/fi/index.html")):
            data = en if lang == "en" else fi
            availability = next(row["value"] for row in data["hero"]["status"] if row["key"] == "availability")
            document = page.read_text(encoding="utf-8")
            self.assertIn(data["headline"], html.unescape(document))
            self.assertIn(f'<title>{html.escape(data["ui"]["meta_title"], quote=True)}</title>', document)
            description = data["ui"]["meta_description"]
            self.assertIn(f'<meta name="description" content="{html.escape(description, quote=True)}">', document)
            self.assertIn(f'<meta property="og:description" content="{html.escape(description, quote=True)}">', document)
            match = re.search(r'<script type="application/ld\+json">(.*?)</script>', document, re.DOTALL)
            self.assertIsNotNone(match)
            graph = json.loads(match.group(1))["@graph"]
            person = next(row for row in graph if row.get("@type") == "Person")
            self.assertEqual(data["headline"], person["jobTitle"])
            self.assertEqual(availability, person["description"])
            llms = (ROOT / "site/llms.txt").read_text(encoding="utf-8")
            self.assertIn(data["headline"], llms)
            self.assertIn(availability, llms)
            self.assertNotIn("building with Python", document)
            self.assertNotIn("Python, web and AI", document)

    def test_hero_results_are_list_items_without_inter_item_separators(self):
        for lang in ("en", "fi"):
            text = json.loads((ROOT / f"content/{lang}.json").read_text(encoding="utf-8"))
            timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
            rendered = sitebuilder.home_sections(lang, {}, text, timeline, text["ui"])
            match = re.search(r'<ul class="hero-results">(.*?)</ul>', rendered, re.DOTALL)
            self.assertIsNotNone(match)
            items = match.group(1)
            self.assertEqual(3, items.count('<li class="hero-result">'))
            self.assertNotIn(" · ", items)
            self.assertNotIn('aria-hidden="true"> · ', items)
            for expected in (("Oxylabs: Best agentic use case", "Hostinger: Decode the Noise", "IBM: Best Use of IBM Bob (AaltoAI)") if lang == "en" else ("Oxylabs: paras agenttinen käyttötapaus", "Hostinger: Decode the Noise", "IBM: Best Use of IBM Bob (AaltoAI)")):
                self.assertIn(expected, items)

            junction = re.search(r'<article id="junction-2026".*?</article>', rendered, re.DOTALL).group(0)
            self.assertNotIn(" · ", re.search(r'<p class="project-team">.*?</p>', junction).group(0))
            self.assertIn("<span>Team:", junction if lang == "en" else junction.replace("Tiimi:", "Team:"))
            printed = sitebuilder.print_body(lang, {}, text, timeline)
            for link_list in re.findall(r'<div class="print-links">(.*?)</div>', printed, re.DOTALL):
                self.assertNotIn(" · ", link_list)

    def test_print_cv_routes_include_localized_noindex_content_and_menu_links(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        pages=sitebuilder.page_dirs(en,fi,False)
        self.assertEqual({"en":"cv-print","fi":"fi/cv-print"},pages["print"])
        self.assertEqual([],check.print_cv_check())
        for path,label in ((ROOT/"site/cv-print/index.html","Print / PDF version"),(ROOT/"site/fi/cv-print/index.html","Tulostettava / PDF-versio")):
            doc=path.read_text(encoding="utf-8")
            self.assertIn('<meta name="robots" content="noindex">',doc)
            self.assertIn(label,doc)
            self.assertIn('size: A4', (ROOT/"site/style.css").read_text(encoding="utf-8"))

    def test_print_skills_groups_stay_unbroken_and_render_one_item_per_group(self):
        css=(ROOT/"site/style.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.cv-print \.print-skills\s*\{\s*columns:\s*1;\s*\}")
        self.assertRegex(css, r"\.cv-print \.print-skills li\s*\{\s*break-inside:\s*avoid;\s*\}")
        for lang, page in (
            ("en", ROOT/"site/cv-print/index.html"),
            ("fi", ROOT/"site/fi/cv-print/index.html"),
        ):
            with self.subTest(lang=lang):
                data=json.loads((ROOT/f"content/{lang}.json").read_text(encoding="utf-8"))
                document=page.read_text(encoding="utf-8")
                skills=re.search(r'<ul class="print-skills">(.*?)</ul>', document, re.DOTALL)
                self.assertIsNotNone(skills)
                expected=sum(
                    any((item.get("label", "") if isinstance(item, dict) else item).strip()
                        for item in group.get("items", []))
                    for group in data.get("skills", [])
                )
                self.assertEqual(expected, len(re.findall(r"<li(?:\s[^>]*)?>", skills.group(1))))

    def test_skill_labels_match_in_home_print_llms_and_json_ld(self):
        expected = {
            "en": [
                "Python (basics; high school)",
                "Scala (university)",
                "TypeScript / JavaScript (with AI coding agents)",
                "HTML / CSS (with AI coding agents)",
            ],
            "fi": [
                "Python (perusteet; lukio)",
                "Scala (yliopisto)",
                "TypeScript / JavaScript (tekoälykoodausagenttien avulla)",
                "HTML / CSS (tekoälykoodausagenttien avulla)",
            ],
        }
        llms = (ROOT / "site/llms.txt").read_text(encoding="utf-8")
        for lang in ("en", "fi"):
            with self.subTest(lang=lang):
                home_path = ROOT / ("site/index.html" if lang == "en" else "site/fi/index.html")
                print_path = ROOT / ("site/cv-print/index.html" if lang == "en" else "site/fi/cv-print/index.html")
                home = home_path.read_text(encoding="utf-8")
                printed = print_path.read_text(encoding="utf-8")
                doc = html.unescape(home)
                for label in expected[lang]:
                    self.assertIn(label, doc)
                    self.assertIn(label, printed)
                    self.assertIn(label, llms)
                python_label = expected[lang][0]
                proof_phrase = "See proof for" if lang == "en" else "Katso näyttö taidosta"
                self.assertNotIn(f'href="#junction-2026" aria-label="{proof_phrase} {python_label}"', doc)
                match = re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.DOTALL)
                self.assertIsNotNone(match)
                graph = json.loads(match.group(1))["@graph"]
                person = next(row for row in graph if row.get("@type") == "Person")
                for label in expected[lang]:
                    self.assertIn(label, person["knowsAbout"])

    def test_hero_email_cta_has_encoded_localized_subject_and_social_links(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        shared=json.loads((ROOT/"content/shared.json").read_text(encoding="utf-8"))
        en_html=sitebuilder.home_sections("en",shared,en,[],en["ui"])
        fi_html=sitebuilder.home_sections("fi",shared,fi,[],fi["ui"])
        self.assertIn('mailto:'+shared["email"]+'?subject=Summer%20job%20%2F%20internship%20enquiry',en_html)
        self.assertIn('>Email me</a>',en_html)
        self.assertIn('subject=Kes%C3%A4ty%C3%B6%20%2F%20harjoittelu',fi_html)
        self.assertIn('>Lähetä sähköpostia</a>',fi_html)
        self.assertIn('href="'+shared["github"]+'"',en_html)
        self.assertIn('href="'+shared["linkedin"]+'"',en_html)

    def test_built_home_layout_contracts_for_both_languages(self):
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        key_pattern = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b(?!\.[A-Za-z0-9]+\b)")
        for lang, page in (("en", ROOT / "site/index.html"), ("fi", ROOT / "site/fi/index.html")):
            with self.subTest(lang=lang):
                document = page.read_text(encoding="utf-8")
                parser = HomeLayout()
                parser.feed(document)
                self.assertTrue(parser.direct_intro)
                self.assertEqual([("div", "hero"), ("div", "contact")], parser.intro_children)
                intro_at = document.index('<section class="intro">')
                timeline_at = document.index('<section id="timeline">')
                self.assertLess(intro_at, timeline_at)
                self.assertEqual([("a", "brand"), ("nav", "language-switch"), ("button", "theme-toggle"), ("details", "menu-wrap")], parser.topbar_components)
                self.assertEqual(5, len(parser.menu_links))
                visible = check.VisibleText()
                visible.feed(document)
                self.assertEqual([], key_pattern.findall(" ".join(visible.parts)))
                targets = [href[1:] for href in parser.hrefs if href.startswith("#lightbox-")]
                self.assertTrue(targets)
                self.assertTrue(set(targets).issubset(parser.ids))
                challenge_entries = [item for item in timeline if item.get("type") == "hackathon" and any(challenge.get("description", {}).get(lang) for challenge in item.get("challenges", []))]
                self.assertEqual(len(challenge_entries), parser.challenge_details)
                for item in challenge_entries:
                    article = re.search(rf'<article id="{re.escape(item["id"])}".*?</article>', document, re.DOTALL)
                    self.assertIsNotNone(article)
                    self.assertIn('class="fold-closed challenge-details" open', article.group(0))
                    challenge_fold = re.search(r'<details class="fold-closed challenge-details" open>(.*?)</details>', article.group(0), re.DOTALL)
                    self.assertIsNotNone(challenge_fold)
                    self.assertNotIn("<details", challenge_fold.group(1))
                    self.assertIn('<div class="code challenge-code">', challenge_fold.group(1))
                self.assertEqual(0, sitebuilder.count_external_resources(document))

    def test_evidence_skills_link_to_existing_timeline_anchors_with_localized_aria(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        timeline=json.loads((ROOT/"content/timeline.json").read_text(encoding="utf-8"))
        en_html=sitebuilder.home_sections("en",{},en,timeline,en["ui"])
        fi_html=sitebuilder.home_sections("fi",{},fi,timeline,fi["ui"])
        self.assertIn("Python (basics; high school)", en_html)
        self.assertNotIn('href="#junction-2026" aria-label="See proof for Python (basics; high school)"', en_html)
        self.assertIn('href="#junction-2026" aria-label="See proof for TypeScript / JavaScript (with AI coding agents)"', en_html)
        self.assertIn('href="#junction-2026" aria-label="Katso näyttö taidosta TypeScript / JavaScript (tekoälykoodausagenttien avulla)"', fi_html)
        self.assertIn('href="#trace" aria-label="Katso näyttö taidosta Aineistojen valmistelu"',fi_html)
        self.assertIn('href="#forward-forever" aria-label="See proof for Power Platform"',en_html)
        self.assertIn('id="junction-2026"',en_html)

    def test_trace_title_and_subtitle_render_without_changing_contribution(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        timeline=json.loads((ROOT/"content/timeline.json").read_text(encoding="utf-8"))
        trace=next(item for item in timeline if item.get("event","").startswith("AaltoAI"))
        errors=[]; build.validate_timeline([trace],errors)
        self.assertEqual([],errors)
        en_html=sitebuilder.home_sections("en",{},en,[trace],en["ui"])
        fi_html=sitebuilder.home_sections("fi",{},fi,[trace],fi["ui"])
        self.assertIn("<h4>tRACE</h4><p class=\"project-team\"><span>Team: 5 people</span></p><p class=\"project-subtitle\">AI-powered continuous behavioral biometrics</p>",en_html)
        self.assertIn("<h4>tRACE</h4><p class=\"project-team\"><span>Tiimi: 5 henkilöä</span></p><p class=\"project-subtitle\">Tekoälypohjainen jatkuvan käyttäytymisbiometrian järjestelmä</p>",fi_html)
        self.assertIn("This is a prototype, not validated.",html.unescape(en_html))
        self.assertIn("Prototyyppiä ei ole validoitu.",html.unescape(fi_html))
        self.assertIn(trace["project"]["media"][0]["caption"]["en"], html.unescape(en_html))
        self.assertIn(trace["project"]["media"][0]["caption"]["fi"], html.unescape(fi_html))
        self.assertNotIn("working decision layer", html.unescape(en_html))
        self.assertNotIn("toimiva mutta validoimaton päätöksentekokerros", html.unescape(fi_html))
        self.assertNotIn("10,000",en_html + fi_html)
        en_print=sitebuilder.print_body("en",{},en,[trace])
        fi_print=sitebuilder.print_body("fi",{},fi,[trace])
        self.assertIn("AI-powered continuous behavioral biometrics prototype. Not validated.",html.unescape(en_print))
        self.assertIn("Tekoälypohjainen jatkuvan käyttäytymisbiometriikan prototyyppi. Ei validoitu.",html.unescape(fi_print))
        self.assertNotIn("10 000",html.unescape(fi_print))
        self.assertIn("Chose training datasets to fit the team's use case: reviewed public datasets and analyzed the most promising ones.",html.unescape(en_html))
        self.assertNotIn("I built the model",en_html)

    def test_junction_challenges_render_bilingually_in_a_code_panel(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        timeline=json.loads((ROOT/"content/timeline.json").read_text(encoding="utf-8"))
        junction=next(item for item in timeline if item.get("event")=="Junction 2026")
        errors=[]; build.validate_timeline([junction],errors)
        self.assertEqual([],errors)
        en_html=sitebuilder.home_sections("en",{},en,[junction],en["ui"])
        fi_html=sitebuilder.home_sections("fi",{},fi,[junction],fi["ui"])
        self.assertIn('class="code challenge-code"',en_html)
        self.assertIn("Oxylabs Web API challenge, Best agentic use case – Winner",html.unescape(en_html))
        self.assertIn("Hostinger Decode the Noise challenge – 3rd place",html.unescape(en_html))
        self.assertIn("Oxylabs Web API -haaste, paras agenttinen käyttötapaus – Voittaja",html.unescape(fi_html))
        self.assertIn("Hostinger Decode the Noise -haaste – 3. sija",html.unescape(fi_html))
        self.assertIn("Endpoints used", html.unescape(en_html))
        self.assertIn("Käytetyt rajapinnat", html.unescape(fi_html))
        self.assertNotIn("In the source code, Oxylabs Web API", html.unescape(en_html))
        self.assertNotIn("Lähdekoodissa Oxylabs Web API", html.unescape(fi_html))
        self.assertNotIn("main track",en_html.lower())
        self.assertNotIn("tech track",en_html.lower())
        self.assertNotIn("serp",en_html.lower())

    def test_hackathon_proof_paths_are_local_existing_files_and_render_safely(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        shared=json.loads((ROOT/"content/shared.json").read_text(encoding="utf-8"))
        timeline=json.loads((ROOT/"content/timeline.json").read_text(encoding="utf-8"))
        junction=next(item for item in timeline if item.get("event")=="Junction 2026")

        errors=[]
        build.validate_timeline([junction],errors,ROOT/"site")
        self.assertEqual([],errors)
        proof_files=[proof["file"] for proof in junction["project"]["proofs"]]
        for lang,text,home_prefix,print_prefix in (
            ("en",en,"","../"),
            ("fi",fi,"../","../../"),
        ):
            with self.subTest(lang=lang):
                home=sitebuilder.home_sections(lang,shared,text,[junction],text["ui"])
                printed=sitebuilder.print_body(lang,shared,text,[junction])
                for filename in proof_files:
                    self.assertIn(f'class="result-proof" href="{home_prefix}{filename}"',home)
                    self.assertIn(f'href="{print_prefix}{filename}"',printed)

        invalid_paths=(
            "",
            None,
            "javascript:alert(1)",
            "https://example.com/award.pdf",
            "/proofs/award.pdf",
            "//example.com/award.pdf",
            "../outside.pdf",
            "proofs/missing.pdf",
            "proofs/award.pdf?download=1",
            "proofs/award.pdf#certificate",
            r"proofs\award.pdf",
        )
        for filename in invalid_paths:
            with self.subTest(filename=filename):
                invalid=json.loads(json.dumps(junction))
                invalid["project"]["proofs"][0]["file"]=filename
                errors=[]
                build.validate_timeline([invalid],errors,ROOT/"site")
                field="timeline.json entry 1 field project.proofs[0].file"
                self.assertTrue(any(field in error for error in errors),errors)

    def test_contribution_ai_statement_junction_facts_and_team_context_render(self):
        contribution_summaries = {
            "en": "Contribution: 20 of 205 commits",
            "fi": "Panokseni: 20 tiimin 205 commitista",
        }
        ai_titles = {"en": "Working with AI", "fi": "Tekoälyn käyttö"}
        localized = {lang: json.loads((ROOT / f"content/{lang}.json").read_text(encoding="utf-8")) for lang in ("en", "fi")}
        for lang, home_path, print_path in (
            ("en", ROOT / "site/index.html", ROOT / "site/cv-print/index.html"),
            ("fi", ROOT / "site/fi/index.html", ROOT / "site/fi/cv-print/index.html"),
        ):
            with self.subTest(lang=lang):
                home = home_path.read_text(encoding="utf-8")
                junction_match = re.search(r'<article id="junction-2026".*?</article>', home, re.DOTALL)
                self.assertIsNotNone(junction_match)
                junction = junction_match.group(0)
                details = re.findall(r'<details class="fold-closed contribution-details" open>.*?</details>', junction, re.DOTALL)
                self.assertEqual(1, len(details))
                self.assertIn(f'<summary>{contribution_summaries[lang]}</summary>', details[0])
                self.assertEqual(1, html.unescape(details[0]).count(contribution_summaries[lang]))
                self.assertEqual(5, details[0].count('<div class="code-line">'))
                self.assertIn('rel="noopener noreferrer">' + ("all my commits (20)" if lang == "en" else "kaikki commitini (20)") + "</a>", junction)
                self.assertEqual(1, html.unescape(junction).count('href="https://github.com/search?q=repo%3AJustinasLa%2Fgemini-4-braincells+merge%3Afalse+author-name%3AValtteri+author-date%3A2026-11-13..2026-11-15&type=commits"'))
                self.assertNotIn("commits under another name", junction)
                search_note = ("Includes commits under a second author name." if lang == "en" else "Sisältää commitit, jotka näkyvät toisella tekijänimellä.")
                self.assertIn(search_note, html.unescape(junction))
                self.assertLessEqual(len(search_note), 60)
                self.assertNotIn("GitHub's account filter", html.unescape(junction))
                self.assertNotIn("GitHubin tilisuodatin", html.unescape(junction))
                count_sentence = ("Authored 20 of the team's 205 commits on 13–14 November 2026." if lang == "en" else "Tein 20 tiimin 205 commitista 13.–14.11.2026.")
                self.assertIn(count_sentence, html.unescape(details[0]))
                self.assertEqual(1, html.unescape(details[0]).count(count_sentence))
                self.assertNotIn("<h4>My role</h4>" if lang == "en" else "<h4>Roolini</h4>", junction)
                self.assertIn('class="profile-card profile-ai"', home)
                self.assertIn(f'<h3>{ai_titles[lang]}</h3>', home)
                ai_text = localized[lang]["profile"]["ai_use"]["text"]
                printed = print_path.read_text(encoding="utf-8")
                print_count_sentence = ("Authored 20 of the team's 205 commits on 13–14 November 2026." if lang == "en" else "Tein 20 tiimin 205 commitista 13.–14.11.2026.")
                self.assertIn(print_count_sentence, html.unescape(printed))
                self.assertEqual(1, html.unescape(printed).count(print_count_sentence))
                self.assertNotIn("under a second author name", html.unescape(printed))
                self.assertIn("all my commits (20)" if lang == "en" else "kaikki commitini (20)", printed)
                self.assertNotIn("commits under another name", printed)
                self.assertIn(ai_text, home)
                print_ai = localized[lang]["ui"]["printAiStatement"]
                self.assertIn(f'<section class="print-section" id="print-profile"><h2>{ai_titles[lang]}</h2><p>{html.escape(print_ai, quote=True)}</p></section>', printed)
                self.assertNotIn("second AI agent cross-checks", printed)
                self.assertNotIn("toinen tekoälyagentti ristiintarkistaa", printed)
                self.assertNotEqual(ai_text, print_ai)
                self.assertNotIn("contribution-details", printed)
                self.assertIn("Hype Areena, Espoo", home)
                self.assertIn("Hype Areena, Espoo", printed)
                self.assertLess(printed.index('id="print-projects"'), printed.index('id="print-experience"'))
                self.assertLess(printed.index('id="print-experience"'), printed.index('id="print-education"'))
                printed_text = html.unescape(printed)
                if lang == "en":
                    self.assertIn("Summer worker</strong> <span>Forward Forever</span> <span>Aug 2021</span>", printed_text)
                    self.assertIn("Built a mobile application with Microsoft Power Platform to track work hours and activity.", printed_text)
                    self.assertIn("Kali Majapahit instructor, junior class</strong> <span>Art Zenter Academy</span> <span>Jan 2024 – present</span>", printed_text)
                else:
                    self.assertIn("Kesätyöntekijä</strong> <span>Forward Forever</span> <span>08/2021</span>", printed_text)
                    self.assertIn("Rakensin mobiilisovelluksen Microsoft Power Platformilla työtuntien ja toiminnan seurantaan.", printed_text)
                    self.assertIn("Kali Majapahit -ohjaaja, junioriryhmä</strong> <span>Art Zenter Academy</span> <span>tammikuu 2024 – nyt</span>", printed_text)
                self.assertLess(printed.index('id="print-skills"'), printed.index('id="print-profile"'))
                self.assertNotIn("Hybridiarena", home + printed)
                self.assertEqual(0, sitebuilder.count_external_resources(home))
                self.assertIn("/scrape", junction)
                self.assertIn("Endpoints used" if lang == "en" else "Käytetyt rajapinnat", junction)
        llms = (ROOT / "site/llms.txt").read_text(encoding="utf-8")
        self.assertIn("Hype Areena, Espoo", llms)
        self.assertIn("48-hour hackathon.", llms)
        self.assertIn("48 tunnin hackathon.", llms)
        self.assertNotIn("More than 2,000 participants", llms)
        self.assertNotIn("100,000 in prizes", llms)
        for lang in ("en", "fi"):
            self.assertIn(localized[lang]["profile"]["ai_use"]["text"], llms)
            self.assertNotIn("second AI agent cross-checks", localized[lang]["profile"]["ai_use"]["text"])
            self.assertNotIn("toinen tekoälyagentti ristiintarkistaa", localized[lang]["profile"]["ai_use"]["text"])
            how_slug = localized[lang]["slugs"]["how"]
            how_page = (ROOT / "site" / how_slug / "index.html").read_text(encoding="utf-8") if lang == "en" else (ROOT / "site" / "fi" / how_slug / "index.html").read_text(encoding="utf-8")
            self.assertIn(localized[lang]["profile"]["ai_use"]["text"], html.unescape(how_page))
            self.assertNotIn("second AI agent cross-checks", how_page)
            self.assertNotIn("toinen tekoälyagentti ristiintarkistaa", how_page)
        self.assertIn("Scala (university)", llms)
        self.assertIn("Python (basics; high school)", llms)
        self.assertIn("Scala (yliopisto)", llms)
        self.assertIn("Python (perusteet; lukio)", llms)
        self.assertNotIn("Hybridiarena", llms)
        for page in (ROOT / "site/index.html", ROOT / "site/fi/index.html", ROOT / "site/cv-print/index.html", ROOT / "site/fi/cv-print/index.html"):
            rendered = page.read_text(encoding="utf-8")
            self.assertNotIn("Hybridiarena", rendered)
            if "Junction 2026" in rendered:
                self.assertIn("Hype Areena, Espoo", rendered)
        self.assertEqual([], check.visible_underscore_key_check())
        self.assertEqual([], check.english_spelling_check())
        self.assertEqual([], check.external_resource_check())

    def test_contribution_commit_totals_require_nonnegative_integers_and_order(self):
        localized = {
            "en": {"heading": "Contribution", "items": []},
            "fi": {"heading": "Panokseni", "items": []},
        }
        for counts, expected_issue in (
            ({"mine": 20, "total": 205}, None),
            ({"mine": True, "total": 205}, "mine: must be a non-negative integer"),
            ({"mine": 206, "total": 205}, "mine: cannot exceed total"),
            ({"mine": 20, "total": -1}, "total: must be a non-negative integer"),
        ):
            with self.subTest(counts=counts):
                errors = []
                build.validate_contribution({**localized, "commits": counts}, 1, errors)
                if expected_issue is None:
                    self.assertEqual([], errors)
                else:
                    self.assertTrue(any(expected_issue in error for error in errors))

    def test_points_use_periods_and_updated_skill_terms_render_without_power_bi(self):
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        for entry in timeline:
            for lang, points in entry.get("points", {}).items():
                for point in points:
                    self.assertTrue(point.endswith("."), f"{entry.get('id', entry.get('employer'))} {lang}: {point}")
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        self.assertEqual("Tools and practices", en["skills"][1]["group"])
        self.assertEqual("Työkalut ja käytännöt", fi["skills"][1]["group"])
        self.assertEqual("AI coding agents (Codex, Copilot)", en["skills"][1]["items"][4]["label"])
        self.assertEqual("Tekoälykoodausagentit (Codex, Copilot)", fi["skills"][1]["items"][4]["label"])
        self.assertEqual("LLM and vision-language model APIs", en["skills"][2]["items"][0]["label"])
        self.assertEqual("LLM- ja kuva-kielimallien rajapinnat", fi["skills"][2]["items"][0]["label"])
        self.assertEqual("Aineistojen valmistelu", fi["skills"][2]["items"][1]["label"])
        self.assertEqual("Python (basics; high school)", en["skills"][0]["items"][0])
        self.assertEqual("Python (perusteet; lukio)", fi["skills"][0]["items"][0])
        fi_text = json.dumps(fi, ensure_ascii=False) + json.dumps(timeline, ensure_ascii=False)
        self.assertNotIn("näkö-kielimalli", fi_text)
        self.assertNotIn("näkökielimalli", fi_text)
        self.assertNotIn("datasetti", fi_text.lower())
        isonen = next(item for item in timeline if item.get("employer") == "Espoo Cathedral Parish")
        self.assertEqual("Confirmation camp assistant, Isonen (summer job)", isonen["role"]["en"])
        self.assertEqual("Rippileirin isonen (kesätyö)", isonen["role"]["fi"])
        self.assertIn("confirmation camp assistant, Isonen", isonen["compact_text"]["en"])
        self.assertIn("rippileirin isonen", isonen["compact_text"]["fi"])
        for lang, home, printed in (("en", ROOT / "site/index.html", ROOT / "site/cv-print/index.html"), ("fi", ROOT / "site/fi/index.html", ROOT / "site/fi/cv-print/index.html")):
            self.assertNotIn("Power BI", home.read_text(encoding="utf-8"))
            self.assertNotIn("Power BI", printed.read_text(encoding="utf-8"))
            self.assertNotIn("Power BI", (ROOT / "site/llms.txt").read_text(encoding="utf-8"))

    def test_print_bullets_and_project_descriptions_end_with_full_stops(self):
        for path in (ROOT / "site/cv-print/index.html", ROOT / "site/fi/cv-print/index.html"):
            with self.subTest(path=path):
                printed = path.read_text(encoding="utf-8")
                bullets = re.findall(r"<li(?:\s[^>]*)?>(.*?)</li>", printed, re.DOTALL)
                self.assertTrue(bullets)
                for bullet in bullets:
                    text = html.unescape(re.sub(r"<[^>]+>", "", bullet)).strip()
                    self.assertTrue(text.endswith("."), f"Print bullet lacks a full stop: {text}")
                projects = re.findall(r'<article class="print-project">(.*?)</article>', printed, re.DOTALL)
                for project in projects:
                    descriptions = re.findall(r"<p>(.*?)</p>", project, re.DOTALL)
                    for description in descriptions:
                        text = html.unescape(re.sub(r"<[^>]+>", "", description)).strip()
                        self.assertTrue(text.endswith("."), f"Print project description lacks a full stop: {text}")

    def test_exact_content_rewrite_rendered_in_site_print_and_llms(self):
        languages = {lang: json.loads((ROOT / f"content/{lang}.json").read_text(encoding="utf-8")) for lang in ("en", "fi")}
        exact = {
            "en": {
                "junction": [
                    "Directed AI coding agents (Copilot, Codex) to build the mobile experience and did most of the mobile integration, including a direct input route for the judges, touch targets and layout fixes.",
                    "Built the media evidence pipeline with a Nemotron vision-language model client and a background worker, plus tests.",
                    "Built the evidence dashboard and fixed the matching of a Bluesky post to a monitored cluster.",
                ],
                "trace": [
                    "Chose training datasets to fit the team's use case: reviewed public datasets and analyzed the most promising ones.",
                    "Cleaned the data by removing outliers and unusable records, then added the mouse-movement and keystroke datasets to the team repository.",
                ],
                "forward": "Built a mobile application with Microsoft Power Platform to track work hours and activity.",
            },
            "fi": {
                "junction": [
                    "Ohjasin tekoälykoodausagentteja (Copilot, Codex) rakentamaan mobiilikokemuksen ja tein suurimman osan mobiili-integraatiosta, mukaan lukien tuomareiden suoran syöttöreitin, kosketuskohteet ja asettelukorjaukset.",
                    "Rakensin mediatodisteiden käsittelyputken Nemotron-kuva-kielimalliasiakkaalla ja taustatyöprosessilla sekä kirjoitin testit.",
                    "Rakensin todistenäkymän ja korjasin Bluesky-julkaisun yhdistämisen valvottuun klusteriin.",
                ],
                "trace": [
                    "Valitsin koulutusaineistot tiimin käyttötarkoitukseen sopiviksi: kävin läpi julkisia aineistoja ja analysoin lupaavimmat.",
                    "Puhdistin datan poistamalla poikkeavat arvot ja käyttökelvottomat tietueet ja lisäsin sitten hiiren liike- ja näppäilyaineistot tiimin repositorioon.",
                ],
                "forward": "Rakensin mobiilisovelluksen Microsoft Power Platformilla työtuntien ja toiminnan seurantaan.",
            },
        }
        for lang in ("en", "fi"):
            with self.subTest(lang=lang):
                data = json.loads((ROOT / f"content/{lang}.json").read_text(encoding="utf-8"))
                home = (ROOT / ("site/index.html" if lang == "en" else "site/fi/index.html")).read_text(encoding="utf-8")
                printed = (ROOT / ("site/cv-print/index.html" if lang == "en" else "site/fi/cv-print/index.html")).read_text(encoding="utf-8")
                for phrase in exact[lang]["junction"]:
                    self.assertNotIn(phrase, html.unescape(home))
                    self.assertIn(phrase, html.unescape(printed))
                    self.assertIn(phrase, (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
                for phrase in exact[lang]["trace"]:
                    self.assertIn(phrase, html.unescape(home))
                    self.assertIn(phrase, html.unescape(printed))
                    self.assertIn(phrase, (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
                self.assertIn(exact[lang]["forward"], html.unescape(home))
                self.assertIn(exact[lang]["forward"], (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
                self.assertIn("Summer worker</strong> <span>Forward Forever</span> <span>Aug 2021</span>" if lang == "en" else "Kesätyöntekijä</strong> <span>Forward Forever</span> <span>08/2021</span>", html.unescape(printed))
                self.assertIn("Python (basics; high school)" if lang == "en" else "Python (perusteet; lukio)", home + printed)
                self.assertIn("Scala (university)" if lang == "en" else "Scala (yliopisto)", home + printed)
                intro = "Based in Espoo, Finland. Looking for a summer 2027 job or internship in software development." if lang == "en" else "Sijainti: Espoo. Haussa: kesän 2027 työ- tai harjoittelupaikka ohjelmistokehityksessä."
                self.assertIn(intro, html.unescape(home))
                self.assertIn(intro, (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
                availability = "Available 26 Apr – 5 Sep 2027 · open to part time during and after" if lang == "en" else "Vapaana 26.4.–5.9.2027 · avoin osa-aikatyölle sen aikana ja jälkeen"
                self.assertIn(availability, html.unescape(printed))
                self.assertIn(availability, (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
                self.assertIn(f'<meta name="description" content="{html.escape(data["ui"]["meta_description"], quote=True)}">', html.unescape(home))
                self.assertNotIn("Learned Power BI", home + printed)
                self.assertNotIn("Opettelin Power BI:n perusteita", home + printed)

    def test_add_contribution_collects_bilingual_heading_and_items(self):
        answers = ["yes", "EN heading", "Pipeline", "Built it", "", "FI heading", "Putki", "Rakensin sen", ""]
        with patch.object(add, "ask", side_effect=answers):
            value = add.contribution()
        self.assertEqual({"heading": "EN heading", "items": [{"label": "Pipeline", "text": "Built it"}]}, value["en"])
        self.assertEqual({"heading": "FI heading", "items": [{"label": "Putki", "text": "Rakensin sen"}]}, value["fi"])

    def test_localized_link_labels_render_on_home_print_and_llms(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        shared=json.loads((ROOT/"content/shared.json").read_text(encoding="utf-8"))
        project={"type":"project","date":"2026-11","title":{"en":"This CV site","fi":"Tämä CV-sivusto"},"role":{"en":"","fi":""},"description":{"en":"Description","fi":"Kuvaus"},"tags":[],"links":{"demo":{"url":"https://example.com/live","label":{"en":"live site","fi":"sivusto verkossa"}},"code":"","writeup":""},"media":[],"learned":{"en":"","fi":""}}
        errors=[]
        build.validate_timeline([project],errors)
        self.assertEqual([],errors)
        for lang,text,label in (("en",en,"live site"),("fi",fi,"sivusto verkossa")):
            with self.subTest(lang=lang):
                home=sitebuilder.home_sections(lang,shared,text,[project],text["ui"])
                printed=sitebuilder.print_body(lang,shared,text,[project])
                self.assertIn(f'href="https://example.com/live" rel="noopener noreferrer">{label}</a>',home)
                self.assertIn(f'href="https://example.com/live" rel="noopener noreferrer">{label}</a>',printed)
        pages=sitebuilder.page_dirs(en,fi,False)
        llms=sitebuilder.make_llms(shared,en,fi,[project],pages,shared["domain"])
        self.assertIn("[live site](https://example.com/live)",llms)

    def test_add_links_supports_optional_bilingual_labels(self):
        with patch("builtins.input",side_effect=["https://example.com/live","Live site","Sivusto verkossa","","","",""]):
            value=add.links()
        self.assertEqual({"url":"https://example.com/live","label":{"en":"Live site","fi":"Sivusto verkossa"}},value["demo"])
    def test_optional_commits_link_renders_after_demo_and_repo(self):
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        project={"type":"project","date":"2026-11","title":"Project","role":{"en":"","fi":""},"description":{"en":"Description","fi":"Kuvaus"},"tags":[],"links":{"demo":"https://example.com/demo","code":"https://example.com/repo","commits":"https://example.com/commits","writeup":""},"media":[],"learned":{"en":"","fi":""}}
        output=sitebuilder.home_sections("en",{},en,[project],en["ui"])
        positions=[output.index('href="https://example.com/'+part+'"') for part in ("demo","repo","commits")]
        self.assertEqual(sorted(positions),positions)
        self.assertIn('rel="noopener noreferrer">my commits</a>',output)
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        fi_output=sitebuilder.home_sections("fi",{},fi,[project],fi["ui"])
        self.assertIn('rel="noopener noreferrer">koodi</a>',fi_output)
        self.assertIn('rel="noopener noreferrer">omat commitit</a>',fi_output)

    def test_domain_validation_rejects_uppercase_path_and_trailing_slash(self):
        shared=json.loads((ROOT/"content/shared.json").read_text(encoding="utf-8"))
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        fi=json.loads((ROOT/"content/fi.json").read_text(encoding="utf-8"))
        timeline=json.loads((ROOT/"content/timeline.json").read_text(encoding="utf-8"))
        for invalid in ("https://Example.com", "https://example.com/path", "https://example.com/"):
            with self.subTest(domain=invalid):
                candidate=dict(shared,domain=invalid)
                errors=[]
                build.validate(candidate,en,fi,timeline,errors)
                self.assertTrue(any("domain: must be a lowercase https:// origin" in issue for issue in errors))

    def test_shared_profile_links_reject_unsafe_schemes_and_credentials(self):
        shared = json.loads((ROOT / "content/shared.json").read_text(encoding="utf-8"))
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        for value in ("javascript:alert(1)", "https://user:pass@example.com"):
            with self.subTest(value=value):
                errors = []
                build.validate(dict(shared, github=value), en, fi, timeline, errors)
                self.assertTrue(any("shared.json field github: must be an http or https URL" in issue for issue in errors))

    def test_page_slugs_reject_paths_and_collisions(self):
        shared = json.loads((ROOT / "content/shared.json").read_text(encoding="utf-8"))
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        for slugs, expected in (
            (dict(en["slugs"], how="../outside"), "slugs.how: must be a lowercase URL slug"),
            (dict(en["slugs"], how=en["slugs"]["changelog"]), "page slugs must be unique"),
        ):
            with self.subTest(slugs=slugs):
                errors = []
                invalid_en = dict(en, slugs=slugs)
                build.validate(shared, invalid_en, fi, timeline, errors)
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_llms_includes_compact_roles_and_sorts_visible_roles(self):
        shared = json.loads((ROOT / "content/shared.json").read_text(encoding="utf-8"))
        en = json.loads((ROOT / "content/en.json").read_text(encoding="utf-8"))
        fi = json.loads((ROOT / "content/fi.json").read_text(encoding="utf-8"))
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        pages = sitebuilder.page_dirs(en, fi, False)
        llms = sitebuilder.make_llms(shared, en, fi, timeline, pages, shared["domain"])
        self.assertIn("Summer worker · Forward Forever", llms)
        self.assertIn("Kali Majapahit instructor, junior class · Art Zenter Academy", llms)
        compact_lines = [item["compact_text"]["en"] for item in timeline if item.get("compact")]
        for line in compact_lines:
            self.assertIn(line, llms)
        self.assertEqual(4, sum(item.get("type") == "role" and item.get("compact") is True for item in timeline))
        self.assertLess(llms.index("Summer worker · Forward Forever"), llms.index("Kali Majapahit instructor, junior class · Art Zenter Academy"))
        self.assertLess(llms.index("Kali Majapahit instructor, junior class · Art Zenter Academy"), llms.index(compact_lines[0]))

    def test_compact_earlier_roles_are_grouped_in_home_print_and_filter(self):
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        compact = [item for item in timeline if item.get("compact") is True]
        self.assertEqual(4, len(compact))
        expected = [item["compact_text"]["en"] for item in compact]
        home = (ROOT / "site/index.html").read_text(encoding="utf-8")
        group_matches = re.findall(r'<article class="timeline-entry compact-role-group".*?</article>', home, re.DOTALL)
        self.assertEqual(1, len(group_matches))
        group = html.unescape(group_matches[0])
        self.assertIn("Earlier work experience", group)
        self.assertEqual(4, group.count("<li>"))
        for line in expected:
            self.assertIn(line, group)
        self.assertLess(group.index(expected[0]), group.index(expected[1]))
        self.assertLess(group.index(expected[1]), group.index(expected[2]))
        self.assertLess(group.index(expected[2]), group.index(expected[3]))
        self.assertIn('<span>roles</span><span class="filter-count">6</span>', home)
        printed = (ROOT / "site/cv-print/index.html").read_text(encoding="utf-8")
        print_group = re.search(r'<div class="print-role-compact print-earlier-work">.*?</div>', printed, re.DOTALL)
        self.assertIsNotNone(print_group)
        for line in expected:
            self.assertIn(line, html.unescape(print_group.group(0)))
        self.assertEqual(1, printed.count('class="print-role-compact print-earlier-work"'))

    def test_art_zenter_and_forward_role_facts_render_bilingually(self):
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        art = next(item for item in timeline if item.get("id") == "art-zenter-academy")
        forward = next(item for item in timeline if item.get("id") == "forward-forever")
        site = next(item for item in timeline if item.get("id") == "this-cv-site")
        expected = {
            "en": {
                "note": "Kali Majapahit is a Southeast Asian martial arts system. I have trained in it since 2014.",
                "points": ["Lead the junior Kali Majapahit class on Mondays, typically 4–8 students aged 9–12.", "Taught junior and adult classes in parallel for one year; now teach juniors and cover adult classes from time to time.", "Lead classes independently, mainly in English, taking responsibility for a small group of children and for running the sessions."],
                "forward": ["Built a mobile application with Microsoft Power Platform to track work hours and activity.", "Tested coding instructions and reported my findings to my employer, who later passed them on to a school for teaching coding."],
            },
            "fi": {
                "note": "Kali Majapahit on kaakkoisaasialainen kamppailulajijärjestelmä. Olen harjoitellut sitä vuodesta 2014.",
                "points": ["Ohjaan tällä hetkellä junioreiden Kali Majapahit -ryhmää maanantaisin; ryhmässä on tyypillisesti 4–8 oppilasta, iältään 9–12-vuotiaita.", "Opetin yhden vuoden ajan sekä juniori- että aikuisryhmiä; nyt opetan junioreita ja sijaistan aikuisryhmissä aika ajoin.", "Johdan ryhmiä itsenäisesti, pääosin englanniksi, ja vastaan pienestä lapsiryhmästä ja tuntien kulusta."],
                "forward": ["Rakensin mobiilisovelluksen Microsoft Power Platformilla työtuntien ja toiminnan seurantaan.", "Testasin ohjelmointiohjeet ja raportoin havainnot työnantajalleni, joka välitti ne myöhemmin koululle ohjelmoinnin opetusta varten."],
            },
        }
        self.assertEqual("Designed the content model, layout and quality checks; built with AI coding agents under my review.", site["role"]["en"])
        for lang, home_path, print_path in (("en", ROOT / "site/index.html", ROOT / "site/cv-print/index.html"), ("fi", ROOT / "site/fi/index.html", ROOT / "site/fi/cv-print/index.html")):
            home = html.unescape(home_path.read_text(encoding="utf-8"))
            printed = html.unescape(print_path.read_text(encoding="utf-8"))
            self.assertEqual(expected[lang]["note"], art["note"][lang])
            self.assertIn(expected[lang]["note"], home)
            self.assertIn(expected[lang]["note"], printed)
            for point in expected[lang]["points"]:
                self.assertIn(point, art["points"][lang])
                self.assertIn(point, home)
                self.assertIn(point, printed)
            for point in expected[lang]["forward"]:
                self.assertIn(point, forward["points"][lang])
                self.assertIn(point, home)
                self.assertIn(point, printed)

    def test_footer_hides_build_facts_but_keeps_copyright_and_back_to_top(self):
        documents=list((ROOT/"site").rglob("*.html"))
        self.assertTrue(documents)
        for path in documents:
            with self.subTest(path=path.relative_to(ROOT/"site")):
                document=path.read_text(encoding="utf-8")
                match=re.search(r"<footer>(.*?)</footer>",document,re.DOTALL)
                self.assertIsNotNone(match)
                footer=match.group(1)
                self.assertNotIn("build-facts",footer)
                self.assertNotRegex(footer,r"build-checked|build-tarkistus|Lighthouse")
                self.assertIn("© ",footer)
                self.assertIn("Valtteri Pertilä",footer)
                self.assertIn('class="back-to-top"',footer)
    def test_generated_site_urls_and_open_graph_lock_are_consistent(self):
        self.assertEqual([],check.domain_consistency_check())
        self.assertEqual([],check.og_lock_check())
        self.assertEqual([],check.code_overflow_check())
        self.assertEqual([],check.changelog_heading_check())
        self.assertEqual((1200,630),image_dimensions(ROOT/"site/og.png"))
        self.assertEqual((1200,630),image_dimensions(ROOT/"site/og-fi.png"))

    def test_open_graph_lock_reports_regeneration_command_when_stale(self):
        with patch("tools.make_og.input_hash", return_value="stale"):
            errors=check.og_lock_check()
        self.assertTrue(errors)
        self.assertIn("py -3 tools/make_og.py",errors[0])

    def test_tokens_meet_aa_on_panel_surface(self):
        passed, report=quality.contrast_report((ROOT/"site/style.css").read_text(encoding="utf-8"))
        self.assertTrue(passed, report)
        self.assertGreaterEqual(report["dark"]["token_key_surface"],4.5)
        self.assertGreaterEqual(report["light"]["token_string_surface"],4.5)

    def test_unmeasured_lighthouse_scores_stay_empty_and_hidden(self):
        measured = json.loads((ROOT / "content/quality.json").read_text(encoding="utf-8"))["lighthouse"]
        self.assertFalse(sitebuilder.valid_lighthouse(measured))
        self.assertEqual("", measured["measured_on"])
        self.assertEqual("", measured["source"])
        for language in ("en", "fi"):
            self.assertTrue(all(value == "" for value in measured[language].values()))
        self.assertEqual({"lcp_ms", "cls", "tbt_ms"}, set(measured["mobile_metrics"]["en"]))
        self.assertEqual({"lcp_ms", "cls", "tbt_ms"}, set(measured["mobile_metrics"]["fi"]))
        self.assertTrue(all(value == "" for language in ("en", "fi") for value in measured["mobile_metrics"][language].values()))
        self.assertEqual("", measured["mobile_metrics"]["runs_per_language"])
        self.assertNotIn("Lighthouse", (ROOT / "site/index.html").read_text(encoding="utf-8"))
        self.assertNotIn("Lighthouse", (ROOT / "site/fi/index.html").read_text(encoding="utf-8"))

    def test_media_validation_requires_existing_file_and_bilingual_alt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/"img").mkdir()
            (root/"img"/"ok.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"/>',encoding="utf-8")
            self.assertEqual((640,360),image_dimensions(root/"img"/"ok.svg"))
            errors=[]
            build.validate_media([{"file":"missing.png","alt":{"en":"SAMPLE alt","fi":"SAMPLE alt"}}],1,"media",root,errors)
            self.assertTrue(any("file must exist" in issue for issue in errors))
            alt_errors=[]
            build.validate_media([{"file":"ok.svg","alt":{"en":"","fi":""}}],1,"media",root,alt_errors)
            self.assertTrue(any("alt text is required" in issue for issue in alt_errors))

    def test_responsive_timeline_thumbnails_use_webp_in_both_languages(self):
        timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        responsive_files = []
        for entry in timeline:
            project = entry.get("project", {}) if entry.get("type") == "hackathon" else entry
            for media in project.get("media", []):
                responsive_files.extend(row.get("file", "") for row in media.get("responsive", []))
        self.assertTrue(responsive_files)
        self.assertTrue(all(filename.endswith(".webp") for filename in responsive_files))
        for lang, page in (("en", ROOT / "site/index.html"), ("fi", ROOT / "site/fi/index.html")):
            document = page.read_text(encoding="utf-8")
            prefix = "../" if lang == "fi" else ""
            for filename in responsive_files:
                self.assertIn(f'{prefix}img/{filename}', document)

    def test_timeline_optional_empty_fields_are_valid_and_filters_need_two_types(self):
        project={"type":"project","date":"2025-03","title":"SAMPLE project","role":{"en":"","fi":""},"description":{"en":"","fi":""},"tags":[],"links":{"demo":"","code":"","writeup":""},"media":[],"learned":{"en":"","fi":""}}
        errors=[]; build.validate_timeline([project],errors)
        self.assertEqual([],errors)
        en=json.loads((ROOT/"content/en.json").read_text(encoding="utf-8"))
        output=sitebuilder.home_sections("en",{},en,[project],en["ui"])
        self.assertNotIn('class="filters"',output)

    def test_add_role_and_project_write_to_timeline(self):
        with tempfile.TemporaryDirectory() as temporary:
            content=Path(temporary)
            with patch.object(add,"CONTENT",content), patch("builtins.input",side_effect=["2025-01","","SAMPLE employer","SAMPLE role","SAMPLE rooli","","","SAMPLE point","","SAMPLE kohta",""]):
                add.add_role()
            role=json.loads((content/"timeline.json").read_text(encoding="utf-8"))[0]
            self.assertEqual("role",role["type"])
            with patch.object(add,"CONTENT",content), patch("builtins.input",side_effect=["2025-02","SAMPLE project","","","SAMPLE description","SAMPLE kuvaus","tag","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","",""]):
                add.add_project()
            entries=json.loads((content/"timeline.json").read_text(encoding="utf-8"))
            self.assertEqual("project",entries[0]["type"])
            self.assertEqual("role",entries[1]["type"])

    def test_add_hackathon_writes_new_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(add,"CONTENT",Path(temporary)), patch.object(add,"ask",side_effect=["2025-03-14","2025-03-16","SAMPLE event","SAMPLE team","5","SAMPLE build"]), patch.object(add,"bilingual",return_value={"en":"","fi":""}), patch.object(add,"tags",return_value=[]), patch.object(add,"links",return_value={"demo":"","code":"","writeup":""}), patch.object(add,"contribution",return_value=None):
                add.add_hackathon()
            item=json.loads((Path(temporary)/"timeline.json").read_text(encoding="utf-8"))[0]
            self.assertEqual("hackathon",item["type"])
            self.assertEqual("SAMPLE event",item["event"])
            self.assertEqual("SAMPLE build",item["project"]["title"])

    def test_mobile_fold_markup_wraps_selected_roles_and_panels(self):
        expected = {
            "en": ("Details", "Contribution: 20 of 205 commits"),
            "fi": ("Tiedot", "Panokseni: 20 tiimin 205 commitista"),
        }
        for lang, labels in expected.items():
            with self.subTest(lang=lang):
                path = ROOT / ("site/index.html" if lang == "en" else "site/fi/index.html")
                audit = MobileFoldAudit()
                audit.feed(path.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(audit.details), 4)
                self.assertTrue(all(is_open for is_mobile, is_open, _ in audit.details))
                self.assertGreaterEqual(len(audit.secondary_details), 4)
                self.assertTrue(all(is_open for is_open, _ in audit.secondary_details))
                self.assertEqual([], audit.code_without_fold)
                self.assertEqual(1, audit.role_count)
                self.assertEqual(1, audit.folded_role_count)
                self.assertTrue(audit.role_inside_fold)
                self.assertFalse(audit.project_role_inside_fold)
                self.assertIn(labels[0], audit.summaries)
                self.assertIn(labels[1], audit.summaries)
                self.assertEqual(1, sum(is_contribution for _, _, is_contribution in audit.details))
                theme = (ROOT / "site/theme.js").read_text(encoding="utf-8")
                self.assertIn('window.matchMedia("(max-width: 719px)")', theme)
                self.assertIn('fold.open = !media.matches', theme)
                self.assertIn('media.addEventListener("change", syncMobileFolds)', theme)
                self.assertIn('fold.open = false', theme)
                self.assertIn('window.addEventListener("beforeprint"', theme)
                self.assertIn('window.addEventListener("afterprint"', theme)

                timeline = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
                for entry in timeline:
                    entry_id = entry.get("id")
                    if not entry_id:
                        continue
                    if entry.get("compact") is True:
                        self.assertNotIn(f'<article id="{entry_id}"', path.read_text(encoding="utf-8"), entry_id)
                        self.assertIn(entry["compact_text"][lang], html.unescape(path.read_text(encoding="utf-8")), entry_id)
                        continue
                    match = re.search(rf'<article id="{re.escape(entry_id)}".*?</article>', path.read_text(encoding="utf-8"), re.DOTALL)
                    self.assertIsNotNone(match, entry_id)
                    article = match.group(0)
                    has_role_summary = bool(entry.get("summary") and not entry.get("contribution"))
                    self.assertEqual(has_role_summary, bool(re.search(r'<details class="mobile-fold" open><summary>(?:My role|Roolini)</summary>', article)), entry_id)

    def test_mobile_summaries_are_bilingual_and_only_rendered_for_selected_entries(self):
        expected = {
            "junction-2026": {
            "en": "Built the media evidence pipeline and dashboard; did most of the mobile integration, using AI coding agents.",
            "fi": "Rakensin mediatodisteiden käsittelyputken ja todistenäkymän; tein suurimman osan mobiili-integraatiosta tekoälykoodausagenteilla.",
            },
            "trace": {
                "en": "Chose and cleaned the training datasets and added the mouse-movement and keystroke data.",
                "fi": "Valitsin ja puhdistin koulutusaineistot ja lisäsin hiiren liike- ja näppäilydatan.",
            },
        }
        content = json.loads((ROOT / "content/timeline.json").read_text(encoding="utf-8"))
        for lang, page in (("en", ROOT / "site/index.html"), ("fi", ROOT / "site/fi/index.html")):
            rendered = page.read_text(encoding="utf-8")
            summaries = {item.get("id"): item["summary"][lang] for item in content if "summary" in item}
            self.assertEqual({key: value[lang] for key, value in expected.items()}, summaries)
            for entry_id, values in expected.items():
                match = re.search(rf'<article id="{entry_id}".*?</article>', rendered, re.DOTALL)
                self.assertIsNotNone(match)
                entry = html.unescape(match.group(0))
                summary = values[lang]
                self.assertIn(f'<p class="entry-summary">{summary}</p>', entry)
                self.assertLess(entry.index(f'<p class="entry-summary">{summary}</p>'), entry.index('<ul class="result-panels">'))
            css = (ROOT / "site/style.css").read_text(encoding="utf-8")
            self.assertRegex(css, r"\.entry-summary\s*\{\s*display:\s*none;")
            self.assertRegex(css, r"@media\s*\(max-width:\s*719px\)\s*\{\s*\.entry-summary\s*\{\s*display:\s*block;")

    def test_media_cli_copies_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); content=root/"content"; site=root/"site"; content.mkdir(); site.mkdir()
            source=root/"source.svg"; source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',encoding="utf-8")
            entry={"type":"project","title":"SAMPLE media","date":"2025-01","media":[]}
            (content/"timeline.json").write_text(json.dumps([entry]),encoding="utf-8")
            answers=["1",str(source),"SAMPLE alt","SAMPLE alt fi",""," "]
            with patch.object(add,"CONTENT",content), patch.object(add,"SITE",site), patch("builtins.input",side_effect=answers):
                add.add_media()
            saved=json.loads((content/"timeline.json").read_text(encoding="utf-8"))[0]["media"][0]
            self.assertTrue((site/"img"/saved["file"]).is_file())
            self.assertEqual("SAMPLE alt",saved["alt"]["en"])


if __name__ == "__main__":
    unittest.main()
