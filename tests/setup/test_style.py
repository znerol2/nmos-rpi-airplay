"""The style sheet: one block in the head, within its budget, with both themes, the eleven tokens,
none of the features older WebViews lack, and only the classes in the list below."""

import os
import re

from gateway_client import setup_fields

# The only classes the views may use.
CLASSES = {
    "ok", "sync", "off", "warn", "fail", "mark", "ready", "meta", "areas", "list", "flow", "h",
    "v", "visually-hidden", "hint", "error", "choice", "fixed", "error-summary", "note",
    "primary", "danger", "secondary", "secret", "graph", "zero", "scale", "data",
}  # fmt: skip
TOKENS = {"bg", "surface", "fg", "muted", "border", "rule", "accent", "ok", "warn", "fail", "on"}
# Status files that reach every state class and every kind of line.
PROBLEMS = [
    {},
    {"ptp": {"state": "holdover", "port_state": "LISTENING"}, "board": {"temperature_c": 85}},
    {"gateway": {"unit": "activating"}, "route": {"applied": "unknown"}},
    {"gateway": {"unit": "failed"}, "board": {"eth_speed_mbps": 0}, "route": {"applied": "mixed"},
     "sender": {"enabled": False, "active": False}, "nmos": {"registry": ""}},
    {"route": {"applied": "rx"}, "receiver": {"active": True, "source_ip": "192.0.2.30",
     "multicast_ip": "239.2.30.1", "port": 5004}},
]  # fmt: skip


def reachable_views(gateway):
    """The HTML of each view that exists, from before setup to after login."""
    views = [gateway.get().text, gateway.get("/nowhere").text]
    views.append(gateway.post("/setup", setup_fields(country="", ip="x")).text)
    gateway.set_up()
    views.append(gateway.get("/login").text)
    cookie = gateway.log_in()
    for changes in PROBLEMS:
        gateway.write_status(**changes)
        for path in ("/", "/diagnostics"):
            views.append(gateway.get(path, cookie=cookie).text)
            views.append(gateway.get(path, cookie=f"{cookie}; live=1").text)
        views.append(gateway.get("/").text)
    os.unlink(gateway.status)
    views.append(gateway.get("/", cookie=cookie).text)
    views.append(gateway.get("/settings", cookie=cookie).text)
    views.append(gateway.post("/save", setup_fields(country="", ip="x"), cookie=cookie).text)
    views.append(gateway.get("/reset", cookie=cookie).text)
    views.append(gateway.get("/reboot", cookie=cookie).text)
    gateway.set_uptime(2000)
    return views


def sheet_of(html):
    return re.search(r"<style>(.*?)</style>", html, re.S).group(1)


def test_every_view_has_one_small_style_block_and_no_other_style_source(gateway):
    views = reachable_views(gateway)
    for html in views:
        assert len(html.encode()) <= 24 * 1024
        assert html.count("<style>") == 1
        assert html.index("<style>") < html.index("</head>")
        assert len(sheet_of(html).encode()) <= 4096
        assert " style=" not in html
        assert "<link" not in html
        assert "<script" not in html
        assert "@import" not in sheet_of(html)


def test_the_sheet_avoids_what_older_webviews_lack(gateway):
    sheet = sheet_of(gateway.get().text)
    for missing in (":has(", "oklch(", "color-mix(", "gap:", "transition", "animation",
                    "@keyframes"):  # fmt: skip
        assert missing not in sheet
    for needed in ("word-wrap:break-word", "overflow-wrap:anywhere", "[value=dhcp]:checked~.fixed",
                   "@media(max-width:22.4rem)", "button:active{transform:scale(.97)}"):  # fmt: skip
        assert needed in sheet


def test_the_views_use_only_the_listed_classes_and_the_sheet_styles_them(gateway):
    used = set()
    for html in reachable_views(gateway):
        used |= {name for value in re.findall(r'class="([^"]*)"', html) for name in value.split()}
    sheet = sheet_of(gateway.get().text)
    assert used == CLASSES
    for name in used:
        assert re.search(rf"\.{name}(?![\w-])", sheet), name
    assert "badge" not in sheet


def test_the_sheet_defines_exactly_the_eleven_tokens_in_both_themes(gateway):
    html = gateway.get().text
    sheet = sheet_of(html)
    root, dark = sheet.split("@media(prefers-color-scheme:dark)", 1)
    assert root.startswith(":root{")
    light_tokens = dict(re.findall(r"--([\w-]+):(#[0-9a-f]+)", root))
    dark_tokens = dict(re.findall(r"--([\w-]+):(#[0-9a-f]+)", dark.split("}}")[0]))
    assert set(light_tokens) == set(dark_tokens) == TOKENS
    assert (light_tokens["bg"], dark_tokens["bg"]) == ("#fff", "#131518")
    assert set(re.findall(r"--([\w-]+):", sheet)) == TOKENS | {"c"}
    assert '<meta name="color-scheme" content="light dark">' in html
