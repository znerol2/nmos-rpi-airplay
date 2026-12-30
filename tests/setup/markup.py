"""Reads the status views' markup for the tests: the readiness sentence, the area lines, the
detail lists, the disclosures, the diagnostics tables and the routing diagram."""

import re
from collections import namedtuple
from html import unescape

MARK = '<span class="mark" aria-hidden="true"></span>'
Area = namedtuple("Area", "state hidden value bold action")
Row = namedtuple("Row", "state hint value")
End = namedtuple("End", "state details")


def text(html):
    """The text of a piece of markup, without its tags."""
    return unescape(re.sub(r"<[^>]*>", "", html))


def ready(html):
    """The readiness sentence as (word, state class, sentence)."""
    match = re.search(
        rf'<p class="ready ?(\w*)">{MARK}<span><strong>(.*?)\.</strong> (.*?)</span></p>', html
    )
    return match[2], match[1], text(match[3])


def area_lines(html):
    """The area lines in order, as a dict of area name to Area."""
    found = {}
    block = re.search(r'<dl class="areas">(.*?)</dl>', html)[1]
    pattern = rf'<div(?: class="(\w+)")?><dt>{MARK}([^<]*)</dt><dd>(.*?)</dd></div>'
    for state, name, dd in re.findall(pattern, block):
        hidden = re.match(r'<span class="visually-hidden">([^<]*)</span>', dd)
        rest = dd[hidden.end() :] if hidden else dd
        value, _, action = rest.partition('<p class="hint">')
        found[name] = Area(
            state,
            hidden[1] if hidden else "",
            text(value),
            value.startswith("<b>"),
            text(action),
        )
    return found


def list_lines(html):
    """Every detail list's lines, as a dict of label to (state class, value text)."""
    found = {}
    for block in re.findall(r'<dl class="list">(.*?)</dl>', html):
        for state, label, value in re.findall(
            r'<div(?: class="(\w+)")?><dt>([^<]*)</dt><dd>(.*?)</dd></div>', block
        ):
            found[unescape(label)] = state, text(value)
    return found


def disclosures(html):
    """Each disclosure as summary to (whether it's open, the labels of its lines)."""
    found = {}
    for is_open, summary, body in re.findall(
        r"<details( open)?><summary>(.*?)</summary>(.*?)</details>", html
    ):
        found[summary] = bool(is_open), list(list_lines(body))
    return found


def table_rows(html):
    """The diagnostics rows, as a dict of label to Row. A label that two tables share keeps the
    last row."""
    found = {}
    pattern = (
        r'<tr(?: class="(\w+)")?><th scope="row">([^<]*)(?:<p class="hint">(.*?)</p>)?</th>'
        r"<td>(.*?)</td></tr>"
    )
    for state, label, hint, value in re.findall(pattern, html):
        found[unescape(label)] = Row(state, text(hint), text(value))
    return found


def flow(html, kind):
    """The wide ("h") or stacked ("v") drawing's markup."""
    return re.search(rf'<svg class="flow {kind}".*?</svg>', html)[0]


def paths(svg):
    """The solid and the dashed paths' d attributes."""
    solid = re.search(r'<g fill="none" stroke="currentColor" stroke-width="2">(.*?)</g>', svg)
    dashed = re.search(r'<g class="off" fill="none"[^>]*stroke-dasharray="4 4">(.*?)</g>', svg)
    return [
        set(re.findall(r'<path d="([^"]*)"/>', group[1])) if group else set()
        for group in (solid, dashed)
    ]


def ends(svg):
    """Each end of the drawing as name to End: its mark's state, or "", and its detail lines."""
    found = {}
    pattern = (
        r'(?:<g class="(\w+)"><(?:circle|rect|path)[^>]*/></g>)?'
        r'<text x="[\d.]+" y="[\d.]+" font-weight="600">([^<]*)</text>'
        r'(?:<g class="off">((?:<text[^>]*>[^<]*</text>)+)</g>)?'
    )
    for state, name, details in re.findall(pattern, svg):
        found[unescape(name)] = End(
            state, [unescape(d) for d in re.findall(r"<text[^>]*>([^<]*)</text>", details)]
        )
    return found


def route_text(html):
    return text(re.search(r'<p class="hint" id="route-text">(.*?)</p>', html)[1])
