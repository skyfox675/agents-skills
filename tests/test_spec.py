"""Tests for .claude/skills/writing-specs/scripts/spec.py. Run with: make test

Each rule gets a spec that breaks it and nothing else, so a test passes only when
`check` reports exactly one problem and that problem is the expected one.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, ".claude", "skills", "writing-specs")
EXAMPLE = os.path.join(SKILL, "assets", "example", "specs", "FEAT-LOAN-001.html")
TEMPLATE = os.path.join(SKILL, "assets", "template", "TYPE-AREA-001.html")

loader = importlib.util.spec_from_file_location("spec", os.path.join(SKILL, "scripts", "spec.py"))
spec = importlib.util.module_from_spec(loader)
loader.loader.exec_module(spec)

ID = "FEAT-LOAN-001"


def read(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = spec.main(list(args))
    return code, out.getvalue(), err.getvalue()


def scenario(ident, body=None, state="settled", note=""):
    steps = body or "<li><b>When</b> Ana asks</li><li><b>Then</b> Ana gets an answer</li>"
    return (f'<section class="scenario" id="{ident}" data-state="{state}">\n'
            f'<h4><a href="#{ident}">{ident.rpartition(".")[2]}</a> A title</h4>{note}\n'
            f'<ol class="steps">{steps}</ol>\n</section>\n')


class SpecCase(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.dir)
        self.path = os.path.join("specs", f"{ID}.html")
        write(self.path, read(EXAMPLE))
        shutil.copy(os.path.join(os.path.dirname(EXAMPLE), "codes.json"), "specs")

    def change(self, old, new, path=None, count=1, render=True):
        path = path or self.path
        text = read(path)
        self.assertGreaterEqual(text.count(old), 1, f"{old!r} is not in the spec")
        write(path, text.replace(old, new, count))
        if render:
            code, _, err = run("render", path)
            self.assertEqual(code, 0, err)

    def add_scenario(self, *args, **kwargs):
        """Put a scenario at the end of R2, which is the last requirement."""
        self.change("</article>\n\n</section>", scenario(*args, **kwargs) + "</article>\n\n</section>")

    def only(self, expected, ident=ID, args=()):
        code, out, err = run("check", *args)
        lines = out.splitlines()
        self.assertEqual(code, 1, out + err)
        self.assertEqual(len(lines), 1, "expected one problem:\n" + out)
        file, found, message = lines[0].split(": ", 2)
        self.assertTrue(file.endswith(".html"), lines[0])
        self.assertEqual(found, ident)
        self.assertRegex(message, expected)

    def clean(self, *args):
        code, out, err = run("check", *args)
        self.assertEqual(code, 0, out + err)


class Shipped(SpecCase):
    def test_template_and_example_pass_and_render_leaves_them_unchanged(self):
        for path in (TEMPLATE, EXAMPLE):
            text = read(path)
            self.clean(path)
            copy = os.path.join(self.dir, os.path.basename(path))
            write(copy, text)
            self.assertEqual(run("render", copy)[0], 0)
            self.assertEqual(read(copy), text)

    def test_example_shows_what_the_format_can_do(self):
        example = spec.load(EXAMPLE)
        scenarios = [s for r in example.requirements for s in r.scenarios]
        self.assertGreaterEqual(len(example.requirements), 3)
        self.assertGreaterEqual(len(scenarios), 7)
        self.assertEqual({s.state for s in scenarios}, {"settled", "assumed", "problem"})
        self.assertTrue(example.meta["retired_ids"])
        self.assertEqual(len(re.findall(r"<tr><td>", example.text)), 2)

    def test_template_and_example_share_one_style(self):
        styles = [re.search(r"<style>.*?</style>", read(p), re.S)[0] for p in (TEMPLATE, EXAMPLE)]
        self.assertEqual(*styles)

    def test_text_contrast_in_both_modes(self):
        colors = dict(re.findall(r"--([\w-]+): light-dark\((#\w{6}, #\w{6})\)", read(TEMPLATE)))

        def luminance(color):
            parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            parts = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
            return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

        pairs = [("text", "page"), ("text", "panel"), ("muted", "page"), ("link", "page"),
                 ("settled-text", "settled"), ("assumed-text", "assumed"), ("problem-text", "problem"),
                 ("pill-text", "assumed-pill"), ("pill-text", "problem-pill")]
        for text, back in pairs:
            for mode, name in enumerate(("light", "dark")):
                one, two = (luminance(colors[c].split(", ")[mode]) for c in (text, back))
                ratio = (max(one, two) + 0.05) / (min(one, two) + 0.05)
                self.assertGreaterEqual(ratio, 4.5, f"{text} on {back} in {name} mode")

    def test_map_has_no_colors_of_its_own(self):
        drawing = re.search(r"<svg.*?</svg>", read(EXAMPLE), re.S)[0]
        self.assertNotRegex(drawing, r'(fill|stroke|style)="|#[0-9a-fA-F]{6}\b')


class Render(SpecCase):
    def test_only_the_generated_parts_change(self):
        before = read(self.path)
        parts = re.compile(r"(<!-- generated:(\w+) -->).*?(<!-- /generated:\2 -->)", re.S)
        self.change("</a> Nobody is waiting", "</a> Nobody else wants it")
        after = read(self.path)
        self.assertTrue("settled: Nobody else wants it" in after)
        self.assertTrue(parts.sub(r"\1\3", before).replace("Nobody is waiting", "Nobody else wants it")
                        == parts.sub(r"\1\3", after))

    def test_windows_line_endings_survive(self):
        write(self.path, read(self.path).replace("\n", "\r\n"))
        self.clean()
        self.change("</a> Nobody is waiting", "</a> Nobody else wants it")
        self.assertIsNone(re.search(r"[^\r]\n", read(self.path)))
        self.clean()

    def test_text_is_escaped_and_cut(self):
        nasty = "Ana asks for &lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;more&quot; " + "and more " * 9
        self.change("</a> Nobody is waiting", "</a> " + nasty)
        text = read(self.path)
        self.assertFalse("<script" in text)
        self.assertTrue("&lt;script&gt;" in text.partition("<!-- /generated:map -->")[0])
        self.assertTrue("\u2026</text>" in text)
        self.clean()

    def test_render_refuses_a_spec_it_cannot_read(self):
        write(self.path, read(self.path).replace("<!-- generated:map -->", ""))
        before = read(self.path)
        code, _, err = run("render", self.path)
        self.assertEqual(code, 1)
        self.assertIn("generated:map", err)
        self.assertEqual(read(self.path), before)


class FrontMatter(SpecCase):
    def test_missing(self):
        text = read(self.path)
        write(self.path, text[text.index("<!doctype"):])
        self.only("front matter is missing")

    def test_not_first(self):
        write(self.path, "\n" + read(self.path))
        self.only("front matter is missing")

    def test_broken_value(self):
        self.change('owner: "Lending team"', "owner: Lending team", render=False)
        self.only("value of owner can't be read")

    def test_required_field(self):
        self.change('owner: "Lending team"\n', "", render=False)
        self.only("has no owner")

    def test_empty_field(self):
        self.change('owner: "Lending team"', 'owner: ""', render=False)
        self.only("empty owner")

    def test_wrong_kind_of_value(self):
        self.change("related: []", 'related: "none"', render=False)
        self.only("related must be a list")

    def test_unknown_status(self):
        self.change('status: "Draft"', 'status: "Done"', render=False)
        self.only("status 'Done' is unknown")

    def test_a_value_cannot_end_the_comment(self):
        for arrow in ("-->", "--!>"):
            with self.subTest(arrow):
                write(self.path, read(EXAMPLE).replace('owner: "Lending team"', f'owner: "Lending {arrow} team"'))
                self.only("ends too early")

    def test_an_escaped_arrow_is_fine(self):
        self.change('owner: "Lending team"', 'owner: "Lending --\\u003e team"')
        self.clean()


class Ids(SpecCase):
    def rename(self, new):
        text = read(self.path).replace(ID, new)
        os.remove(self.path)
        self.path = os.path.join("specs", f"{new}.html")
        write(self.path, text)
        self.assertEqual(run("render", self.path)[0], 0)

    def test_subarea_is_allowed(self):
        self.rename("FEAT-LOAN-FINE-001")
        self.clean()

    def test_unknown_codes(self):
        for new, group in (("BUG-LOAN-001", "types"), ("FEAT-ROOM-001", "areas"), ("FEAT-LOAN-LATE-001", "subareas")):
            with self.subTest(new):
                write(self.path, read(EXAMPLE))
                self.rename(new)
                self.only(f"is not in {group}", ident=new)
                os.remove(self.path)
                self.path = os.path.join("specs", f"{ID}.html")

    def test_spec_id_shape(self):
        self.change(f'id: "{ID}"', 'id: "FEAT-LOAN-1"', render=False)
        code, out, _ = run("check")
        self.assertEqual(code, 1)
        self.assertIn("FEAT-LOAN-1: the ID has the wrong shape", out)

    def test_file_name(self):
        os.rename(self.path, os.path.join("specs", "FEAT-LOAN-002.html"))
        self.only("name must be FEAT-LOAN-001.html")

    def test_no_codes_file(self):
        os.remove("specs/codes.json")
        self.only("no codes.json")

    def test_bad_codes_file(self):
        write("specs/codes.json", json.dumps({"types": {"feat": "x"}, "areas": {}}))
        self.only("'feat' in codes.json has the wrong shape")

    def test_requirement_id_shape(self):
        self.change("FEAT-LOAN-001.R4", "FEAT-LOAN-001.R04", count=-1)
        code, out, _ = run("check")
        self.assertEqual(code, 1)
        self.assertIn("FEAT-LOAN-001.R04: the ID has the wrong shape", out)

    def test_scenario_id_shape(self):
        self.change("FEAT-LOAN-001.R4.S2", "FEAT-LOAN-001.R4.S02", count=-1)
        self.only("wrong shape", ident="FEAT-LOAN-001.R4.S02")

    def test_same_id_twice_in_a_file(self):
        self.add_scenario("FEAT-LOAN-001.R2.S1")
        self.only("appears twice", ident="FEAT-LOAN-001.R2.S1")

    def test_same_id_in_two_files(self):
        write(os.path.join("specs", "old", f"{ID}.html"), read(self.path))
        self.only("also used by specs/old", args=(self.path,))

    def test_requirement_of_another_spec(self):
        text = read(self.path)
        for old in ("FEAT-LOAN-001.R4.S1", "FEAT-LOAN-001.R4.S2"):
            text = re.sub(rf'<section class="scenario" id="{re.escape(old)}".*?</section>\n', "", text, flags=re.S)
        text = text.replace("FEAT-LOAN-001.R4", "FEAT-LOAN-002.R4")
        write(self.path, text.replace("is told why.</p>\n", "is told why.</p>\n" + scenario("FEAT-LOAN-002.R4.S1"), 1))
        run("render", self.path)
        self.only("does not belong to FEAT-LOAN-001", ident="FEAT-LOAN-002.R4")

    def test_scenario_of_another_requirement(self):
        self.add_scenario("FEAT-LOAN-001.R1.S9")
        self.only("does not belong to FEAT-LOAN-001.R2", ident="FEAT-LOAN-001.R1.S9")

    def test_scenario_outside_a_requirement(self):
        self.change("</article>\n\n</section>", "</article>\n" + scenario("FEAT-LOAN-001.R2.S9") + "\n</section>")
        self.only("not seen as a requirement or scenario", ident="FEAT-LOAN-001.R2.S9")

    def test_heading_link_must_match(self):
        self.change('<a href="#FEAT-LOAN-001.R1.S1">S1</a> Nobody', '<a href="#FEAT-LOAN-001.R1.S1">S2</a> Nobody')
        self.only("needs a heading", ident="FEAT-LOAN-001.R1.S1")

    def test_retired_id_shape(self):
        self.change('"FEAT-LOAN-001.R3", ', '"FEAT-LOAN-002.R3", ')
        self.only("not a requirement or scenario ID of this spec")

    def test_related_shape(self):
        self.change("related: []", 'related: ["loans"]')
        self.only("not a spec ID")


class Content(SpecCase):
    def test_requirement_without_a_scenario(self):
        self.change("</article>\n\n</section>",
                    '</article>\n<article class="requirement" id="FEAT-LOAN-001.R5">\n'
                    '<h3><a href="#FEAT-LOAN-001.R5">FEAT-LOAN-001.R5</a></h3>\n<p class="rule">A rule.</p>\n'
                    "</article>\n\n</section>")
        self.only("has no scenario", ident="FEAT-LOAN-001.R5")

    def test_requirement_without_a_rule(self):
        self.change('<p class="rule">A member who is refused a renewal is told why.</p>', "")
        self.only("has no rule", ident="FEAT-LOAN-001.R4")

    def test_gherkin(self):
        def steps(*words):
            return "".join(f"<li><b>{word}</b> something happens</li>" for word in words)

        cases = {
            "starts with 'Whenever'": steps("Given", "Whenever", "Then"),
            "no keyword": "<li>Ana asks</li>" + steps("When", "Then"),
            "has no When": steps("Given", "Then"),
            "has no Then": steps("Given", "When"),
            "Given step out of order": steps("When", "Given", "Then"),
            "Then before its When": steps("Given", "Then", "When"),
            "split it into two": steps("When", "Then", "When", "Then"),
            "continues nothing": steps("And", "When", "Then"),
            "with no text": "<li><b>When</b></li>" + steps("Then"),
        }
        for expected, body in cases.items():
            with self.subTest(expected):
                write(self.path, read(EXAMPLE))
                self.add_scenario("FEAT-LOAN-001.R2.S3", body)
                self.only(expected, ident="FEAT-LOAN-001.R2.S3")
        write(self.path, read(EXAMPLE))
        self.add_scenario("FEAT-LOAN-001.R2.S3", steps("Given", "And", "But", "When", "And", "Then", "But"))
        self.clean()

    def test_states(self):
        cases = {
            "has no state": ("", ""),
            "unknown state 'done'": ("done", ""),
            "assumed but gives no reason": ("assumed", ""),
            "problem but gives no reason": ("problem", '<p class="state">Problem:</p>'),
            'does not start with "Assumed:"': ("assumed", '<p class="state">The rules are silent.</p>'),
            'does not start with "Settled:"': ("settled", '<p class="state">Assumed: a gap.</p>'),
        }
        for expected, (state, note) in cases.items():
            with self.subTest(expected):
                write(self.path, read(EXAMPLE))
                self.add_scenario("FEAT-LOAN-001.R2.S3", state=state, note=note)
                self.only(expected, ident="FEAT-LOAN-001.R2.S3")

    def test_link_inside_the_page(self):
        self.change('<a href="#FEAT-LOAN-001.R1.S2">R1.S2</a>', '<a href="#FEAT-LOAN-001.R1.S7">R1.S7</a>')
        self.only("goes nowhere")

    def test_link_to_another_spec(self):
        self.change('<a href="#FEAT-LOAN-001.R1.S2">R1.S2</a>', '<a href="FEAT-LOAN-002.html">loans</a>')
        self.only("goes nowhere")

    def test_stale_map(self):
        self.change("</a> Nobody is waiting", "</a> Nobody else wants it", render=False)
        self.only("out of date; run spec.py render")

    def test_stale_contents(self):
        self.change("<h2>Words used here</h2>", "<h2>Terms</h2>", render=False)
        self.only("out of date; run spec.py render")

    def test_version_shape(self):
        for old in ('version: "0.2.0"', '"version">0.2.0', "<td>0.2.0"):
            self.change(old, old.replace("0.2.0", "0.2"))
        self.only("version '0.2' is not valid")

    def test_changelog_version(self):
        self.change("<td>0.2.0</td>", "<td>0.1.9</td>")
        self.only("top changelog row is 0.1.9")

    def test_header_matches_front_matter(self):
        self.change('data-field="status">Draft', 'data-field="status">Live')
        self.only("header shows 'Live' for status")

    def test_broken_html(self):
        self.change("the book is due on May 31</li>", "the book is due on May 31", render=False)
        self.only("HTML is broken at line")


class Safety(SpecCase):
    def put(self, markup, render=True):
        write(self.path, read(EXAMPLE))
        self.change("<h2>Words used here</h2>", "<h2>Words used here</h2>\n" + markup, render=render)

    def test_scripts_handlers_and_requests(self):
        cases = {
            "a script, <script>": "<script>alert(1)</script>",
            "an event handler, onclick": '<p onclick="alert(1)">x</p>',
            "javascript:": '<p><a href="java&#10;script:alert(1)">x</a></p>',
            "data:": '<p><a href="data:text/html,x">x</a></p>',
            "an outside request, <img>": '<img alt="" src="https://example.com/x.png">',
            "an outside request, <link>": '<link rel="stylesheet" href="https://example.com/x.css">',
            "an outside request, <iframe>": "<iframe></iframe>",
            "an outside request, <use>": '<svg><use href="https://example.com/x.svg#a"/></svg>',
            "a script, <set>": '<svg><set attributeName="href" to="x"/></svg>',
            "ping on <a>": '<p><a href="#summary" ping="https://example.com/">x</a></p>',
            "style of <p>": '<p style="background:url(https://example.com/x.png)">x</p>',
            "refresh": '<meta http-equiv="refresh" content="0;url=https://example.com/">',
        }
        for expected, markup in cases.items():
            with self.subTest(expected):
                self.put(markup)
                self.only(re.escape(expected))

    def test_what_is_not_allowed_is_refused(self):
        for tag in ("noscript", "template", "textarea", "xmp", "noembed", "plaintext", "math", "path"):
            with self.subTest(tag):
                self.put(f"<{tag}></{tag}>", render=False)
                self.assertIn(f"an element specs do not use, <{tag}>", run("check")[1])
        for attr in ("mask", "filter", "fill", "cursor", "clip-path", "marker-end"):
            with self.subTest(attr):
                self.put(f'<svg><rect {attr}="url(https://example.com/x)"/></svg>')
                self.only(f"an attribute specs do not use, {attr} on <rect>")
        self.put("<svg><p>x</p></svg>")
        self.only("an element specs do not use, <p>")

    def test_css(self):
        cases = ("@import 'https://example.com/x.css';", "p{background:u\\72l(https://example.com/x)}",
                 'p::before{content:"/*";background:url(https://example.com/x);content:"*/"}',
                 "p{background:u\\72\r\nl(https://example.com/x)}",
                 "p{background:image-set('#a' 1x, 'https://example.com/x' 2x)}")
        for css in cases:
            with self.subTest(css):
                write(self.path, read(EXAMPLE))
                self.change("</style>", css + "\n</style>")
                self.only("an outside request in <style>")
        self.put("<style>p{color:red}</style>")
        self.only("a <style> outside the head")

    def test_markup_a_browser_could_read_differently(self):
        cases = {
            "ends a comment|ends in an odd way": ("<!--> <b>x</b> -->", "<!---> x -->", "<!-- x --!> y -->"),
            "write &lt;": ("<p>1 < 2</p>", "<p>I </3 this</p>", "<!element x>"),
            "not plainly written": ("<p class=x>x</p>", '<p title="a<b">x</p>', '<p id="x"class="y">x</p>',
                                    "<p>x</p class>"),
            "declaration": ("<!doctype svg>",),
            "<\\? block": ("<?xml x?>",),
        }
        for expected, samples in cases.items():
            for markup in samples:
                with self.subTest(markup):
                    self.put(markup, render=False)
                    self.assertRegex(run("check")[1], expected)
                    self.assertEqual(run("render", self.path)[0], 1)
        for markup in ("<b>x</b>", "<!-- </title><p>x</p> -->", "<!-- x -->"):
            with self.subTest(markup):
                write(self.path, read(EXAMPLE))
                self.change("<title>", "<title>" + markup, render=False)
                self.assertEqual(run("check")[0], 1)
        # Older parsers end the comment at "-- >", newer ones and browsers don't. Neither may miss the image.
        self.put('<!-- x -- ><p>y</p><!-- --><img alt="" src="x">', render=False)
        self.assertEqual(run("check")[0], 1)

    def test_plain_comments_are_fine(self):
        self.put("<!-- a note about <b> and a -> b -->")
        self.clean()

    def test_ordinary_links_are_fine(self):
        self.change("<h2>Words used here</h2>",
                    '<h2>Words used here</h2>\n<p><a href="https://example.com/">site</a> <a href="codes.json">codes</a></p>')
        self.clean()

    def test_policy(self):
        text = read(EXAMPLE)
        policy = re.search(r'<meta http-equiv="Content-Security-Policy".*?>\n', text)[0]
        without = text.replace(policy, "")
        cases = {
            "missing": without,
            "weaker": text.replace("default-src 'none'", "default-src *"),
            "after the style": without.replace("</style>\n", "</style>\n" + policy),
            "in the body": without.replace("<header>", policy + "<header>"),
            "after text": text.replace("<head>", "x<head>"),
            "without a charset": text.replace('<meta charset="utf-8">\n', ""),
            "after a space only Python ignores": text.replace("<head>", "&nbsp;<head>"),
            "after an em space": text.replace("<head>\n", "<head>\u2003\n"),
            "with an em space in it": text.replace("default-src 'none'", "default-src\u2003'none'"),
        }
        for name, page in cases.items():
            with self.subTest(name):
                write(self.path, page)
                self.only("no content security policy")


    def test_only_utf8(self):
        self.change('<meta charset="utf-8">', '<meta charset="iso-2022-jp">')
        self.assertIn("another character set, 'iso-2022-jp'", run("check")[1])
        self.put("<p>\x1b$B</p>", render=False)
        self.only("a control character")


class AgainstBase(SpecCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.commit("base")
        self.git("checkout", "-q", "-b", "work")

    def git(self, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, env=env)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def bump(self, version="0.2.1", change="Clearer words."):
        text = read(self.path)
        text = text.replace('version: "0.2.0"', f'version: "{version}"').replace('"version">0.2.0', f'"version">{version}')
        text = re.sub(r'change: ".*"', f"change: {json.dumps(change)}", text)
        row = f"<tr><td>{version}</td><td>2026-04-01</td><td>x</td><td>y</td></tr>\n  "
        write(self.path, text.replace("<tr><td>0.2.0", row + "<tr><td>0.2.0", 1))

    def only(self, expected, ident=ID):
        super().only(expected, ident, ("--base", "main"))

    def test_unchanged_and_properly_changed(self):
        self.clean("--base", "main")
        for version in ("0.2.1", "0.3.0", "1.0.0"):
            with self.subTest(version):
                write(self.path, read(EXAMPLE))
                self.bump(version)
                self.clean("--base", "main")

    def test_new_spec(self):
        text = read(self.path).replace(ID, "FEAT-LOAN-002")
        write("specs/FEAT-LOAN-002.html", text)
        self.assertEqual(run("render", "specs/FEAT-LOAN-002.html")[0], 0)
        self.clean("--base", "main")

    def test_changed_without_a_version(self):
        self.change("the staff who help them", "the people who help them")
        self.only("went from 0.2.0 to 0.2.0")

    def test_version_skips_a_step(self):
        for version in ("0.2.2", "0.3.1", "0.1.0"):
            with self.subTest(version):
                write(self.path, read(EXAMPLE))
                self.bump(version)
                self.only(f"went from 0.2.0 to {re.escape(version)}")

    def test_change_is_empty_or_the_same(self):
        for change in ("", "Added R4 and R2.S2, and removed renewing by phone."):
            with self.subTest(change):
                write(self.path, read(EXAMPLE))
                self.bump(change=change)
                self.only("change is empty or the same")

    def drop_scenario(self):
        text = read(self.path)
        write(self.path, re.sub(r'\n  <section class="scenario" id="FEAT-LOAN-001.R4.S2".*?</section>\n', "", text, flags=re.S))
        self.bump("0.3.0")
        self.assertEqual(run("render", self.path)[0], 0)

    def test_id_disappeared(self):
        self.drop_scenario()
        self.only("disappeared", ident="FEAT-LOAN-001.R4.S2")

    def test_id_retired_properly(self):
        self.drop_scenario()
        self.change('retired_ids: ["', 'retired_ids: ["FEAT-LOAN-001.R4.S2", "')
        self.clean("--base", "main")

    def test_id_removed_from_retired(self):
        self.bump("0.3.0")
        self.change(', "FEAT-LOAN-001.R3.S1"', "")
        self.only("removed from retired_ids", ident="FEAT-LOAN-001.R3.S1")

    def test_retired_id_in_use_again(self):
        self.change('retired_ids: ["', 'retired_ids: ["FEAT-LOAN-001.R2.S3", "')
        self.add_scenario("FEAT-LOAN-001.R2.S3")
        self.bump("0.3.0")
        self.only("retired but in use again", ident="FEAT-LOAN-001.R2.S3")

    def test_deleted(self):
        write("specs/FEAT-LOAN-002.html", read(self.path).replace(ID, "FEAT-LOAN-002"))
        self.assertEqual(run("render", "specs/FEAT-LOAN-002.html")[0], 0)
        self.commit("second spec")
        self.git("branch", "-f", "main")
        os.remove(self.path)
        self.only("deleted or renamed")

    def test_the_last_spec_deleted(self):
        shutil.rmtree("specs")
        self.only("deleted or renamed")

    def test_renamed(self):
        text = read(self.path).replace(ID, "FEAT-LOAN-002")
        os.remove(self.path)
        write("specs/FEAT-LOAN-002.html", text)
        self.assertEqual(run("render", "specs/FEAT-LOAN-002.html")[0], 0)
        self.only("deleted or renamed")

    def test_specs_added_on_main_later_are_not_deletions(self):
        self.git("checkout", "-q", "main")
        write("specs/FEAT-LOAN-002.html", read(self.path).replace(ID, "FEAT-LOAN-002"))
        self.commit("second spec on main")
        self.git("checkout", "-q", "work")
        self.clean("--base", "main")

    def test_unknown_base(self):
        code, _, err = run("check", "--base", "nope")
        self.assertEqual(code, 2)
        self.assertIn("can't compare with nope", err)


class Command(SpecCase):
    def test_check_never_writes(self):
        self.change("</a> Nobody is waiting", "</a> Nobody else wants it", render=False)
        before = read(self.path)
        run("check")
        self.assertEqual(read(self.path), before)

    def test_nothing_to_check(self):
        self.assertEqual(run("check", "missing")[0], 2)
        os.makedirs("empty")
        self.assertEqual(run("check", "empty")[0], 2)


if __name__ == "__main__":
    unittest.main()
