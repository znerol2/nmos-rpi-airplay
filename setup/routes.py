"""Sends each request to the view or post handler for its method and path.

A GET handler takes the request and returns its reply as (status, html) or (status, html,
headers). A POST handler also takes the posted fields. The request is the server's handler, which
holds the headers and the server.
"""

import apply_state
import auth
import changes
import diagnostics_views
import form_views
import page
import status_views
import storage
import store
from guard import answers_unreadable
from login_routes import (
    COOKIE_FLAGS,
    SELF_REFRESHING,
    cookie_value,
    is_logged_in,
    log_in,
    log_out,
    login,
    login_first,
)

# The queries of the links Live and Stop, and the cookie that each one sets.
LIVE_COOKIES = {"live=1": "live=1", "live=0": "live=; Max-Age=0"}


@answers_unreadable
def home(request):
    folder = request.server.folder
    if not store.is_set_up(folder):
        if not auth.in_claim_window(request.server.uptime_path):
            return 200, page.setup_closed_page()
        return 200, form_views.setup_page({})
    settings = store.read_settings(folder)
    return 200, status_views.status_page(
        request.server.status_path, settings, is_logged_in(request), is_live(request)
    )


@answers_unreadable
def settings(request):
    refusal = login_first(request, "/settings")
    if refusal:
        return refusal
    return 200, settings_view(request.server.folder)


@answers_unreadable
def diagnostics(request):
    refusal = login_first(request, "/diagnostics")
    if refusal:
        return refusal
    settings = store.read_settings(request.server.folder)
    return 200, diagnostics_views.diagnostics_page(
        request.server.status_path, settings, is_live(request)
    )


def settings_view(folder):
    stored = store.read_settings(folder)
    has_wifi_password = "ap_password" in stored
    values = form_views.form_values(stored)
    return form_views.settings_page(values, apply_state.state(), has_wifi_password)


def reboot(request):
    warning = storage.reboot_warning()
    return login_first(request, "/reboot") or (200, form_views.reboot_page(warning))


def reset(request):
    return login_first(request, "/reset") or (200, form_views.reset_page())


def change(post, next_path=None):
    """A post that changes the gateway. With next_path, it needs a login, which returns there.
    Changes take turns: two setups at once must not mix one's settings with the other's password,
    and two posts must not both find the apply idle and start it twice."""

    @answers_unreadable
    def handle(request, fields):
        with request.server.change_lock:
            if next_path:
                refusal = login_first(request, next_path, 403, form_views.LOGIN_ENDED)
                if refusal:
                    return refusal
            return post(request.server, fields)

    return handle


def is_live(request):
    return cookie_value(request, "live") == "1"


def switch_live(request):
    """Remembers the choice in a cookie, so that it lasts from view to view."""
    path, _, query = request.path.partition("?")
    cookie = f"{LIVE_COOKIES[query]}; {COOKIE_FLAGS}"
    return 303, "", {"Location": path, "Set-Cookie": cookie}


def route_for(table, path):
    """The handler for a path, or None. Only the self-refreshing views take a query, and only
    live=1 or live=0 exactly: "/?", "/?live=" and "/?live=1&x=1" are not found."""
    path, has_query, query = path.partition("?")
    if has_query:
        return switch_live if path in SELF_REFRESHING and query in LIVE_COOKIES else None
    return table.get(path)


GET = {
    "/": home,
    "/diagnostics": diagnostics,
    "/settings": settings,
    "/reboot": reboot,
    "/reset": reset,
    "/login": login,
}
POST = {
    "/setup": change(changes.set_up),
    "/login": log_in,
    "/logout": log_out,
    "/save": change(changes.save, "/settings"),
    "/reboot": change(changes.reboot, "/reboot"),
    "/reset": change(changes.reset, "/reset"),
}
