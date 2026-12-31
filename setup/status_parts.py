"""Draws the parts the status views share: the readiness sentence, the meta line, area lines,
detail lists and table rows. Every text goes through html.escape."""

from html import escape

from page import paragraph
from status_file import Unknown
from areas import Area

MARK = '<span class="mark" aria-hidden="true"></span>'
# What a screen reader hears before a value, for the states that aren't healthy.
SAY = {"sync": "In progress: ", "off": "Off: ", "warn": "Warning: ", "fail": "Failed: "}
PROBLEMS = ("warn", "fail")


def css(state):
    return f' class="{state}"' if state else ""


def hint(text):
    return f'<p class="hint">{escape(text)}</p>' if text else ""


def said(state, value):
    """The hidden state, then the value, in bold for a warning or a failure."""
    hidden = f'<span class="visually-hidden">{SAY[state]}</span>' if state in SAY else ""
    value = escape(value)
    return hidden + (f"<b>{value}</b>" if state in PROBLEMS else value)


def readiness_line(ready):
    state, word, sentence = ready
    span = f"<span><strong>{word}.</strong> {escape(sentence)}</span>"
    return f'<p class="{" ".join(filter(None, ("ready", state)))}">{MARK}{span}</p>'


def meta_line(path, age, live):
    """How old the status is, and the links that refresh it once or every 5 seconds."""
    updated = f"Updated {int(age)} s ago. " if age is not None and age >= 0 else ""
    if live:
        return f'<p class="hint meta">{updated}<a href="{path}?live=0">Stop</a></p>'
    links = f'<a href="{path}">Refresh</a> <a href="{path}?live=1">Live</a>'
    return f'<p class="hint meta">{updated}{links}</p>'


def opening(report, path, live):
    """The readiness sentence and the meta line. When an apply beats a missing or stale file,
    the file's note follows."""
    html = readiness_line(report.ready) + meta_line(path, report.age, live)
    if report.ready[1] in ("Applying", "Change failed"):
        html += paragraph(report.notice)
    return html


def area_line(name, area):
    value = said(area.state, area.value) + hint(area.action)
    return f"<div{css(area.state)}><dt>{MARK}{escape(name)}</dt><dd>{value}</dd></div>"


def read(line, *args):
    """A line's Area, or Unknown when a value it needs can't be used."""
    try:
        return line(*args)
    except Unknown:
        return Area("", "Unknown")


def list_line(label, area):
    """A line of a detail list. Only a warning or a failure carries a state and a mark."""
    state = area.state if area.state in PROBLEMS else ""
    value = MARK * bool(state) + said(state, area.value)
    return f"<div{css(state)}><dt>{escape(label)}</dt><dd>{value}</dd></div>"


def detail_list(lines):
    """lines holds (label, Area) pairs."""
    return f'<dl class="list">{"".join(list_line(label, area) for label, area in lines)}</dl>'


def disclosure(title, lines):
    """A disclosure of detail lines. It opens when one of them warns."""
    is_open = any(area.state in PROBLEMS for label, area in lines)
    summary = f"<summary>{escape(title)}</summary>"
    return f"<details{' open' * is_open}>{summary}{detail_list(lines)}</details>"


def table_row(label, area, hint_text="", code=False):
    """A diagnostics row. The hint is the row's own, or the action of a failed value."""
    state = area.state if area.state in PROBLEMS else ""
    value = said(state, area.value)
    if code:
        value = f"<code>{value}</code>"
    head = f'<th scope="row">{escape(label)}{hint(hint_text or area.action)}</th>'
    return f"<tr{css(state)}>{head}<td>{MARK * bool(state)}{value}</td></tr>"
