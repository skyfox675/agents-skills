#!/usr/bin/env python3
"""Render and check specs written as single HTML files.

  spec.py render FILE [FILE ...]
      Rebuild the scenario map and the contents between their marker comments.
      Everything outside the markers stays byte for byte the same.

  spec.py check [FILE_OR_DIR ...] [--base GIT_REF]
      Print each problem as "file: ID: what is wrong and how to fix it".
      Never edits a file. With no paths it checks ./specs.
      --base also compares each spec with the point where this branch left GIT_REF.

Exit codes: 0 no problems, 1 problems found, 2 the command could not run.

Standard library only. Pages are read with html.parser, and front matter is a
strict YAML subset (double-quoted strings and one-line lists of them) whose
values are also valid JSON, so no YAML package is needed.
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from html.parser import HTMLParser
from urllib.parse import unquote

CODE = r"[A-Z][A-Z0-9]{1,9}"
SPEC_ID = re.compile(rf"({CODE})-({CODE})(?:-({CODE}))?-(?!000)\d{{3}}")
REQ_TAIL = re.compile(r"\.R[1-9]\d*")
SCN_TAIL = re.compile(r"\.S[1-9]\d*")
ANY_ITEM_ID = re.compile(rf"{CODE}(?:-{CODE}){{1,2}}-\d{{3}}\.R\d+(?:\.S\d+)?")
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")

STATUSES = ("Draft", "Approved", "Live", "Retired")
STATES = {
    "settled": ("Settled", "the owner or an approved source says so"),
    "assumed": ("Assumed", "the writer filled a gap"),
    "problem": ("Problem", "it contradicts something, or a serious question is open"),
}
TEXT_FIELDS = ("id", "title", "status", "owner", "summary", "version", "change")
LIST_FIELDS = ("related", "retired_ids")
SHOWN_FIELDS = ("id", "status", "version", "title", "summary")
CSP = "default-src 'none'; style-src 'unsafe-inline'"

VOID = set("area base br col embed hr img input link meta source track wbr".split())
# A page may use these and nothing else, so a new way to load or run something fails closed.
HTML_TAGS = set(
    "html head meta title style body header main nav section article aside footer div span p a "
    "h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table caption colgroup col thead tbody tfoot tr th td "
    "b strong i em u s small sub sup mark code pre kbd samp var q blockquote cite abbr dfn time "
    "del ins br hr wbr figure figcaption details summary address fieldset legend label input svg".split()
)
SVG_TAGS = set("a circle desc ellipse g line path polygon polyline rect text title tspan".split())
ATTRS = set(
    "id class lang dir title hidden tabindex role style href rel target "
    "charset name content http-equiv type checked disabled value for "
    "colspan rowspan scope headers span start reversed datetime open "
    "viewbox preserveaspectratio width height x y x1 x2 y1 y2 cx cy r rx ry d dx dy points "
    "transform text-anchor dominant-baseline".split()
)
# Only for a clearer message; anything not allowed above is refused either way.
RUNS = set("script animate animatemotion animatetransform set".split())
LOADS = set(
    "action applet audio background base data embed feimage form formaction frame iframe image img "
    "link manifest object ping portal poster source src srcdoc srcset track use video xlink:href".split()
)
# One way to write a tag, so this parser and a browser can't split it differently.
BLANKS = " \t\r\n\f"  # what HTML counts as space; str.strip() also drops characters a browser keeps
SPACE = f"[{BLANKS}]"
START_TAG = re.compile(
    rf"<[a-zA-Z][a-zA-Z0-9]*(?:{SPACE}+[a-zA-Z][a-zA-Z0-9:_-]*(?:=(?:\"[^\"<>]*\"|'[^'<>]*'))?)*{SPACE}*/?>"
)
END_TAG = re.compile(rf"</[a-zA-Z][a-zA-Z0-9]*{SPACE}*>")
SAFE_SCHEMES = ("http", "https", "mailto", "tel")


class SpecError(Exception):
    """A spec that can't be read or rendered, or a command that can't run."""


# --- reading the page -------------------------------------------------------


class Node:
    def __init__(self, tag, attrs=(), parent=None, offset=0):
        self.tag, self.parent, self.offset = tag, parent, offset
        self.pairs = [(k, v or "") for k, v in attrs]
        self.attrs = {}
        for key, value in self.pairs:
            self.attrs.setdefault(key, value)  # browsers keep the first one
        self.children = []

    @property
    def id(self):
        return self.attrs.get("id", "")

    def has_class(self, name):
        return name in self.attrs.get("class", "").split()

    def walk(self):
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.walk()

    def find(self, tag, cls=None):
        for node in self.walk():
            if node.tag == tag and (cls is None or node.has_class(cls)):
                return node
        return None

    def inside(self, tag):
        node = self.parent
        while node:
            if node.tag == tag:
                return node
            node = node.parent
        return None

    def raw(self, skip=None):
        return "".join(
            child if isinstance(child, str) else child.raw(skip)
            for child in self.children
            if child is not skip
        )

    def text(self, skip=None):
        return " ".join(self.raw(skip).split())


class Page(HTMLParser):
    """A small tree of the page.

    html.parser and browsers disagree about sloppy markup, so anything that is not
    plainly written is an error: unclosed tags, unquoted attributes, a bare "<",
    odd comments and declarations.
    """

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = self.here = Node("#page")
        self.errors = []
        self.source = text
        self.tokens = {}  # where each tag, comment or declaration starts, and its length
        self.starts = [0]
        for line in text.split("\n"):
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.feed(text)
        self.close()
        if self.here is not self.root:
            self.fail(f"<{self.here.tag}> is never closed; add </{self.here.tag}>", self.here.offset)
        self.strict()

    def strict(self):
        for odd in re.finditer(r"<!---?>|--!>", self.source):
            self.fail(f"{odd[0]} ends a comment in a browser; write comments as <!-- text -->", odd.start())
        for odd in re.finditer(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", self.source):
            self.fail(f"a control character, {odd[0]!r}; remove it", odd.start())
        end = 0
        for bare in re.finditer("<", self.source):
            if bare.start() in self.tokens:
                end = bare.start() + self.tokens[bare.start()]
            elif bare.start() >= end:
                self.fail("a < that starts no tag; write &lt;", bare.start())

    def line_of(self, offset):
        return sum(1 for start in self.starts if start <= offset)

    def fail(self, message, offset):
        self.errors.append(f"the HTML is broken at line {self.line_of(offset)}: {message}")

    def position(self):
        line, column = self.getpos()
        return self.starts[line - 1] + column

    def handle_comment(self, data):
        at, whole = self.position(), f"<!--{data}-->"
        self.tokens[at] = len(whole)
        if not self.source.startswith("<!--", at):  # "</3>" or "<!x>" also end up here
            self.fail("a < that starts no tag; write &lt; or remove it", at)
        elif not self.source.startswith(whole, at):  # older parsers also end a comment at "-- >"
            self.fail("a comment that ends in an odd way; write comments as <!-- text -->", at)
        elif self.here.tag in ("title", "style"):  # there a browser reads it as text, up to the end tag
            self.fail(f"a comment inside <{self.here.tag}>; move it out", at)

    def handle_decl(self, decl):
        self.tokens[self.position()] = 1
        if decl.lower() != "doctype html":
            self.fail("a declaration that is not <!doctype html>; remove it", self.position())

    def unknown_decl(self, data):
        self.fail("a <![ block; remove it", self.position())

    def handle_pi(self, data):
        self.fail("a <? block; remove it", self.position())

    def add(self, tag, attrs):
        offset, raw = self.position(), self.get_starttag_text()
        node = Node(tag, attrs, self.here, offset)
        self.here.children.append(node)
        self.tokens[offset] = len(raw)
        if not START_TAG.fullmatch(raw):
            self.fail(f'<{tag}> is not plainly written; use name="value" and escape < and > in values', offset)
        return node

    def handle_starttag(self, tag, attrs):
        node = self.add(tag, attrs)
        if tag not in VOID:
            self.here = node

    def handle_startendtag(self, tag, attrs):
        node = self.add(tag, attrs)
        if tag not in VOID and tag != "svg" and not node.inside("svg"):
            self.fail(f"<{tag}/> does not close itself in HTML; write <{tag}></{tag}>", node.offset)

    def handle_endtag(self, tag):
        offset = self.position()
        self.tokens[offset] = 1
        if not END_TAG.match(self.source, offset):
            self.fail(f"</{tag}> is not plainly written; remove what follows the name", offset)
        if self.here.tag == tag:
            self.here = self.here.parent
            return
        if self.here is self.root:
            self.fail(f"</{tag}> closes nothing; remove it", offset)
            return
        self.fail(f"</{tag}> comes before </{self.here.tag}>; close tags in order", offset)
        node = self.here
        while node and node.tag != tag:
            node = node.parent
        if node:
            self.here = node.parent

    def handle_data(self, data):
        self.here.children.append(data)


def read_front_matter(text):
    start = re.match(r"<!--\r?\n---\r?\n", text)
    if not start:
        raise SpecError(
            "the front matter is missing; make a comment holding a --- block the first thing in the file"
        )
    end = re.compile(r"--!?>").search(text, start.end())
    if not end:
        raise SpecError("the front matter comment is never closed; end it with --- and then -->")
    lines = text[start.end():end.start()].splitlines()
    if not lines or lines[-1] != "---":
        raise SpecError(
            "the front matter comment ends too early; close it with a --- line and then -->, "
            "and write --\\u003e for an arrow inside a value"
        )
    meta = {}
    for line in lines[:-1]:
        if not line.strip():
            continue
        pair = re.fullmatch(r"([a-z_]+):\s*(.*?)\s*", line)
        if not pair:
            raise SpecError(f'the front matter has a line that is not key: "value": {line.strip()!r}')
        key, raw = pair.groups()
        if key in meta:
            raise SpecError(f"the front matter has {key} twice; keep one")
        try:
            value = json.loads(raw)
        except ValueError:
            value = None
        is_list = isinstance(value, list) and all(isinstance(v, str) for v in value)
        if not isinstance(value, str) and not is_list:
            raise SpecError(
                f'the front matter value of {key} can\'t be read; use "double quotes" '
                'or a one-line list like ["A", "B"]'
            )
        meta[key] = value
    for key in TEXT_FIELDS + LIST_FIELDS:
        if key not in meta:
            raise SpecError(f"the front matter has no {key}; add it")
        want = list if key in LIST_FIELDS else str
        if not isinstance(meta[key], want):
            shape = "a list" if want is list else "a quoted string"
            raise SpecError(f"the front matter value of {key} must be {shape}")
        if want is str and key != "change" and not meta[key].strip():
            raise SpecError(f"the front matter has an empty {key}; fill it in")
    if meta["status"] not in STATUSES:
        raise SpecError(f"the status {meta['status']!r} is unknown; use one of {', '.join(STATUSES)}")
    return meta


class Scenario:
    def __init__(self, node, requirement):
        self.node, self.id, self.requirement = node, node.id, requirement
        heading = node.find("h4")
        self.link = heading.find("a") if heading else None
        self.title = heading.text(skip=self.link) if heading else ""
        self.state = node.attrs.get("data-state", "")
        self.note = node.find("p", "state")
        self.steps = []
        steps = node.find("ol", "steps")
        for item in steps.children if steps else []:
            if isinstance(item, Node) and item.tag == "li":
                word = item.find("b")
                self.steps.append((word.text() if word else "", item.text(skip=word)))


class Requirement:
    def __init__(self, node):
        self.node, self.id = node, node.id
        heading, rule = node.find("h3"), node.find("p", "rule")
        self.link = heading.find("a") if heading else None
        self.rule = rule.text() if rule else ""
        self.scenarios = [
            Scenario(n, self) for n in node.walk() if n.tag == "section" and n.has_class("scenario")
        ]


class Spec:
    def __init__(self, path, text):
        self.path, self.text = path, text
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self.meta, self.meta_error = None, None
        try:
            self.meta = read_front_matter(text)
        except SpecError as error:
            self.meta_error = str(error)
        page = Page(text)
        self.root, self.errors = page.root, page.errors
        self.nodes = list(self.root.walk())
        self.requirements = [
            Requirement(n) for n in self.nodes if n.tag == "article" and n.has_class("requirement")
        ]

    @property
    def id(self):
        return self.meta["id"] if self.meta else os.path.splitext(os.path.basename(self.path))[0]

    def item_ids(self):
        return [r.id for r in self.requirements] + [s.id for r in self.requirements for s in r.scenarios]


def load(path):
    try:
        with open(path, "rb") as handle:
            return Spec(path, handle.read().decode("utf-8"))
    except UnicodeDecodeError:
        raise SpecError("the file is not UTF-8; save it as UTF-8")


# --- render -----------------------------------------------------------------

EDGE, GAP_X, GAP_Y, GAP_GROUP = 4, 56, 10, 14
BOX_HEIGHT, INSET, FONT = 50, 12, 14
WIDTHS = (200, 300, 330)
LEFTS = (EDGE, EDGE + WIDTHS[0] + GAP_X, EDGE + WIDTHS[0] + WIDTHS[1] + 2 * GAP_X)
MAP_WIDTH = LEFTS[2] + WIDTHS[2] + EDGE
PILL_WIDTH, PILL_HEIGHT = 72, 20


def esc(text):
    return html.escape(text, quote=True)


def char_width(char):
    """Rough width in ems, on the wide side so text fits in any system font."""
    if unicodedata.combining(char) or char in "\u200d\ufe0f":
        return 0
    if unicodedata.east_asian_width(char) in "WF" or ord(char) > 0xFFFF:
        return 1.05
    if char in "mwMW@%&\u2014":
        return 0.9
    if char.isupper() or char.isdigit():
        return 0.68
    if char in "iljtfrI.,:;'!|()[] ":
        return 0.36
    return 0.57


def fit(text, width):
    """Cut text to a pixel width, with an ellipsis when something was dropped."""
    room = width / FONT
    if sum(map(char_width, text)) <= room:
        return text
    used, kept = 0.8, 0
    for index, char in enumerate(text):
        used += char_width(char)
        if used > room:
            break
        kept = index + 1
    while 0 < kept < len(text) and char_width(text[kept]) == 0:
        kept -= 1  # don't strand half of a combined character
    return text[:kept].rstrip(" ,.;:") + "\u2026"


def num(value):
    return f"{value:g}"


def box(column, y, ident, short, text, state=None, target=None):
    left, width = LEFTS[column], WIDTHS[column]
    room = width - 2 * INSET
    word = STATES[state][0] if state in STATES else ""
    spoken = f"{ident}, {word.lower()}: {text}" if word else f"{ident}: {text}"
    css = f"node node-{state}" if word else "node"
    out = [
        f'<a class="{css}" href="#{esc(target or ident)}" aria-label="{esc(spoken)}">',
        f"<title>{esc(spoken)}</title>",
        f'<rect class="box" x="{left}" y="{num(y)}" width="{width}" height="{BOX_HEIGHT}" rx="6"/>',
    ]
    if state in ("assumed", "problem"):
        room -= PILL_WIDTH + 8
        pill = left + width - INSET - PILL_WIDTH + 4
        out += [
            f'<rect class="pill" x="{pill}" y="{num(y + 6)}" width="{PILL_WIDTH}" '
            f'height="{PILL_HEIGHT}" rx="{PILL_HEIGHT // 2}"/>',
            f'<text class="pill-text" x="{num(pill + PILL_WIDTH / 2)}" y="{num(y + 20)}">{word}</text>',
        ]
    out += [
        f'<text class="node-id" x="{left + INSET}" y="{num(y + 21)}">{esc(fit(short, room))}</text>',
        f'<text class="node-text" x="{left + INSET}" y="{num(y + 40)}">'
        f"{esc(fit(text, width - 2 * INSET))}</text>",
        "</a>",
    ]
    return out


def line(column, from_y, to_y):
    start, end = LEFTS[column] + WIDTHS[column], LEFTS[column + 1]
    middle, y1, y2 = num((start + end) / 2), num(from_y + BOX_HEIGHT / 2), num(to_y + BOX_HEIGHT / 2)
    return f'<path class="edge" d="M{start} {y1}C{middle} {y1} {middle} {y2} {end} {y2}"/>'


def render_map(spec):
    y, rows = EDGE, []
    for requirement in spec.requirements:
        tops = []
        for _ in requirement.scenarios or [None]:
            tops.append(y)
            y += BOX_HEIGHT + GAP_Y
        rows.append((requirement, (tops[0] + tops[-1]) / 2, tops))
        y += GAP_GROUP
    height = max(y - GAP_Y - GAP_GROUP, EDGE + BOX_HEIGHT) + EDGE
    spec_y = (rows[0][1] + rows[-1][1]) / 2 if rows else EDGE

    if not any(n.tag == "section" and n.id == "summary" for n in spec.nodes):
        raise SpecError('the page has no <section id="summary"> for the map to link to; add it')
    edges, boxes = [], box(0, spec_y, spec.id, spec.id, spec.meta["title"], target="summary")
    for requirement, req_y, tops in rows:
        edges.append(line(0, spec_y, req_y))
        boxes += box(1, req_y, requirement.id, requirement.id.rpartition(".")[2], requirement.rule)
        for scenario, top in zip(requirement.scenarios, tops):
            edges.append(line(1, req_y, top))
            short = scenario.id.rpartition(".")[2]
            boxes += box(2, top, scenario.id, short, scenario.title, scenario.state)
    legend = [
        f'<li><span class="swatch swatch-{state}"></span><b>{word}</b>: {meaning}</li>'
        for state, (word, meaning) in STATES.items()
    ]
    return (
        ['<div class="map-scroll" role="region" aria-label="Scenario map" tabindex="0">']
        + [f'<svg class="map" viewBox="0 0 {MAP_WIDTH} {num(height)}" role="group" '
           f'aria-label="{esc(spec.id)}, its requirements and their scenarios">']
        + edges + boxes
        + ["</svg>", "</div>", '<ul class="legend">'] + legend + ["</ul>"]
    )


def render_contents(spec):
    main = spec.root.find("main")
    if not main:
        raise SpecError("the page has no <main>; put the sections inside one")
    out = ['<ul class="contents">']
    for section in main.children:
        if not isinstance(section, Node) or section.tag != "section":
            continue
        heading = section.find("h2")
        if not heading or not section.id:
            raise SpecError("a section in <main> has no id or no <h2>, so the contents can't link to it; add both")
        out.append(f'<li><a href="#{esc(section.id)}">{esc(heading.text())}</a>')
        inside = [r for r in spec.requirements if r.node.inside("section") is section]
        if inside:
            out.append("<ul>")
            out += [f'<li><a href="#{esc(r.id)}">{esc(r.id)}</a> {esc(r.rule)}</li>' for r in inside]
            out.append("</ul>")
        out[-1] += "</li>"
    return out + ["</ul>"]


GENERATED = {"map": render_map, "contents": render_contents}


def region(text, name):
    opening, closing = f"<!-- generated:{name} -->", f"<!-- /generated:{name} -->"
    if text.count(opening) != 1 or text.count(closing) != 1 or text.index(opening) > text.index(closing):
        raise SpecError(f"the {name} needs one {opening} and one {closing} after it; restore them from the template")
    return text.index(opening) + len(opening), text.index(closing)


def rendered(spec):
    if spec.meta_error:
        raise SpecError(spec.meta_error)
    if spec.errors:
        raise SpecError(spec.errors[0])
    text = spec.text
    for name, build in GENERATED.items():
        body = spec.newline.join([""] + build(spec) + [""])
        start, end = region(text, name)
        text = text[:start] + body + text[end:]
    return text


# --- check: one file --------------------------------------------------------


def scheme_of(url):
    """The scheme a browser would see, which drops spaces and control characters first."""
    found = re.match(r"([a-z][a-z0-9+.-]*):", re.sub(r"[\x00-\x20]", "", url).lower())
    return found[1] if found else None


def loads_something(css):
    """Whether CSS asks for a file. Comments stay in: dropping them can hide a real url()."""
    plain = css.replace("\r\n", "\n")
    plain = re.sub(r"\\([0-9a-fA-F]{1,6})\s?", lambda m: chr(min(int(m[1], 16), 0x10FFFF)), plain)
    plain = plain.replace("\\", "").lower()
    return re.search(r"@import|(?:src|image-set|image)\(|url\((?!\s*['\"]?#)", plain) is not None


def policy_is_first(spec):
    """Whether <head> starts with the UTF-8 charset and then the policy.

    The policy only covers what comes after it and only counts inside <head>, and
    another charset would make a browser read other text than this script did.
    """
    node, step = spec.root, 0
    for tag in ("html", "head", "meta"):
        for child in node.children:
            if isinstance(child, str):
                if child.strip(BLANKS):
                    return False
            elif tag == "meta" and step == 0:
                if child.tag != "meta" or child.attrs.get("charset", "").lower() != "utf-8":
                    return False
                step = 1
            elif child.tag == tag:
                node = child
                break
            else:
                return False
        else:
            return False
    return (node.attrs.get("http-equiv", "").lower() == "content-security-policy"
            and re.sub(f"{SPACE}+", " ", node.attrs.get("content", "")).strip("; ") == CSP)


def safety_problems(spec):
    seen = []

    def report(what, fix="specs are one file with no scripts and no outside requests; remove it"):
        message = f"the page contains {what}; {fix}"
        if message not in seen:
            seen.append(message)

    def kind(name, other):
        return "a script" if name in RUNS else "an outside request" if name in LOADS else other

    for node in spec.nodes:
        if node.tag not in (SVG_TAGS if node.inside("svg") else HTML_TAGS):
            report(f"{kind(node.tag, 'an element specs do not use')}, <{node.tag}>")
            continue
        if node.parent.tag in ("title", "desc"):
            report(f"<{node.tag}> inside <{node.parent.tag}>", "keep plain text there")
        if node.tag == "style":
            if node.parent.tag != "head":
                report("a <style> outside the head", "move it there")
            if loads_something(node.raw()):
                report("an outside request in <style>")
        if node.attrs.get("http-equiv", "content-security-policy").lower() != "content-security-policy":
            report(f"an outside request, <meta http-equiv={node.attrs['http-equiv'].lower()}>")
        for key, value in node.pairs:
            if key.startswith("on"):
                report(f"an event handler, {key} on <{node.tag}>")
            elif key not in ATTRS and not key.startswith(("aria-", "data-")):
                report(f"{kind(key, 'an attribute specs do not use')}, {key} on <{node.tag}>")
            elif key == "charset" and value.lower() != "utf-8":
                report(f"another character set, {value!r}", 'keep only <meta charset="utf-8">')
            elif key == "style" and loads_something(value):
                report(f"an outside request in the style of <{node.tag}>")
            elif key == "href" and node.tag != "a":
                report(f"an outside request, href on <{node.tag}>")
            elif key == "href" and scheme_of(value) not in SAFE_SCHEMES + (None,):
                report(f"a script or data link, {scheme_of(value)}:")
    if not (spec.meta_error or spec.errors) and not policy_is_first(spec):
        report("no content security policy, or a different one, or one in the wrong place",
               'start the head with <meta charset="utf-8"> and then '
               f'<meta http-equiv="Content-Security-Policy" content="{CSP}">')
    return [(spec.id, message) for message in seen]


def gherkin_problem(scenario):
    """The first thing wrong with the steps, or None."""
    order = {"Given": 0, "When": 1, "Then": 2}
    if not scenario.steps:
        return 'has no steps; add <ol class="steps"> with Given, When and Then'
    words = [word for word, _ in scenario.steps]
    for word, text in scenario.steps:
        if word not in order and word not in ("And", "But"):
            return f"has a step that starts with {word or 'no keyword'!r}; use Given, When, Then, And or But in <b>"
        if not text:
            return f"has a {word} step with no text; say what happens"
    for needed in ("When", "Then"):
        if needed not in words:
            return f"has no {needed} step; add one"
    if words[0] in ("And", "But"):
        return f"starts with {words[0]}, which continues nothing; start with Given or When"
    last = 0
    for word in words:
        place = order.get(word, last)
        if place < last:
            if word == "When":
                return "has a When after a Then; split it into two scenarios"
            return f"has a {word} step out of order; use Given, then When, then Then"
        if place == 2 and last == 0:
            return "has a Then before its When; use Given, then When, then Then"
        last = place
    return None


def state_problem(scenario):
    if scenario.state not in STATES:
        found = f"an unknown state {scenario.state!r}" if scenario.state else "no state"
        return f"has {found}; set data-state to settled, assumed or problem"
    word = STATES[scenario.state][0]
    note = scenario.note.text() if scenario.note else ""
    if scenario.note and not note.startswith(f"{word}:"):
        return f'is {scenario.state} but its state line does not start with "{word}:"; make them agree'
    if scenario.state != "settled" and not note[len(word) + 1:].strip():
        return f'is {scenario.state} but gives no reason; add <p class="state">{word}: the reason</p>'
    return None


def link_mismatch(item, shown):
    if item.link is None or item.link.attrs.get("href") != f"#{item.id}" or item.link.text() != shown:
        return f'needs a heading that starts with <a href="#{item.id}">{shown}</a>'
    return None


def item_problems(spec):
    out = []
    for requirement in spec.requirements:
        rid = requirement.id or f"{spec.id} (a requirement)"
        stem = re.fullmatch(r"(.*)(\.R[^.]*)", requirement.id)
        if not stem or not REQ_TAIL.fullmatch(stem[2]) or not SPEC_ID.fullmatch(stem[1]):
            out.append((rid, f"the ID has the wrong shape; a requirement here is {spec.id}.R1, {spec.id}.R2 and so on"))
        elif stem[1] != spec.id:
            out.append((rid, f"this requirement does not belong to {spec.id}; give it the next free number in this spec"))
        else:
            wrong = link_mismatch(requirement, requirement.id)
            if wrong:
                out.append((rid, wrong))
        if not requirement.rule:
            out.append((rid, 'has no rule; add one sentence in <p class="rule">'))
        if not requirement.scenarios:
            out.append((rid, "has no scenario; add at least one that proves it"))
        for scenario in requirement.scenarios:
            sid = scenario.id or f"{rid} (a scenario)"
            parent, dot, tail = scenario.id.rpartition(".")
            if not SCN_TAIL.fullmatch(dot + tail):
                out.append((sid, f"the ID has the wrong shape; a scenario here is {requirement.id}.S1, {requirement.id}.S2 and so on"))
            elif parent != requirement.id:
                out.append((sid, f"this scenario does not belong to {requirement.id}; give it the next free number in that requirement"))
            else:
                wrong = link_mismatch(scenario, tail)
                if wrong:
                    out.append((sid, wrong))
            if not scenario.title:
                out.append((sid, "has no title; add a few words after the link in its <h4>"))
            out += [(sid, p) for p in (gherkin_problem(scenario), state_problem(scenario)) if p]
    known = {id(r.node) for r in spec.requirements}
    known |= {id(s.node) for r in spec.requirements for s in r.scenarios}
    for node in spec.nodes:
        if id(node) not in known and ANY_ITEM_ID.fullmatch(node.id):
            out.append((node.id, 'is not seen as a requirement or scenario; use <article class="requirement"> '
                                 'and, inside it, <section class="scenario">'))
        elif id(node) not in known and node.tag == "section" and node.has_class("scenario"):
            out.append((node.id or spec.id, "this scenario is outside a requirement; move it into the one it proves"))
    return out


def id_problems(spec, codes, codes_error):
    out = []
    shape = SPEC_ID.fullmatch(spec.id)
    name = os.path.splitext(os.path.basename(spec.path))[0]
    if not shape:
        out.append((spec.id, "the ID has the wrong shape; use TYPE-AREA-001 or TYPE-AREA-SUBAREA-001 in capitals"))
    else:
        if name != spec.id:
            out.append((spec.id, f"the file is named {name}.html; the name must be {spec.id}.html"))
        kind, area, subarea = shape.groups()
        wanted = [("types", kind), ("areas", area)] + ([("subareas", f"{area}-{subarea}")] if subarea else [])
        if codes_error:
            out.append((spec.id, codes_error))
        else:
            for group, code in wanted:
                if code not in codes.get(group, {}):
                    out.append((spec.id, f"the code {code} is not in {group} in codes.json; "
                                         "use one that is, or ask the owner to add it"))
    seen = set()
    for node in spec.nodes:
        if node.id and node.id in seen:
            out.append((node.id, "this ID appears twice in the file; give one of them the next free number"))
        seen.add(node.id)
    for other in spec.meta["related"]:
        if not SPEC_ID.fullmatch(other):
            out.append((spec.id, f"related lists {other!r}, which is not a spec ID"))
    live = set(spec.item_ids())
    for retired in spec.meta["retired_ids"]:
        tail = retired[len(spec.id):] if retired.startswith(spec.id) else ""
        if not re.fullmatch(rf"{REQ_TAIL.pattern}(?:{SCN_TAIL.pattern})?", tail):
            out.append((spec.id, f"retired_ids lists {retired!r}, which is not a requirement or scenario ID of this spec"))
        elif retired in live:
            out.append((retired, "this ID is retired but in use again; give the new item the next free number"))
    return out


def link_problems(spec):
    skip = []
    for name in GENERATED:
        try:
            skip.append(region(spec.text, name))
        except SpecError:
            pass
    ids = {n.id for n in spec.nodes if n.id}
    out = []
    for node in spec.nodes:
        href = node.attrs.get("href")
        if href is None or any(start <= node.offset < end for start, end in skip):
            continue  # generated links are covered by comparing with render
        target = href.strip()
        if scheme_of(target) or target.startswith("//"):
            continue
        path, _, fragment = target.partition("#")
        path, fragment = unquote(path.partition("?")[0]), unquote(fragment)
        found = ids
        if path:
            full = os.path.join(os.path.dirname(spec.path), path)
            found = None
            if os.path.isfile(full) and not os.path.isabs(path):
                try:
                    found = {n.id for n in load(full).nodes} if fragment else {""}
                except SpecError:
                    found = {fragment}
        if found is None or fragment not in found:
            out.append((spec.id, f"the link to {href!r} goes nowhere; fix the target or remove the link"))
    return out


def page_problems(spec):
    out = []
    header = spec.root.find("header")
    shown = {n.attrs["data-field"]: n.text() for n in (header.walk() if header else []) if "data-field" in n.attrs}
    for field in SHOWN_FIELDS:
        want = " ".join(spec.meta[field].split())
        if shown.get(field) != want:
            out.append((spec.id, f'the page header shows {shown.get(field)!r} for {field}; '
                                 f'make data-field="{field}" say {want!r}, like the front matter'))
    if not VERSION.fullmatch(spec.meta["version"]):
        out.append((spec.id, f"the version {spec.meta['version']!r} is not valid; use major.minor.patch, like 0.1.0"))
    table = next((n for n in spec.nodes if n.tag == "table" and n.has_class("changelog")), None)
    body = table.find("tbody") if table else None
    row = body.find("tr") if body else None
    cell = row.find("td") if row else None
    if not cell:
        out.append((spec.id, 'the changelog has no rows; add <table class="changelog"> with a row for this version'))
    elif cell.text() != spec.meta["version"]:
        out.append((spec.id, f"the top changelog row is {cell.text()} but the version is {spec.meta['version']}; "
                             "add a row on top for this version"))
    try:
        if rendered(spec) != spec.text:
            out.append((spec.id, "the map or the contents are out of date; run spec.py render on this file"))
    except SpecError as error:
        out.append((spec.id, str(error)))
    return out


def file_problems(spec, codes, codes_error):
    out = safety_problems(spec)
    if spec.meta_error:
        return out + [(spec.id, spec.meta_error)]
    if spec.errors:
        return out + [(spec.id, spec.errors[0])]
    return out + id_problems(spec, codes, codes_error) + item_problems(spec) + link_problems(spec) + page_problems(spec)


# --- check: the set, and the base branch ------------------------------------


def find_codes(path):
    """The folder of the nearest codes.json at or above path, or None."""
    folder = os.path.abspath(path if os.path.isdir(path) else os.path.dirname(path) or ".")
    while True:
        if os.path.isfile(os.path.join(folder, "codes.json")):
            return folder
        if os.path.exists(os.path.join(folder, ".git")) or os.path.dirname(folder) == folder:
            return None
        folder = os.path.dirname(folder)


def read_codes(folder):
    if folder is None:
        return {}, "there is no codes.json beside or above this spec; propose codes, ask the owner to confirm, then add it"
    try:
        with open(os.path.join(folder, "codes.json"), encoding="utf-8") as handle:
            codes = json.load(handle)
    except (OSError, ValueError) as error:
        return {}, f"codes.json can't be read ({error}); fix it"
    shapes = {"types": CODE, "areas": CODE, "subareas": f"{CODE}-{CODE}"}
    if not isinstance(codes, dict) or not {"types", "areas"} <= set(codes) <= set(shapes):
        return {}, "codes.json must hold types and areas, and may hold subareas; fix it"
    for group, entries in codes.items():
        if not isinstance(entries, dict):
            return {}, f"{group} in codes.json must map each code to its meaning; fix it"
        for code, meaning in entries.items():
            if not re.fullmatch(shapes[group], code):
                return {}, f"the code {code!r} in codes.json has the wrong shape; use 2 to 10 capitals and digits, starting with a letter"
            if not isinstance(meaning, str) or not meaning.strip():
                return {}, f"the code {code} in codes.json has no meaning; add one line"
    return codes, None


def html_files(folder):
    found = []
    for base, folders, names in os.walk(folder):
        folders[:] = sorted(f for f in folders if not f.startswith("."))
        found += [os.path.join(base, n) for n in sorted(names) if n.endswith(".html")]
    return found


def git(folder, *args):
    done = subprocess.run(["git", "-C", folder, *args], capture_output=True)
    if done.returncode:
        raise SpecError(done.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return done.stdout


class Base:
    """The specs as they were where this branch left the base ref."""

    def __init__(self, folder, ref):
        try:
            self.top = os.path.realpath(git(folder, "rev-parse", "--show-toplevel").decode().strip())
            tip = git(folder, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
            self.commit = git(folder, "merge-base", tip, "HEAD").decode().strip()
        except SpecError as error:
            raise SpecError(f"can't compare with {ref}: {error}. Fetch it with its history first") from None

    def rel(self, path):
        return os.path.relpath(os.path.realpath(path), self.top).replace(os.sep, "/")

    def spec(self, rel):
        try:
            text = git(self.top, "show", f"{self.commit}:{rel}").decode("utf-8")
        except (SpecError, UnicodeDecodeError):
            return None
        old = Spec(rel, text)
        return old if old.meta else None

    def files(self, folder):
        rel = self.rel(folder)
        only = [] if rel == "." else ["--", rel]
        names = git(self.top, "ls-tree", "-r", "-z", "--name-only", self.commit, *only)
        return [n for n in names.decode("utf-8", "surrogateescape").split("\0") if n.endswith(".html")]


def next_versions(version):
    major, minor, patch = map(int, version.split("."))
    return [f"{major}.{minor}.{patch + 1}", f"{major}.{minor + 1}.0", f"{major + 1}.0.0"]


def base_problems(spec, old):
    if spec.meta_error or spec.errors or old.text.replace("\r\n", "\n") == spec.text.replace("\r\n", "\n"):
        return []
    out = []
    now, before = spec.meta["version"], old.meta["version"]
    if VERSION.fullmatch(now) and VERSION.fullmatch(before):
        steps = next_versions(before)
        if now not in steps:
            out.append((spec.id, f"the file changed but the version went from {before} to {now}; "
                                 f"use {steps[0]}, {steps[1]} or {steps[2]}"))
        went_up = tuple(map(int, now.split("."))) > tuple(map(int, before.split(".")))
        change = spec.meta["change"].strip()
        if went_up and (not change or change == old.meta["change"].strip()):
            out.append((spec.id, "the version went up but change is empty or the same as before; say what changed"))
    live, retired = set(spec.item_ids()), set(spec.meta["retired_ids"])
    for ident in old.item_ids():
        if ident not in live | retired:
            out.append((ident, "this ID disappeared; bring it back, or add it to retired_ids"))
    for ident in old.meta["retired_ids"]:
        if ident not in retired:
            out.append((ident, "this ID was removed from retired_ids; put it back, since retired IDs stay retired"))
    return out


def check(paths, ref):
    problems = []

    def report(path, found):
        problems.extend(f"{os.path.relpath(path)}: {ident}: {message}" for ident, message in found)

    files, folders = [], []
    for path in paths or ["specs"]:
        if os.path.isdir(path):
            files += html_files(path)
            folders.append(path)
        elif os.path.isfile(path):
            files.append(path)
            folders.append(find_codes(path) or os.path.dirname(path) or ".")
        elif ref:
            folders.append(path)  # maybe deleted on this branch; the comparison below says so
        else:
            raise SpecError(f"{path} does not exist")
    files = list(dict.fromkeys(os.path.normpath(f) for f in files))

    code_sets, owners = {}, {}
    base = None
    if ref:
        near = next((f for f in folders if os.path.isdir(f)), ".")
        base = Base(near, ref)
    for path in files:
        folder = find_codes(path)
        if folder not in code_sets:
            code_sets[folder] = read_codes(folder)
            for other in html_files(folder) if folder else []:
                try:
                    with open(other, "rb") as handle:
                        ident = read_front_matter(handle.read().decode("utf-8"))["id"]
                    owners.setdefault((folder, ident), []).append(os.path.realpath(other))
                except (SpecError, UnicodeDecodeError):
                    pass  # reported when that file itself is checked
        try:
            spec = load(path)
        except SpecError as error:
            report(path, [(os.path.splitext(os.path.basename(path))[0], str(error))])
            continue
        report(path, file_problems(spec, *code_sets[folder]))
        twins = [o for o in owners.get((folder, spec.id), []) if o != os.path.realpath(path)]
        if twins and spec.meta:
            report(path, [(spec.id, f"this ID is also used by {os.path.relpath(twins[0], os.path.realpath('.'))}; "
                                    "give the newer spec the next free number")])
        if base:
            old = base.spec(base.rel(path))
            if old:
                report(path, base_problems(spec, old))
    if base:
        gone = {rel for folder in folders for rel in base.files(folder)}
        for rel in sorted(gone):
            full = os.path.join(base.top, *rel.split("/"))
            if not os.path.isfile(full):
                old = base.spec(rel)
                if old:
                    shown = os.path.relpath(full, os.path.realpath("."))
                    problems.append(f"{shown}: {old.id}: this spec was deleted or renamed; "
                                    "restore the file, and set its status to Retired if it no longer applies")
    if not files and not problems:
        raise SpecError(f"no specs found in {', '.join(paths or ['specs'])}")
    return files, problems


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render and check specs written as single HTML files.")
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render", help="rebuild the scenario map and the contents")
    render.add_argument("files", nargs="+", metavar="FILE")
    checker = commands.add_parser("check", help="print problems; never edits a file")
    checker.add_argument("paths", nargs="*", metavar="FILE_OR_DIR")
    checker.add_argument("--base", metavar="GIT_REF", help="also compare with this branch or commit")
    args = parser.parse_args(argv)

    if args.command == "render":
        failed = False
        for path in args.files:
            try:
                spec = load(path)
                text = rendered(spec)
            except (OSError, SpecError) as error:
                print(f"{path}: {error}", file=sys.stderr)
                failed = True
                continue
            if text == spec.text:
                print(f"{path}: already up to date")
            else:
                with open(path, "wb") as handle:
                    handle.write(text.encode("utf-8"))
                print(f"{path}: rendered")
        return 1 if failed else 0

    try:
        files, problems = check(args.paths, args.base)
    except (OSError, SpecError) as error:
        print(f"spec.py: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print(f"{len(files)} spec{'' if len(files) == 1 else 's'} checked, no problems")
    return 0


if __name__ == "__main__":
    sys.exit(main())
