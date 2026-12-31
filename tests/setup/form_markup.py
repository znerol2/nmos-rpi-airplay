"""Reads the forms' markup for the tests: the controls in order, which groups are open, the
actions, and the children of a fieldset."""

import re
from html.parser import HTMLParser

SETUP_ORDER = [
    "country", "address", "address", "ip", "router", "page_password", "ap_password", "ssid",
    "airplay_name", "nmos_label", "registry_url", "ptp_domain", "ptime_us", "clock_mode",
    "airplay_on_ethernet", "ssh_key",
]  # fmt: skip
SETTINGS_ORDER = [
    "country", "ap_password", "ap_open", "internet", "address", "address", "ip", "router",
    "airplay_on_ethernet", "ssid", "airplay_name", "nmos_label", "registry_url", "ptp_domain",
    "ptime_us", "clock_mode", "ssh_key", "page_password",
]  # fmt: skip


class Page(HTMLParser):
    """The controls that a form posts, in order, whether each group is open, and the forms'
    actions."""

    def __init__(self, html):
        super().__init__()
        self.controls = []
        self.groups = {}
        self.actions = []
        self.in_summary = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("input", "select") and "name" in attrs and attrs.get("type") != "hidden":
            self.controls.append(attrs)
        elif tag == "details":
            self.is_open = "open" in attrs
        elif tag == "summary":
            self.in_summary = True
        elif tag == "form":
            self.actions.append(attrs["action"])

    def handle_data(self, data):
        if self.in_summary:
            self.groups[data] = self.is_open
            self.in_summary = False

    def control(self, name):
        return next(control for control in self.controls if control["name"] == name)

    def names(self):
        return [control["name"] for control in self.controls]


def text_of(html, element_id):
    match = re.search(f'id="{element_id}">([^<]*)<', html)
    return match and match[1]


def settings_page(gateway, **changes):
    gateway.set_up(**changes)
    return gateway.get("/settings", cookie=gateway.log_in()).text


class Children(HTMLParser):
    """The direct children of the first element with the given tag, as (tag, attributes)."""

    VOID = {"input", "br", "img", "meta", "link"}

    def __init__(self, html, tag):
        super().__init__()
        self.tag = tag
        self.depth = None
        self.children = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if self.depth is None:
            if tag == self.tag and not self.children:
                self.depth = 0
            return
        if self.depth == 0:
            self.children.append((tag, dict(attrs)))
        if tag not in self.VOID:
            self.depth += 1

    def handle_endtag(self, tag):
        if self.depth is not None:
            self.depth -= 1
            if self.depth < 0:
                self.depth = None
