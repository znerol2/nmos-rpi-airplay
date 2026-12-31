"""Handles login and logout, and tells whether a request belongs to a logged-in session."""

import auth
import form_views
import store
from guard import answers_unreadable

GO_HOME = 303, "", {"Location": "/"}
COOKIE_FLAGS = "HttpOnly; SameSite=Strict; Path=/"
# The only pages a login may return to. Any other target could send the browser to another site.
OWN_PATHS = {"/", "/diagnostics", "/settings", "/reboot", "/reset"}
# These views reload themselves in live mode, so their loads don't keep a session alive. They are
# also the only paths that take a query: live=1 or live=0.
SELF_REFRESHING = {"/", "/diagnostics"}


def login(request):
    if not store.is_set_up(request.server.folder) or is_logged_in(request):
        return GO_HOME
    return 200, form_views.login_page("/")


@answers_unreadable
def log_in(request, fields):
    folder = request.server.folder
    if not store.is_set_up(folder):
        return GO_HOME
    next_path = fields.get("next", "/")
    if next_path not in OWN_PATHS:
        next_path = "/"
    refused = 403, form_views.login_page(next_path, form_views.WRONG_PASSWORD)
    checked = store.read_password_hash(folder)
    if not auth.may_log_in(fields.get("password", ""), checked):
        return refused
    # The check runs outside the lock. A password change or a reset during it ends every
    # session, so this login starts one only if its password is still the stored one.
    with request.server.change_lock:
        if not store.is_set_up(folder) or store.read_password_hash(folder) != checked:
            return refused
        token = request.server.sessions.start()
    return 303, "", {"Location": next_path, "Set-Cookie": f"session={token}; {COOKIE_FLAGS}"}


def log_out(request, fields):
    request.server.sessions.end(session_token(request))
    return 303, "", {"Location": "/", "Set-Cookie": f"session=; Max-Age=0; {COOKIE_FLAGS}"}


def login_first(request, next_path, status=200, text=form_views.LOGIN_PROMPT):
    """The reply for a request that needs a login and has none, or None when it has one."""
    if not store.is_set_up(request.server.folder):
        return GO_HOME
    if not is_logged_in(request):
        return status, form_views.login_page(next_path, text)
    return None


def is_logged_in(request):
    server = request.server
    if not store.is_set_up(server.folder):
        return False
    counts_as_use = request.path not in SELF_REFRESHING
    return server.sessions.is_valid(session_token(request), counts_as_use)


def session_token(request):
    return cookie_value(request, "session")


def cookie_value(request, wanted):
    """Looks for a cookie by hand: cookies that other devices set for this address may not parse,
    and they don't matter here."""
    found = ""
    for cookie in request.headers.get("Cookie", "").split(";"):
        name, _, value = cookie.strip().partition("=")
        if name == wanted:
            found = value
    return found
